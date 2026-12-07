"""Provided OWL 2 RL materialization helper for RDFLib graphs."""

from owlrl import DeductiveClosure, OWLRL_Semantics
from rdflib import Graph


def run_owl_reasoner(graph: Graph) -> Graph:
    """Return an OWL 2 RL closure without modifying the input graph.

    Supply the ontology and current asserted facts on each update. Reusing a
    previously expanded graph would retain conclusions from outdated facts.
    """
    result = Graph()
    # Preserve readable namespace prefixes when the result is serialized.
    for prefix, namespace in graph.namespaces():
        result.bind(prefix, namespace)

    # Copy asserted triples so expansion does not mutate the caller's graph.
    for triple in graph:
        result.add(triple)
        
    # Forward chaining adds the consequences supported by OWL 2 RL rules.
    DeductiveClosure(OWLRL_Semantics).expand(result)
    return result
