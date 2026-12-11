"""Observe-represent-reason-decide-act loop (Task 7).

Simulator -> Digital Twin (RDF + OWL 2 RL) -> SPARQL / KG-to-ASP -> Clingo
-> assign(Job,Machine) actions -> Simulator, repeated every tick.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from simulator.simulator import ManufacturingSimulator
from student_code.src.asp_reasoner import AspReasoner
from student_code.src.digital_twin import DigitalTwin

ROOT = Path(__file__).resolve().parents[2]
STUDENT_CODE = ROOT / "student_code"
QUERIES = STUDENT_CODE / "queries"

# Sensor readings repeat every tick; these events describe actual changes.
NOTABLE_EVENTS = {
    "JobCreated", "JobAssigned", "OperationCompleted", "JobInterrupted", "MachineStateChanged",
}


def short(value: str) -> str:
    """Local name of an IRI, for readable query results."""
    return value.rsplit("#", 1)[-1]


def describe(event: dict[str, Any]) -> str:
    details = ", ".join(f"{key}={value}" for key, value in event.items() if key not in {"tick", "type"})
    return f"{event['type']}({details})"


def run_queries(twin: DigitalTwin) -> dict[str, list[dict[str, str]]]:
    """Answer the competency questions over the current OWL-expanded graph."""
    return {
        path.stem: [{key: short(value) for key, value in row.items()} for row in twin.query_file(path)]
        for path in sorted(QUERIES.glob("*.rq"))
    }


def atoms(inferred: list[str], predicate: str) -> list[str]:
    """Arguments of the shown ASP atoms with the given predicate name."""
    prefix = predicate + "("
    return [atom[len(prefix):-1] for atom in inferred if atom.startswith(prefix)]


def run(scenario: Path, max_ticks: int = 60, verbose: bool = False, show_queries: bool = False) -> dict:
    simulator = ManufacturingSimulator.from_file(scenario)
    twin = DigitalTwin(STUDENT_CODE / "ontology" / "manufacturing.ttl")
    reasoner = AspReasoner(STUDENT_CODE / "asp" / "decision.lp")
    # Initial events include job creation and machine-state sensor readings.
    # observations() consumes events; step() returns the next batch.
    observations = simulator.observations()

    cycles: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    warnings: list[str] = []

    while True:
        # Observe + Represent: rebuild the twin from the current state and the
        # latest observations, then materialize OWL 2 RL consequences.
        twin.update(simulator.snapshot(), observations)
        answers = run_queries(twin)
        if simulator.is_complete() or simulator.tick >= max_ticks:
            break

        # Reason + Decide: export KG facts (incl. inferred capabilities) to ASP.
        result = reasoner.decide(twin.to_asp(), twin)
        events = [describe(event) for event in observations if event["type"] in NOTABLE_EVENTS]
        cycle = {
            "tick": simulator.tick,
            "events": events,
            "ready_jobs": [twin.simulator_name(job) for job in atoms(result.inferred, "ready_job")],
            "available_machines": [twin.simulator_name(m) for m in atoms(result.inferred, "available")],
            "actions": [f"{action['job']}->{action['machine']}" for action in result.actions],
        }
        for job in atoms(result.inferred, "inconsistent_progress"):
            warnings.append(f"tick {simulator.tick}: route-derived operation of {job} disagrees with nextOperation")
        cycles.append(cycle)
        if verbose:
            print(f"[tick {cycle['tick']:>2}] events: {'; '.join(events) or '-'}")
            print(f"          ready={cycle['ready_jobs']} available={cycle['available_machines']}")
            print(f"          assign: {', '.join(cycle['actions']) or '(none)'}")
            if show_queries:
                for name, rows in answers.items():
                    print(f"          ?{name}: {rows}")

        # Act: send the selected assignments and advance the factory one tick.
        # The returned events (including ActionResult) feed the next update.
        observations = simulator.step(result.actions)
        rejected.extend(
            event for event in observations
            if event["type"] == "ActionResult" and not event.get("accepted", False)
        )

    final = simulator.snapshot()
    return {
        "scenario": simulator.scenario.get("name", scenario.name),
        "completed": simulator.is_complete(),
        "ticks": simulator.tick,
        "assignments": sum(len(cycle["actions"]) for cycle in cycles),
        "rejected_actions": rejected,
        "warnings": warnings,
        "final_jobs": {
            job_id: {"state": job["state"], "completed_operations": job["completed_operations"]}
            for job_id, job in final["jobs"].items()
        },
        "final_queries": answers,
        "cycles": cycles,
    }


def main() -> None:
    """Read command-line options and run the closed control loop."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario",
        type=Path,
        default=ROOT / "simulator" / "scenarios" / "normal_flow.json",
    )
    parser.add_argument("--max-ticks", type=int, default=60)
    parser.add_argument("--show-queries", action="store_true", help="print SPARQL answers every tick")
    parser.add_argument("--json", action="store_true", help="print the full result as JSON only")
    args = parser.parse_args()
    if args.json:
        print(json.dumps(run(args.scenario, args.max_ticks), indent=2))
        return
    result = run(args.scenario, args.max_ticks, verbose=True, show_queries=args.show_queries)
    summary = {key: result[key] for key in ("scenario", "completed", "ticks", "assignments",
                                             "rejected_actions", "warnings", "final_jobs")}
    print(json.dumps(summary, indent=2))
    if not result["completed"]:
        raise SystemExit("Scenario did not complete before the tick limit")


if __name__ == "__main__":
    main()
