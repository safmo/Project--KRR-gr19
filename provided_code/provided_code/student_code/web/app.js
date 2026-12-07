// Presentation only: your ontology, RDF updates, translation, ASP rules, and
// independent control loop remain the implementation tasks.
const ui = {
  scenario: document.querySelector('#scenario'),
  reset: document.querySelector('#reset'),
  step: document.querySelector('#step'),
  run: document.querySelector('#run'),
  tick: document.querySelector('#tick'),
  productTotal: document.querySelector('#product-total'),
  completedTotal: document.querySelector('#completed-total'),
  tripleTotal: document.querySelector('#triple-total'),
  systemState: document.querySelector('#system-state'),
  knowledgeFlow: document.querySelector('#knowledge-flow'),
  decisionSummary: document.querySelector('#decision-summary'),
  factory: document.querySelector('#factory-flow'),
  observe: document.querySelector('#observe'),
  represent: document.querySelector('#represent pre'),
  reasoning: document.querySelector('#reasoning'),
  queries: document.querySelector('#queries'),
  decision: document.querySelector('#decision'),
  action: document.querySelector('#action'),
  facts: document.querySelector('#facts pre'),
  error: document.querySelector('#error'),
};

let state;
let timer = null;

const escapeHtml = (value) => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#039;');

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!response.ok) throw new Error((await response.json()).error || 'Request failed');
  return response.json();
}

function jobMarkup(jobs) {
  if (!jobs.length) return '<p class="empty">No jobs</p>';
  return `<div class="products">${jobs.map((job) =>
    `<span class="product ${job.state.toLowerCase()}">${escapeHtml(job.id)} · ${escapeHtml(job.next_operation || job.state)}</span>`
  ).join('')}</div>`;
}

function machineMarkup(machine) {
  const job = machine.job ? state.snapshot.jobs[machine.job] : null;
  return `<div class="machine-row">
    <div><strong>${escapeHtml(machine.id)}</strong><span>${escapeHtml(machine.machine_type)}</span></div>
    <span class="machine-state ${machine.state.toLowerCase()}">${escapeHtml(machine.state)}</span>
    ${job ? `<small>${escapeHtml(job.id)} · ${escapeHtml(job.next_operation || 'finishing')}</small>` : ''}
  </div>`;
}

function workstationMarkup(workstation) {
  const machines = Object.values(state.snapshot.machines).filter((machine) => machine.workstation === workstation);
  return `<article class="station workstation">
    <header class="station-header"><div><p class="station-label">Workstation</p><h3>${escapeHtml(workstation)}</h3></div></header>
    <div class="machine-list">${machines.map(machineMarkup).join('')}</div>
  </article>`;
}

function actionText(actions) {
  if (!actions || !actions.length) return state.complete ? 'Production complete' : 'No assignments selected';
  return actions.map((action) => `${action.job} → ${action.machine}`).join(' · ');
}

function renderKnowledgeFlow() {
  const observationTypes = [...new Set(state.observations.map((event) => event.type))];
  const queryRows = state.queries.reduce((total, query) => total + query.rows.length, 0);
  const derived = state.inferred.filter((fact) => !fact.startsWith('assign('));
  const actionResults = state.observations.filter((event) => event.type === 'ActionResult');
  const stages = [
    {
      number: '01', label: 'Observe',
      outcome: state.observations.length ? `${state.observations.length} events · ${observationTypes.join(', ')}` : 'Initial snapshot loaded',
      source: 'simulator/simulator.py · step()',
    },
    {
      number: '02', label: 'Represent', outcome: `${state.rdfTriples} RDF triples`,
      source: 'student_code/src/digital_twin.py · update()',
    },
    {
      number: '03', label: 'Query', outcome: `${queryRows} rows from ${state.queries.length} queries`,
      source: 'student_code/src/web_server.py · _query_results()',
    },
    {
      number: '04', label: 'Translate', outcome: `${state.aspFacts.length} ASP facts`,
      source: 'student_code/provided/kg_to_asp.py · graph_to_asp()',
    },
    {
      number: '05', label: 'Reason', outcome: `${derived.length} derived conclusions`,
      source: 'student_code/asp/decision.lp',
    },
    {
      number: '06', label: 'Decide', outcome: actionText(state.decision),
      source: 'student_code/src/asp_reasoner.py · decide()',
    },
    {
      number: '07', label: 'Act',
      outcome: actionResults.length ? `${actionResults.filter((item) => item.accepted).length}/${actionResults.length} assignments accepted` : 'Awaiting first step',
      source: 'simulator/simulator.py · apply_action()',
    },
  ];
  const panels = ['observe', 'represent', 'queries', 'facts', 'reasoning', 'decision', 'action'];
  const selected = document.querySelector('[role="tab"][aria-selected="true"]')?.dataset.tab;
  ui.knowledgeFlow.innerHTML = stages.map((stage, index) => `
    <button class="flow-stage ${panels[index] === selected ? 'selected' : ''}" data-panel="${panels[index]}" aria-label="Inspect ${escapeHtml(stage.label)}">
      <span class="flow-label"><span>${stage.number}</span> ${escapeHtml(stage.label)}</span>
      <span class="flow-outcome">${escapeHtml(stage.outcome)}</span>
    </button>
  `).join('');
  document.querySelector('#implementation-references').innerHTML = stages.map((stage) =>
    `<p><strong>${escapeHtml(stage.number)} ${escapeHtml(stage.label)}</strong><code>${escapeHtml(stage.source)}</code></p>`
  ).join('');
}

function renderFactory() {
  const jobs = Object.values(state.snapshot.jobs);
  const changes = state.observations.filter((event) =>
    ['JobCreated', 'OperationCompleted', 'MachineStateChanged', 'JobInterrupted'].includes(event.type));
  document.querySelector('#latest-changes').textContent = state.tick === 0
    ? 'Initial state · use Step to advance one tick and follow the decision.'
    : changes.length ? 'Latest changes: ' + changes.map((event) => {
        if (event.type === 'MachineStateChanged') return `${event.machine} → ${event.state}`;
        if (event.type === 'JobCreated') return `${event.job} arrived`;
        if (event.type === 'JobInterrupted') return `${event.job} interrupted on ${event.machine}`;
        return `${event.job} completed ${event.operation}`;
      }).join(' · ')
    : 'Latest changes: active operations advanced one tick.';
  ui.factory.innerHTML = [
    `<article class="station buffer"><header class="station-header"><div><p class="station-label">Queue</p><h3>Waiting jobs</h3></div></header>${jobMarkup(jobs.filter((job) => job.state === 'Waiting'))}</article>`,
    '<div class="flow-arrow" aria-hidden="true">→</div>',
    workstationMarkup('WS1'),
    '<div class="flow-arrow" aria-hidden="true">→</div>',
    workstationMarkup('WS2'),
    '<div class="flow-arrow" aria-hidden="true">→</div>',
    workstationMarkup('WS3'),
    '<div class="flow-arrow" aria-hidden="true">→</div>',
    `<article class="station output"><header class="station-header"><div><p class="station-label">Output</p><h3>Completed jobs</h3></div></header>${jobMarkup(jobs.filter((job) => job.state === 'Completed'))}</article>`,
  ].join('');
}

function renderReasoning() {
  const inferences = state.inferred.length
    ? state.inferred.map((fact) => `<span class="inference">${escapeHtml(fact)}</span>`).join('')
    : '<p class="empty">No inferred facts</p>';
  ui.reasoning.innerHTML = `<div class="inference-block"><p class="block-label">Clingo answer set</p><div class="inference-list">${inferences}</div></div>`;
}

function eventTable(events, emptyMessage) {
  if (!events.length) {
    return `<p class="empty">${escapeHtml(emptyMessage)}</p>`;
  }
  const rows = events.map((event) => {
    const detail = Object.entries(event).filter(([key]) => !['tick', 'type'].includes(key))
      .map(([key, value]) => `${key}=${typeof value === 'object' ? JSON.stringify(value) : value}`).join(' · ');
    return `<tr><td>${event.tick}</td><td><strong>${escapeHtml(event.type)}</strong></td><td><code>${escapeHtml(detail)}</code></td></tr>`;
  }).join('');
  return `<table class="event-table"><thead><tr><th>Tick</th><th>Event</th><th>Details</th></tr></thead><tbody>${rows}</tbody></table>`;
}

function renderObserve() {
  const current = [...state.observations].reverse();
  const earlier = state.history.slice(0, Math.max(0, state.history.length - state.observations.length)).reverse();
  ui.observe.innerHTML = `<p class="block-label">Current observations</p>${eventTable(current, 'No observations at the initial snapshot')}
    ${earlier.length ? `<details class="history-details"><summary>Earlier events (${earlier.length})</summary>${eventTable(earlier, '')}</details>` : ''}`;
}

function renderDecision() {
  ui.decision.innerHTML = `<p class="block-label">Selected job-machine assignments</p><div class="decision-value">${escapeHtml(actionText(state.decision))}</div>
    <pre>${escapeHtml(JSON.stringify(state.decision, null, 2))}</pre>`;
}

function renderAction() {
  const results = state.observations.filter((event) => event.type === 'ActionResult');
  const accepted = results.filter((result) => result.accepted).length;
  ui.action.innerHTML = results.length
    ? `<div class="action-status ${accepted === results.length ? 'accepted' : 'rejected'}"><strong>${accepted} of ${results.length} assignments accepted</strong><span>Tick ${results[0].tick}</span></div><pre>${escapeHtml(JSON.stringify(results, null, 2))}</pre>`
    : '<p class="empty">No action has been sent to the simulator yet.</p>';
}

function renderQueries() {
  ui.queries.innerHTML = state.queries.map((query) => {
    if (query.error) return `<section class="query-result"><h3>${escapeHtml(query.title)}</h3><p class="runtime-error">${escapeHtml(query.error)}</p></section>`;
    const header = query.columns.map((column) => `<th>?${escapeHtml(column)}</th>`).join('');
    const body = query.rows.length
      ? query.rows.map((row) => `<tr>${query.columns.map((column) => `<td><code>${escapeHtml(row[column] ?? '')}</code></td>`).join('')}</tr>`).join('')
      : `<tr><td colspan="${Math.max(query.columns.length, 1)}" class="empty-cell">No matching resources</td></tr>`;
    const table = query.columns.length
      ? `<div class="query-table-wrap"><table class="event-table query-table"><thead><tr>${header}</tr></thead><tbody>${body}</tbody></table></div>`
      : '<p class="empty">The query returned no variables or rows.</p>';
    return `<section class="query-result">
      <header><h3>${escapeHtml(query.title)}</h3><span>${query.rows.length} row${query.rows.length === 1 ? '' : 's'}</span></header>
      ${table}
    </section>`;
  }).join('');
}

function render() {
  ui.scenario.value = state.scenario;
  ui.tick.textContent = state.tick;
  ui.productTotal.textContent = Object.keys(state.snapshot.jobs).length;
  ui.completedTotal.textContent = state.jobCounts.Completed;
  ui.tripleTotal.textContent = state.rdfTriples;
  ui.systemState.innerHTML = `<i class="${state.complete ? 'complete' : ''}"></i>${state.complete ? 'Complete' : state.ready ? 'Active' : 'Implementation incomplete'}`;
  ui.decisionSummary.innerHTML = state.decision
    ? `Next inferred decision: <strong>${escapeHtml(actionText(state.decision))}</strong>`
    : `<strong>${escapeHtml(actionText(null))}</strong>`;
  ui.step.disabled = !state.ready || state.complete;
  ui.run.disabled = !state.ready || state.complete;
  const done = state.checks.filter((check) => check.complete).length;
  document.querySelector('#progress').textContent = `${done} / ${state.checks.length} implementations detected`;
  document.querySelector('#checks').innerHTML = state.checks.map((check) =>
    `<article class="check ${check.complete ? 'complete' : ''}"><span class="task">${escapeHtml(check.task)}</span><h3>${escapeHtml(check.title)}</h3><p>${escapeHtml(check.complete ? 'Implementation detected' : check.missing)}</p><code>${escapeHtml(check.path)}</code></article>`).join('');
  const runtimeError = document.querySelector('#runtime-error');
  runtimeError.hidden = !state.runtimeError;
  runtimeError.textContent = state.runtimeError ? `Current blocker: ${state.runtimeError}` : '';
  renderKnowledgeFlow();
  renderFactory();
  renderObserve();
  renderReasoning();
  renderQueries();
  renderDecision();
  renderAction();
  ui.represent.textContent = state.rdfGraph;
  document.querySelector('#representation-summary').textContent = `${state.rdfVisibleTriples} domain triples shown; reflexive equality and standard vocabulary statements are hidden.`;
  document.querySelector('#full-rdf-graph').textContent = state.rdfGraphFull;
  ui.facts.textContent = state.aspFacts.join('\n');
  if (state.complete || !state.ready) stopRun();
}

async function step() {
  state = await request('/api/step', { method: 'POST', body: '{}' });
  render();
}

function stopRun() {
  if (timer) clearInterval(timer);
  timer = null;
  ui.run.innerHTML = '<span aria-hidden="true">▶</span> Run';
  ui.run.title = 'Run simulation';
}

function toggleRun() {
  if (timer) return stopRun();
  ui.run.innerHTML = '<span aria-hidden="true">Ⅱ</span> Pause';
  ui.run.title = 'Pause simulation';
  timer = setInterval(() => step().catch(showError), 700);
}

function showError(error) {
  stopRun();
  ui.error.textContent = error.message;
  ui.error.hidden = false;
  setTimeout(() => { ui.error.hidden = true; }, 4000);
}

ui.step.addEventListener('click', () => step().catch(showError));
ui.run.addEventListener('click', toggleRun);
ui.reset.addEventListener('click', async () => {
  stopRun();
  state = await request('/api/reset', { method: 'POST', body: JSON.stringify({ scenario: ui.scenario.value }) });
  render();
});
ui.scenario.addEventListener('change', async () => {
  stopRun();
  state = await request('/api/reset', { method: 'POST', body: JSON.stringify({ scenario: ui.scenario.value }) });
  render();
});

function selectStage(panel) {
  document.querySelectorAll('[role="tab"]').forEach((item) =>
    item.setAttribute('aria-selected', String(item.dataset.tab === panel)));
  document.querySelectorAll('.tab-panel').forEach((item) =>
    item.classList.toggle('active', item.id === panel));
  renderKnowledgeFlow();
}

document.querySelectorAll('[role="tab"]').forEach((tab) =>
  tab.addEventListener('click', () => selectStage(tab.dataset.tab)));
ui.knowledgeFlow.addEventListener('click', (event) => {
  const stage = event.target.closest('[data-panel]');
  if (stage) selectStage(stage.dataset.panel);
});

request('/api/state').then((data) => { state = data; render(); }).catch(showError);
