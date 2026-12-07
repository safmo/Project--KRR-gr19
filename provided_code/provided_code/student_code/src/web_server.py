"""Diagnostic web dashboard usable even while your implementation is incomplete."""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from simulator.simulator import ManufacturingSimulator
from student_code.src.asp_reasoner import AspReasoner
from student_code.src.digital_twin import DigitalTwin

STUDENT = ROOT / "student_code"
WEB = STUDENT / "web"
SCENARIOS = {
    "normal": ROOT / "simulator" / "scenarios" / "normal_flow.json",
    "failure": ROOT / "simulator" / "scenarios" / "machine_unavailable.json",
}


def representation_view(graph: Graph) -> Graph:
    """Copy domain statements for display without changing the reasoning graph."""
    view = Graph()
    for prefix, namespace in graph.namespaces():
        view.bind(prefix, namespace)
    vocabulary = tuple(str(namespace) for namespace in (OWL, RDF, RDFS, XSD))
    for subject, predicate, obj in graph:
        # OWL RL generates reflexive equality for resources and vocabulary terms.
        if predicate == OWL.sameAs and subject == obj:
            continue
        # Hide statements defining standard vocabulary, but retain its use in
        # domain axioms (including blank-node restrictions and inferred types).
        if isinstance(subject, URIRef) and str(subject).startswith(vocabulary):
            continue
        view.add((subject, predicate, obj))
    return view


class StudentDashboard:
    def __init__(self) -> None:
        self.scenario_name = "normal"
        self.asp_facts = ""
        self.inferred: list[str] = []
        self.actions: list[dict[str, str]] = []
        self.runtime_error: str | None = None
        self.reset("normal")

    def checks(self) -> list[dict[str, object]]:
        # Progress hints only: these checks do not validate modeling choices
        # or correctness. The query check only detects additional files, not inference.
        # Remove TODO markers when each task is implemented.
        ontology = (STUDENT / "ontology/manufacturing.ttl").read_text(encoding="utf-8")
        digital_twin = (STUDENT / "src/digital_twin.py").read_text(encoding="utf-8")
        adapter = (STUDENT / "provided/kg_to_asp.py").read_text(encoding="utf-8")
        asp = (STUDENT / "asp/decision.lp").read_text(encoding="utf-8")
        system = (STUDENT / "src/system.py").read_text(encoding="utf-8")
        queries = sorted((STUDENT / "queries").glob("*.rq"))
        return [
            self._check("Task 2", "Ontology and OWL inference", "student_code/ontology/manufacturing.ttl",
                        "TODO Task 2" not in ontology,
                        "Define the vocabulary, factory individuals, and inferred capabilities."),
            self._check("Task 3", "RDF digital-twin update", "student_code/src/digital_twin.py",
                        "Implement Task 3" not in digital_twin and "NotImplementedError" not in digital_twin,
                        "Implement DigitalTwin.update() and invoke the OWL reasoner."),
            self._check("Task 4", "SPARQL competency queries", "student_code/queries/",
                        len(queries) > 1 and all("TODO Task 4" not in q.read_text(encoding="utf-8") and "FILTER(false)" not in q.read_text(encoding="utf-8") for q in queries),
                        "Add your own competency queries, including one retrieving OWL-inferred knowledge."),
            self._check("Task 5", "KG-to-ASP translation", "student_code/provided/kg_to_asp.py",
                        "TODO Task 5" not in adapter and "NotImplementedError" not in adapter,
                        "Complete the machine and job mappings needed by your ASP rules."),
            self._check("Task 6", "ASP job assignment", "student_code/asp/decision.lp",
                        "TODO Task 6" not in asp,
                        "Add readiness, suitability, a choice rule, and constraints."),
            self._check("Task 7", "Closed control loop", "student_code/src/system.py",
                        "TODO Task 7" not in system and "NotImplementedError" not in system,
                        "Connect observations, RDF/OWL, ASP, and simulator actions."),
        ]

    @staticmethod
    def _check(task: str, title: str, path: str, complete: bool, missing: str) -> dict[str, object]:
        return {"task": task, "title": title, "path": path, "complete": complete, "missing": missing}

    def reset(self, scenario_name: str) -> dict:
        """Start a fresh simulator and run your components on its initial state."""
        if scenario_name not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario_name}")
        self.scenario_name = scenario_name
        self.simulator = ManufacturingSimulator.from_file(SCENARIOS[scenario_name])
        self.twin = DigitalTwin(STUDENT / "ontology/manufacturing.ttl")
        self.reasoner = AspReasoner(STUDENT / "asp/decision.lp")
        self.observations = self.simulator.observations()
        self.history = []
        self.inferred = []
        self.actions = []
        self._evaluate_student_code()
        return self.state()

    def step(self) -> dict:
        """Apply the displayed decision, advance one tick, and compute the next."""
        if self.ready and not self.simulator.is_complete():
            self.observations = self.simulator.step(self.actions)
            self.history.extend(self.observations)
            self._evaluate_student_code()
        return self.state()

    @property
    def ready(self) -> bool:
        return all(bool(item["complete"]) for item in self.checks()) and self.runtime_error is None

    def _evaluate_student_code(self) -> None:
        # The dashboard drives components directly; it does not call your run().
        # You still implement and demonstrate that independent loop for Task 7.
        self.runtime_error = None
        self.asp_facts = ""
        self.inferred, self.actions = [], []
        try:
            self.twin.update(self.simulator.snapshot(), self.observations)
            self.asp_facts = self.twin.to_asp()
            result = self.reasoner.decide(self.asp_facts, self.twin)
            self.inferred, self.actions = result.inferred, result.actions
        except NotImplementedError as error:
            self.runtime_error = str(error)
        except Exception as error:
            self.runtime_error = f"{type(error).__name__}: {error}"

    def state(self) -> dict:
        """Build the JSON payload rendered by web/app.js."""
        checks = self.checks()
        snapshot = self.simulator.snapshot()
        visible = representation_view(self.twin.graph)
        counts = {name: sum(job["state"] == name for job in snapshot["jobs"].values())
                  for name in ("Waiting", "Processing", "Completed")}
        return {
            "scenario": self.scenario_name,
            "ready": all(bool(item["complete"]) for item in checks) and self.runtime_error is None,
            "checks": checks,
            "runtimeError": self.runtime_error,
            "tick": self.simulator.tick,
            "complete": self.simulator.is_complete(),
            "snapshot": snapshot,
            "jobCounts": counts,
            "history": self.history[-60:],
            "decision": self.actions,
            "queries": self._query_results(),
            "observations": self.observations,
            "rdfTriples": len(self.twin.graph),
            "rdfGraph": visible.serialize(format="turtle") if len(visible) else "",
            "rdfGraphFull": self.twin.graph.serialize(format="turtle") if len(self.twin.graph) else "",
            "rdfVisibleTriples": len(visible),
            "aspFacts": self.asp_facts.splitlines(),
            "inferred": self.inferred,
            "actions": self.actions,
        }

    def _query_results(self) -> list[dict]:
        """Display your query files independently; an unfinished query cannot break the page."""
        results = []
        for path in sorted((STUDENT / "queries").glob("*.rq")):
            entry = {"title": path.stem.replace("_", " "), "columns": [], "rows": []}
            try:
                query = self.twin.graph.query(path.read_text(encoding="utf-8"))
                if query.type != "SELECT":
                    raise ValueError("The dashboard table supports SELECT queries; run other query forms separately.")
                entry["columns"] = [str(variable) for variable in query.vars]
                entry["rows"] = [{str(key): str(value) for key, value in row.asdict().items()} for row in query]
            except Exception as error:
                entry["error"] = str(error)
            results.append(entry)
        return results


# One shared demonstration session is used by this local teaching server.
SESSION = StudentDashboard()


class Handler(BaseHTTPRequestHandler):
    # GET serves the dashboard files and current state; POST changes the simulation.
    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/state":
            self._json(SESSION.state())
        else:
            self._static(path)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            if path == "/api/step":
                self._json(SESSION.step())
            elif path == "/api/reset":
                self._json(SESSION.reset(self._request_json().get("scenario", "normal")))
            else:
                self._json({"error": "Not found"}, 404)
        except ValueError as error:
            self._json({"error": str(error)}, 400)

    def _static(self, request_path: str) -> None:
        relative = "index.html" if request_path == "/" else request_path.lstrip("/")
        # Restrict static requests to files inside the dashboard directory.
        target = (WEB / relative).resolve()
        if WEB.resolve() not in target.parents or not target.is_file():
            self.send_error(404)
            return
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{mimetypes.guess_type(target.name)[0] or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _request_json(self) -> dict:
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def _json(self, payload: dict, status: int = 200) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Project dashboard: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
