"""Provided Clingo invocation and assign/2-to-simulator action adapter."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import clingo


# DigitalTwin supplies this method; the adapter need not know its RDF model.
class NameResolver(Protocol):
    def simulator_name(self, identifier: str) -> str: ...


@dataclass
class ReasoningResult:
    """Simulator actions and shown ASP atoms from the selected answer set."""
    actions: list[dict[str, str]]
    inferred: list[str]


class AspReasoner:
    def __init__(self, rules_path: Path) -> None:
        self.rules = rules_path.read_text(encoding="utf-8")

    def decide(self, facts: str, names: NameResolver) -> ReasoningResult:
        # Create a fresh solver so facts from previous factory states do not persist.
        # optN supports optional optimization statements in your ASP program.
        control = clingo.Control(["--opt-mode=optN", "--warn=none"])
        control.add("base", [], facts + "\n" + self.rules)
        # Grounding replaces rule variables with relevant constants before solving.
        control.ground([("base", [])])
        best_symbols: list[clingo.Symbol] = []

        def save_model(model: clingo.Model) -> None:
            nonlocal best_symbols
            # Keep the last model reported, including the final optimum if optimized.
            # Only atoms selected by #show directives are returned here.
            best_symbols = model.symbols(shown=True)

        result = control.solve(on_model=save_model)
        if not result.satisfiable:
            raise RuntimeError("ASP program has no answer set")
        # assign(Job,Machine) is the interface contract with the simulator.
        # Other shown atoms remain available as diagnostic reasoning output.
        actions = [
            {
                "type": "assign_job",
                "job": names.simulator_name(str(symbol.arguments[0])),
                "machine": names.simulator_name(str(symbol.arguments[1])),
            }
            for symbol in best_symbols
            if symbol.name == "assign"
        ]
        return ReasoningResult(
            actions=sorted(actions, key=lambda action: (action["job"], action["machine"])),
            inferred=sorted(str(symbol) for symbol in best_symbols),
        )
