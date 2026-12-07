"""Partial RDF-to-ASP adapter provided as a starting point.

Complete this file to match your ontology and ASP design.
Only capability export is demonstrated; you may modify that example too.

The vocabulary and input fact predicates below are defaults, not requirements.

Keep the mappings consistent with the ontology, ASP rules, and identifier mapping used to translate decisions back to simulator entities. The provided action adapter expects ASP decisions in the form assign(Job,Machine).
"""

from __future__ import annotations

import re
from typing import Any

from rdflib import Graph, Namespace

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


def graph_to_asp(graph: Graph) -> str:
    """Export example capability facts; complete the remaining mappings."""
    facts: set[str] = set()
    # Example: export capability links from the OWL-expanded graph.
    # Adapt the namespace, property, and ASP predicate to your own design.
    for machine, operation in graph.subject_objects(EX.canPerformOperation):
        machine_name = asp_name(local_name(machine))
        operation_name = asp_name(local_name(operation))
        facts.add(f"capable({machine_name},{operation_name}).")

    # TODO Task 5: export the current machine and job information needed by
    # your ASP rules. Choose mappings consistent with your ontology and rules.
    # Include enough knowledge to determine readiness and valid assignments.

    return "\n".join(sorted(facts)) + "\n"
