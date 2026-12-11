"""RDF-to-ASP adapter (Task 5), completed from the provided starting point.

Exports OWL-inferred capabilities together with the current machine states and
production-job information (state, ordered route, completed operations, current
assignment) needed by asp/decision.lp. See graph_to_asp() for the predicates.

Keep the mappings consistent with the ontology, ASP rules, and identifier mapping used to translate decisions back to simulator entities. The provided action adapter expects ASP decisions in the form assign(Job,Machine).
"""

from __future__ import annotations

import re
from typing import Any

from rdflib import Graph, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF

# Change this namespace if your ontology uses a different base IRI.
EX = Namespace("https://example.org/krr-manufacturing#")


def asp_name(value: str) -> str:
    """Normalize an identifier to an ASP constant; keep entity names unique."""
    name = re.sub(r"[^a-zA-Z0-9_]", "_", value).lower()
    return name if not name[:1].isdigit() else f"id_{name}"


def local_name(resource: Any) -> str:
    # Default ontology IRIs use fragment names, such as ...#M1.
    # Adapt this extraction if your ontology uses another IRI structure.
    return str(resource).rsplit("#", 1)[-1]


def term(resource: Any) -> str:
    """ASP constant for an RDF resource (IRI local name) or a state literal."""
    return asp_name(local_name(resource))


def graph_to_asp(graph: Graph) -> str:
    """Translate the OWL-expanded digital-twin graph into ASP input facts.

    The graph passed in must already be expanded by the OWL 2 RL reasoner, so
    inferred triples (machine classification and capabilities) are included.

    Exported predicates (constants are normalized with ``asp_name``):

    ======================== ===================================================
    machine(M)               M has type :Machine (inferred from its subclass)
    machine_state(M,S)       current operational state: idle/processing/unavailable
    capable(M,O)             M :canPerformOperation O (inferred from the type axioms)
    operation(O)             O is an :Operation individual
    job(J)                   J has type :ProductionJob
    job_state(J,S)           current job state: waiting/processing/completed
    route_step(J,I,O)        O is the I-th operation (1-based) of J's ordered route
    completed_operation(J,O) J has already completed operation O
    next_operation(J,O)      next operation as recorded in the KG (cross-check)
    assigned(J,M)            J is currently assigned to (processed by) M
    ======================== ===================================================

    Missing information never becomes a positive fact. A machine without a
    state is not exported as idle and a job without a state is not exported as
    waiting, so the ASP rules treat them as unavailable / not ready. A job is
    never treated as finished just because it lacks a next operation: its
    progress comes from its route and the operations recorded as completed.
    """
    facts: set[str] = set()

    # Capabilities are not asserted on M1-M6: owlrl derives them from the
    # owl:hasValue restrictions on each machine type (e.g. DrillingMachine).
    for machine, operation in graph.subject_objects(EX.canPerformOperation):
        facts.add(f"capable({term(machine)},{term(operation)}).")

    for operation in graph.subjects(RDF.type, EX.Operation):
        if isinstance(operation, URIRef):
            facts.add(f"operation({term(operation)}).")

    # Machines and jobs share :hasState, so they are separated by their
    # (inferred) class membership rather than by the state value itself.
    for machine in set(graph.subjects(RDF.type, EX.Machine)):
        if not isinstance(machine, URIRef):
            continue
        name = term(machine)
        facts.add(f"machine({name}).")
        for state in graph.objects(machine, EX.hasState):
            facts.add(f"machine_state({name},{asp_name(str(state))}).")

    for job in set(graph.subjects(RDF.type, EX.ProductionJob)):
        if not isinstance(job, URIRef):
            continue
        name = term(job)
        facts.add(f"job({name}).")
        for state in graph.objects(job, EX.hasState):
            facts.add(f"job_state({name},{asp_name(str(state))}).")

        # The route is an RDF list, so the order of operations is preserved.
        route = graph.value(job, EX.operationRoute)
        if route is not None:
            for index, operation in enumerate(Collection(graph, route), start=1):
                facts.add(f"route_step({name},{index},{term(operation)}).")

        for operation in graph.objects(job, EX.completedOperation):
            facts.add(f"completed_operation({name},{term(operation)}).")
        for operation in graph.objects(job, EX.nextOperation):
            facts.add(f"next_operation({name},{term(operation)}).")
        for machine in graph.objects(job, EX.assignedMachine):
            facts.add(f"assigned({name},{term(machine)}).")

    return "\n".join(sorted(facts)) + "\n"
