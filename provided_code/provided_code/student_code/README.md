# Your Starter Code: Knowledge-Enabled Digital Twin

This folder contains the starter code for your project. The shared physical simulator is in `../simulator/`. The completed solution is not required to understand or modify the provided interfaces.

## What is provided

The following components are provided. The KG-to-ASP adapter is a partial example you must complete; the other components can normally be used as supplied:

- `../simulator/`: physical factory, scenarios, observations, and action API.
- `provided/owl_reasoner.py`: OWL 2 RL materialization helper using `owlrl` and RDFLib.
- `provided/kg_to_asp.py`: partial RDF-to-ASP example exporting capabilities; complete it for your ontology and ASP design.
- `src/asp_reasoner.py`: Clingo invocation and conversion of `assign/2` atoms into simulator actions.
- `tests/test_interfaces.py`: checks only the provided interfaces.

The provided code does not decide which jobs are ready or which assignments are valid. Those are project tasks.

## What you must complete

### Task 1: Understand the physical world

Read the manufacturing environment description and simulator README. Identify the required knowledge and formulate competency questions before designing your ontology.

### Task 2: Ontology

Complete `ontology/manufacturing.ttl` with classes, properties, hierarchy, restrictions, and static factory individuals. Machine capabilities must be inferred from machine types. Do not assert capabilities directly on `M1`-`M6`.

Choose vocabulary appropriate to your ontology. The partial KG-to-ASP adapter demonstrates only how to export `canPerformOperation` links as `capable/2` facts. You may modify this example, including its namespace and property name. Complete the remaining mappings to support your ASP rules, keeping identifier mappings consistent with simulator entities.

Use OWL 2 RL-compatible axioms, such as `owl:hasValue` restrictions for named operation capabilities. `owlrl` implements OWL 2 RL rule-based inference, rather than arbitrary OWL DL reasoning.

### Task 3: RDF digital twin

Implement `DigitalTwin.update()` in `src/digital_twin.py`:

1. Load the ontology and represent the current simulator facts in an RDFLib graph.
2. Convert simulator machines, products, jobs, and observations to RDF.
3. Replace outdated current-state values instead of accumulating them.
4. Preserve historical observations if useful.
5. Call `self.reason()` after adding explicit facts.

`self.reason()` invokes the provided `owlrl` helper. The inferred graph is stored back in `self.graph` for SPARQL and ASP extraction.

### Task 4: SPARQL

`queries/available_machines.rq` is one complete example using the example vocabulary and literal states. Adapt it to your ontology as needed. Develop your own additional queries based on your competency questions and save them as `.rq` files in `queries/`; choose the filenames yourself. At least one of your queries must retrieve OWL-inferred knowledge, such as machine capabilities. Explain which answers depend on reasoning.

Execute a query with:

```python
rows = twin.query_file(Path("student_code/queries/available_machines.rq"))
```

### Task 5: Translate knowledge graph facts into ASP

Complete `provided/kg_to_asp.py`. The adapter currently exports only capability facts, for example:

```prolog
capable(m1,drilling).
```

Add the machine and job information your ASP program needs to determine readiness, availability, and suitable assignments. You decide how to represent and export states and operation requirements. Do not interpret missing information as completion without justifying that assumption.

### Task 6: ASP assignment

Complete `asp/decision.lp` using the facts exported in Task 5. Your ASP program must derive readiness and suitability, generate assignments with a choice rule, and enforce the constraints stated in the assignment. Include `#show assign/2.` so the provided adapter can retrieve your decisions. Selected decisions must use the predicate `assign(Job,Machine)` because the provided Clingo adapter converts that predicate into simulator actions.

### Task 7: Close the loop

Implement `run()` in `src/system.py`. The intended data flow is:

```text
simulator.snapshot() + observations
        -> DigitalTwin.update()
        -> OWL 2 RL inference with owlrl
        -> SPARQL queries and twin.to_asp()
        -> AspReasoner.decide()
        -> simulator.step(result.actions)
        -> repeat
```

The simulator accepts a list of concurrent actions:

```python
[
    {"type": "assign_job", "job": "JobA1", "machine": "M1"},
    {"type": "assign_job", "job": "JobB1", "machine": "M3"},
]
```

Transportation and buffers are abstracted away; no separate planning is required.

## Recommended order

1. Model and validate the ontology in an ontology editor.
2. Implement RDF updates and inspect serialized Turtle.
3. Verify that `owlrl` adds inferred `canPerformOperation` triples.
4. Develop and test your own SPARQL queries using the supplied query as an example.
5. Complete the KG-to-ASP adapter and inspect the facts returned by `twin.to_asp()`.
6. Implement and test `decision.lp` independently.
7. Complete the control loop and test both scenarios.

## Setup and public tests

Reasoning uses `owlrl` directly with RDFLib; Java is not required. From the code root (the folder containing `student_code/` and `simulator/`):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r student_code/requirements.txt
.venv/bin/python -m unittest discover -s student_code/tests -v
```

The public tests validate only file syntax and simulator interfaces. Passing them does not mean the project tasks are complete.

## Your project dashboard

The dashboard starts even while the project TODOs are unfinished:

```bash
.venv/bin/python -m student_code.src.web_server
```

Open `http://127.0.0.1:8001`. It reports which tasks are incomplete and points to the corresponding files. Task checks are progress hints based on remaining TODO markers and the presence of additional query files, not correctness tests. Remove the corresponding TODO markers after implementing each task. Step is disabled until these progress checks pass and initialization succeeds. Restart the dashboard after changing Python code or ASP rules so the new implementation is loaded. The dashboard calls your components directly; demonstrate your Task 7 control loop separately. The factory overview and seven-stage detail tabs match the teaching dashboard. As you implement the tasks, they display observations, RDF, your query results, ASP facts, reasoning output, assignments, and current job states. The RDF view hides equality and vocabulary noise; expand the full graph to inspect it. Query errors appear in their own panels. Step and Run remain disabled until the progress checks pass and initialization succeeds.

After implementing the TODOs, run:

```bash
.venv/bin/python -m student_code.src.system
.venv/bin/python -m student_code.src.system \
  --scenario simulator/scenarios/machine_unavailable.json
```

Search for all remaining work with:

```bash
rg "TODO|NotImplementedError" student_code
```

## Report and oral examination

Submit your complete implementation as a ZIP file, including the files needed to run it and a README with setup and execution instructions. Exclude virtual environments and temporary files. Submit your 4–6 page report separately as a PDF, using the separately provided `project_report_template.tex`. Include a dedicated discussion of the benefits and limitations of KRR in your digital twin, supported by your implementation and evaluation. See the project description for all deliverables.

Each group has 20 minutes for a brief system demonstration and a short course oral examination. Be prepared to answer a few questions about your solution and the course concepts applied in the project.
