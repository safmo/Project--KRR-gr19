# Flexible Manufacturing Simulator

The simulator provides three workstations, six machines, three product routes,
production jobs, machine-state sensors, dynamic arrivals, and machine
failure/recovery. Transportation and buffers are abstracted away; they are not
separate simulated resources. Component-level sensors are not provided.

The knowledge-based system controls production assignment only:

```json
{"type": "assign_job", "job": "JobA1", "machine": "M1"}
```

From the code root (the folder containing `simulator/`), run the simulator demo with `python3 simulator/demo.py`.
See `../student_code/README.md` for your controller.

`snapshot()` returns the current machines, products, and jobs, including job
routes, completed operations, and the next operation. Machine capabilities are
omitted: you derive these through your ontology. `observations()` returns
and consumes pending events; `step(actions)` applies assignments, advances one
tick, and returns the resulting events.

When a processing machine becomes unavailable, its job returns to Waiting and
its assignment is cleared. The interrupted operation is not marked complete;
it can restart on a suitable available machine. Completed operations are kept.
The controller must update its knowledge and choose any new assignment.

`is_complete()` waits for future scheduled job arrivals as well as completion of
existing jobs, so a quiet interval does not end a scenario prematurely.
