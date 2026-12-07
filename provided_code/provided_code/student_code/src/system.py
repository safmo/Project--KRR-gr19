"""Implement your observe-represent-reason-decide-act loop."""

from __future__ import annotations

import argparse
from pathlib import Path

from simulator.simulator import ManufacturingSimulator
from student_code.src.asp_reasoner import AspReasoner
from student_code.src.digital_twin import DigitalTwin

ROOT = Path(__file__).resolve().parents[2]
STUDENT_CODE = ROOT / "student_code"


def run(scenario: Path, max_ticks: int = 60) -> dict:
    simulator = ManufacturingSimulator.from_file(scenario)
    twin = DigitalTwin(STUDENT_CODE / "ontology" / "manufacturing.ttl")
    reasoner = AspReasoner(STUDENT_CODE / "asp" / "decision.lp")
    # Initial events include job creation and machine-state sensor readings.
    # observations() consumes events; step() returns the next batch.
    observations = simulator.observations()

    # TODO Task 7: implement the loop.
    # 1. Read simulator.snapshot() and observations.
    # 2. Update and reason over the RDF digital twin.
    # 3. Run your SPARQL competency queries for evaluation/demonstration.
    # 4. Translate the graph with twin.to_asp().
    # 5. Call reasoner.decide(...).
    # 6. Send result.actions to simulator.step(...).
    # 7. Repeat after every environmental change until complete or max_ticks.
    raise NotImplementedError("Implement Task 7 in student_code/src/system.py")


def main() -> None:
    """Read command-line options and invoke the control loop you implement."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario",
        type=Path,
        default=ROOT / "simulator" / "scenarios" / "normal_flow.json",
    )
    parser.add_argument("--max-ticks", type=int, default=60)
    args = parser.parse_args()
    print(run(args.scenario, args.max_ticks))


if __name__ == "__main__":
    main()
