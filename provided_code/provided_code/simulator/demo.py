"""Run the simulator with a simple physical-capability controller."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from simulator import ManufacturingSimulator


def choose_assignments(factory: ManufacturingSimulator) -> list[dict[str, str]]:
    # This physical-simulator demo uses internal capabilities for a smoke test.
    # Your project controller instead uses RDF, OWL inference, and ASP.
    # Reserve machines within this batch to avoid assigning two jobs to one machine.
    actions, reserved = [], set()
    for job in factory.jobs.values():
        if job.state != "Waiting":
            continue
        for machine in factory.machines.values():
            if machine.state == "Idle" and machine.id not in reserved and job.next_operation in machine.capabilities:
                actions.append({"type": "assign_job", "job": job.id, "machine": machine.id})
                reserved.add(machine.id)
                break
    return actions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=Path(__file__).parent / "scenarios" / "normal_flow.json")
    parser.add_argument("--max-ticks", type=int, default=40)
    args = parser.parse_args()
    factory = ManufacturingSimulator.from_file(args.scenario)
    while not factory.is_complete() and factory.tick < args.max_ticks:
        actions = choose_assignments(factory)
        print(json.dumps({"tick": factory.tick + 1, "actions": actions, "observations": factory.step(actions)}))
    print(json.dumps({"final_state": factory.snapshot()}, indent=2))
    if not factory.is_complete():
        raise SystemExit("Simulation did not complete before the tick limit")


if __name__ == "__main__":
    main()
