"""Public tests for provided interfaces; these do not test the project solution."""

from pathlib import Path
import unittest
from unittest.mock import patch

from rdflib import Graph

from simulator.simulator import ManufacturingSimulator
from student_code.src.web_server import StudentDashboard
from student_code.src.digital_twin import DigitalTwin


ROOT = Path(__file__).resolve().parents[2]


# These checks exercise supplied infrastructure, not your completed KR/ASP design.
class ProvidedInterfaceTest(unittest.TestCase):
    def test_student_ontology_is_valid_turtle(self) -> None:
        Graph().parse(ROOT / "student_code" / "ontology" / "manufacturing.ttl", format="turtle")

    def test_simulator_hides_machine_capabilities(self) -> None:
        simulator = ManufacturingSimulator.from_file(ROOT / "simulator" / "scenarios" / "normal_flow.json")
        self.assertTrue(all("capabilities" not in machine for machine in simulator.snapshot()["machines"].values()))

    def test_simulator_accepts_valid_assignment_shape(self) -> None:
        simulator = ManufacturingSimulator.from_file(ROOT / "simulator" / "scenarios" / "normal_flow.json")
        result = simulator.apply_action({"type": "assign_job", "job": "JobA1", "machine": "M1"})
        self.assertTrue(result["accepted"])

    def test_dashboard_reports_adapter_errors_without_repeating_export(self) -> None:
        dashboard = StudentDashboard()
        with patch.object(dashboard.twin, "update"), patch.object(
            dashboard.twin, "to_asp", side_effect=ValueError("Incomplete mapping")
        ) as export:
            dashboard._evaluate_student_code()
            state = dashboard.state()
        self.assertIn("Incomplete mapping", state["runtimeError"])
        self.assertFalse(state["ready"])
        self.assertEqual([], state["actions"])
        export.assert_called_once()

    def test_completion_waits_for_future_job_arrivals(self) -> None:
        simulator = ManufacturingSimulator({
            "initial_jobs": [],
            "scheduled_events": [
                {"tick": 2, "event": "new_job", "job": "JobLater", "product_type": "ProductA"}
            ],
        })
        self.assertFalse(simulator.is_complete())
        simulator._create_job({"job": "JobFirst", "product_type": "ProductA"})
        simulator.jobs["JobFirst"].state = "Completed"
        self.assertFalse(simulator.is_complete())
        simulator.step()
        simulator.step()
        self.assertIn("JobLater", simulator.jobs)
        self.assertFalse(simulator.is_complete())
        simulator.jobs["JobLater"].state = "Completed"
        self.assertTrue(simulator.is_complete())

    def test_dashboard_starts_with_incomplete_work(self) -> None:
        # Simulate unfinished work independently of your actual implementation.
        with patch.object(DigitalTwin, "update", side_effect=NotImplementedError("Implement Task 3")):
            state = StudentDashboard().state()
        self.assertFalse(state["ready"])
        self.assertIn("Implement Task 3", state["runtimeError"])
        self.assertEqual(6, len(state["checks"]))


if __name__ == "__main__":
    unittest.main()
