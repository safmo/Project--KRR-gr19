"""Discrete-time flexible-manufacturing simulator for the KRR project."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

MACHINE_STATES = {"Idle", "Processing", "Unavailable"}
PRODUCT_ROUTES = {
    "ProductA": ["Drilling", "Assembly", "Inspection"],
    "ProductB": ["Milling", "Assembly", "Inspection"],
    "ProductC": ["Drilling", "Milling", "Inspection"],
}
# Physical capabilities validate actions internally; snapshot() deliberately hides
# them so your controller must obtain capabilities through ontology reasoning.
MACHINE_DEFINITIONS = {
    "M1": ("WS1", "DrillingMachine", ["Drilling"]),
    "M2": ("WS1", "MultiPurposeMachine", ["Drilling", "Milling"]),
    "M3": ("WS2", "MillingMachine", ["Milling"]),
    "M4": ("WS2", "AssemblyMachine", ["Assembly"]),
    "M5": ("WS3", "AssemblyMachine", ["Assembly"]),
    "M6": ("WS3", "InspectionMachine", ["Inspection"]),
}


@dataclass
class Machine:
    """Physical machine state; remaining counts ticks in the current operation."""
    id: str
    workstation: str
    machine_type: str
    capabilities: list[str]
    sensor: str
    state: str = "Idle"
    job: str | None = None
    remaining: int = 0


@dataclass
class Product:
    id: str
    product_type: str


@dataclass
class ProductionJob:
    """One product's route, progress, and current machine assignment."""
    id: str
    product: str
    product_type: str
    route: list[str]
    state: str = "Waiting"
    completed_operations: list[str] = field(default_factory=list)
    assigned_machine: str | None = None

    @property
    def next_operation(self) -> str | None:
        # Operations complete in route order; an interruption does not advance it.
        index = len(self.completed_operations)
        return self.route[index] if index < len(self.route) else None


class ManufacturingSimulator:
    """Simulator whose controllable action is production-job assignment."""

    def __init__(self, scenario: dict[str, Any] | None = None) -> None:
        self.scenario = scenario or {}
        self.processing_times = {
            "Drilling": 2,
            "Milling": 3,
            "Assembly": 3,
            "Inspection": 2,
            **self.scenario.get("processing_times", {}),
        }
        self.initial_jobs = list(self.scenario.get("initial_jobs", [
            {"job": "JobA1", "product": "ProductA1", "product_type": "ProductA"}
        ]))
        self.scheduled_events = list(self.scenario.get("scheduled_events", []))
        self.tick = 0
        self.machines: dict[str, Machine] = {}
        self.products: dict[str, Product] = {}
        self.jobs: dict[str, ProductionJob] = {}
        self._events: list[dict[str, Any]] = []
        initial_observations = self.reset()
        self._events = list(initial_observations)

    @classmethod
    def from_file(cls, path: str | Path) -> "ManufacturingSimulator":
        with Path(path).open(encoding="utf-8") as source:
            return cls(json.load(source))

    def reset(self) -> list[dict[str, Any]]:
        self.tick = 0
        self.machines = {
            machine_id: Machine(
                machine_id, definition[0], definition[1], list(definition[2]), f"Sensor{machine_id[1:]}"
            )
            for machine_id, definition in MACHINE_DEFINITIONS.items()
        }
        self.products = {}
        self.jobs = {}
        self._events = []
        for specification in self.initial_jobs:
            self._create_job(specification)
        self._emit_sensor_readings()
        return self.observations()

    def observations(self) -> list[dict[str, Any]]:
        """Return pending events once, clearing the internal event queue."""
        events, self._events = self._events, []
        return events

    def apply_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """Validate one assignment without advancing time; report acceptance."""
        try:
            if action.get("type") != "assign_job":
                raise ValueError(f"Unknown action type: {action.get('type')!r}")
            result = self._assign_job(action["job"], action["machine"])
        except (KeyError, ValueError) as error:
            result = {"accepted": False, "reason": str(error), "action": action}
        self._events.append({"tick": self.tick, "type": "ActionResult", **result})
        return result

    def step(self, actions: dict[str, Any] | Iterable[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
        # Apply decisions at the current tick, then advance time and process events.
        # A scheduled failure takes effect before operation progress at the new tick.
        action_list = [] if actions is None else ([actions] if isinstance(actions, dict) else list(actions))
        for action in action_list:
            self.apply_action(action)
        self.tick += 1
        self._apply_scheduled_events()
        self._advance_machines()
        self._emit_sensor_readings()
        return self.observations()

    def snapshot(self) -> dict[str, Any]:
        """Return current state dictionaries independently of the event queue."""
        machines = {}
        for key, machine in self.machines.items():
            data = asdict(machine)
            data.pop("capabilities")
            machines[key] = data
        return {
            "tick": self.tick,
            "machines": machines,
            "products": {key: asdict(value) for key, value in self.products.items()},
            "jobs": {
                key: {**asdict(value), "next_operation": value.next_operation}
                for key, value in self.jobs.items()
            },
        }

    def is_complete(self) -> bool:
        # Do not stop during a quiet interval before a scheduled job arrives.
        pending_arrivals = any(
            event.get("event") == "new_job"
            and int(event.get("tick", -1)) > self.tick
            and event.get("job") not in self.jobs
            for event in self.scheduled_events
        )
        return bool(self.jobs) and not pending_arrivals and all(
            job.state == "Completed" for job in self.jobs.values()
        )

    def _assign_job(self, job_id: str, machine_id: str) -> dict[str, Any]:
        # These checks protect the physical simulator. Your ASP rules must still
        # enforce the assignment constraints rather than rely on rejection here.
        job = self._job(job_id)
        machine = self._machine(machine_id)
        if job.state != "Waiting":
            raise ValueError(f"{job_id} is not waiting")
        if machine.state != "Idle":
            raise ValueError(f"{machine_id} is not available")
        if job.next_operation not in machine.capabilities:
            raise ValueError(f"{machine_id} cannot perform {job.next_operation}")
        operation = job.next_operation
        machine.state = "Processing"
        machine.job = job_id
        machine.remaining = int(self.processing_times[operation])
        job.state = "Processing"
        job.assigned_machine = machine_id
        self._emit("JobAssigned", job=job_id, machine=machine_id, operation=operation)
        return {"accepted": True, "action": "assign_job", "job": job_id, "machine": machine_id}

    def _apply_scheduled_events(self) -> None:
        for event in self.scheduled_events:
            if int(event.get("tick", -1)) != self.tick:
                continue
            if event.get("event") == "new_job" and event["job"] not in self.jobs:
                self._create_job(event)
            elif event.get("event") == "machine_state":
                machine = self._machine(event["machine"])
                state = event["state"]
                if state not in MACHINE_STATES:
                    raise ValueError(f"Invalid machine state: {state}")
                # Interrupted work returns to Waiting and restarts its operation;
                # previously completed operations remain recorded on the job.
                if machine.state == "Processing" and state == "Unavailable":
                    job = self.jobs[machine.job] if machine.job else None
                    if job:
                        job.state = "Waiting"
                        job.assigned_machine = None
                        self._emit("JobInterrupted", job=job.id, machine=machine.id)
                    machine.job = None
                    machine.remaining = 0
                machine.state = state
                self._emit("MachineStateChanged", machine=machine.id, state=state)

    def _advance_machines(self) -> None:
        """Advance active work and release machines when an operation completes."""
        for machine in self.machines.values():
            if machine.state != "Processing":
                continue
            machine.remaining -= 1
            if machine.remaining > 0:
                continue
            job = self.jobs[machine.job]  # type: ignore[index]
            operation = job.next_operation
            if operation:
                job.completed_operations.append(operation)
            job.assigned_machine = None
            job.state = "Completed" if job.next_operation is None else "Waiting"
            self._emit(
                "OperationCompleted", job=job.id, product=job.product, machine=machine.id,
                operation=operation, job_state=job.state,
            )
            machine.state = "Idle"
            machine.job = None
            machine.remaining = 0

    def _create_job(self, specification: dict[str, Any]) -> None:
        job_id = specification["job"]
        product_id = specification.get("product", job_id.replace("Job", "Product"))
        product_type = specification["product_type"]
        if product_type not in PRODUCT_ROUTES:
            raise ValueError(f"Unknown product type: {product_type}")
        self.products[product_id] = Product(product_id, product_type)
        self.jobs[job_id] = ProductionJob(job_id, product_id, product_type, list(PRODUCT_ROUTES[product_type]))
        self._emit(
            "JobCreated", job=job_id, product=product_id, product_type=product_type,
            required_operations=list(PRODUCT_ROUTES[product_type]),
        )

    def _emit_sensor_readings(self) -> None:
        # Sensors report operational states, not continuous physical measurements.
        for machine in self.machines.values():
            self._emit(
                "SensorObservation", sensor=machine.sensor, observes=machine.id,
                property="operationalState", value=machine.state,
            )

    def _job(self, job_id: str) -> ProductionJob:
        if job_id not in self.jobs:
            raise ValueError(f"Unknown job: {job_id}")
        return self.jobs[job_id]

    def _machine(self, machine_id: str) -> Machine:
        if machine_id not in self.machines:
            raise ValueError(f"Unknown machine: {machine_id}")
        return self.machines[machine_id]

    def _emit(self, event_type: str, **data: Any) -> None:
        self._events.append({"tick": self.tick, "type": event_type, **data})
