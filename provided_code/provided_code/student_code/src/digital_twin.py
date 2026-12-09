"""Implement your RDF digital twin here."""


from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from rdflib import BNode, Graph, Literal, Namespace
from rdflib.collection import Collection
from rdflib.namespace import RDF

from student_code.provided.kg_to_asp import asp_name, graph_to_asp
from student_code.provided.owl_reasoner import run_owl_reasoner

EX = Namespace("https://example.org/krr-manufacturing#")



"""Update the RDF graph from the latest simulator state.

        TODO Task 3:
        - rebuild the graph from the ontology and current asserted facts;
        - preserve observation history if desired;
        - represent current machine states without retaining stale states;
        - represent products and production jobs;
        - represent next and completed operations and current assignments;
        - translate sensor observations into RDF individuals;
        - invoke self.reason() after the explicit graph is complete.
        """

"""Represent the current manufacturing state as an OWL-expanded RDF graph."""

class DigitalTwin:
    def __init__(self, ontology_path: Path) -> None:
        self.ontology_path = ontology_path
        self.graph = Graph()
        self.entity_names: dict[str, str] = {}

    def update(
        self,
        snapshot: dict[str, Any],
        observations: Iterable[dict[str, Any]],
    ) -> None:
        """Replace current facts and materialize their OWL consequences."""
        graph = Graph()
        graph.parse(self.ontology_path, format="turtle")
        graph.bind("", EX)
        self.entity_names.clear()

        for identifier, machine in snapshot["machines"].items():
            self.remember(identifier)
            resource = EX[identifier]

            graph.add((resource, RDF.type, EX[machine["machine_type"]]))
            graph.add((resource, EX.locatedAt, EX[machine["workstation"]]))
            graph.add((EX[machine["sensor"]], EX.monitorsMachine, resource))
            graph.add((resource, EX.hasState, Literal(machine["state"])))
            graph.add((resource, EX.remainingTicks, Literal(machine["remaining"])))

        for identifier, product in snapshot["products"].items():
            resource = EX[identifier]

            graph.add((resource, RDF.type, EX.Product))
            graph.add((resource, EX.productType, Literal(product["product_type"])))

        for identifier, job in snapshot["jobs"].items():
            self.remember(identifier)
            resource = EX[identifier]

            graph.add((resource, RDF.type, EX.ProductionJob))
            graph.add((resource, EX.producesProduct, EX[job["product"]]))
            graph.add((resource, EX.hasState, Literal(job["state"])))

            # An RDF list preserves the order of the required operations.
            operations = [EX[operation] for operation in job["route"]]
            route = BNode() if operations else RDF.nil
            Collection(graph, route, operations)
            graph.add((resource, EX.operationRoute, route))

            for operation in job["completed_operations"]:
                graph.add((resource, EX.completedOperation, EX[operation]))

            if job["next_operation"] is not None:
                graph.add((resource, EX.nextOperation, EX[job["next_operation"]]))

            if job["assigned_machine"] is not None:
                graph.add((resource, EX.assignedMachine, EX[job["assigned_machine"]]))

        # Store observations from this update separately from current state.
        for observation in observations:
            resource = BNode()
            event_type = observation["type"]

            graph.add((resource, RDF.type, EX.Observation))
            graph.add((resource, EX.observationTick, Literal(observation["tick"])))
            graph.add((resource, EX.eventType, Literal(event_type)))

            if event_type == "SensorObservation":
                graph.add((resource, RDF.type, EX.SensorObservation))
                graph.add((resource, EX.reportedBy, EX[observation["sensor"]]))
                graph.add((resource, EX.observedMachine, EX[observation["observes"]]))
                graph.add((resource, EX.observedProperty, Literal(observation["property"])))
                graph.add((resource, EX.observedValue, Literal(observation["value"])))
            else:
                payload = {
                    key: value
                    for key, value in observation.items()
                    if key not in {"tick", "type"}
                }
                graph.add((resource, EX.eventPayload, Literal(json.dumps(payload, sort_keys=True))))

        self.graph = graph
        self.reason()

    def reason(self) -> None:
        """Materialize OWL 2 RL over the current asserted graph."""
        self.graph = run_owl_reasoner(self.graph)

    def query_file(self, path: Path) -> list[dict[str, str]]:
        """Run a SPARQL SELECT query and return its results for display."""
        rows = self.graph.query(path.read_text(encoding="utf-8"))
        return [
            {str(key): str(value) for key, value in row.asdict().items()}
            for row in rows
        ]

    def to_asp(self) -> str:
        """Export the graph through the project's ASP adapter."""
        return graph_to_asp(self.graph)

    def remember(self, identifier: str) -> None:
        """Register a simulator ID so it can be recovered after normalization."""
        self.entity_names[asp_name(identifier)] = identifier

    def simulator_name(self, identifier: str) -> str:
        """Resolve a normalized ASP name back to its simulator ID."""
        return self.entity_names.get(
            identifier, identifier.upper() if identifier.startswith("m") else identifier
        )