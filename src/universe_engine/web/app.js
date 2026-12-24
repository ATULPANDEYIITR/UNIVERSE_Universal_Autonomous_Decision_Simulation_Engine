'use strict';

const $ = (id) => document.getElementById(id);
const MAX_SCENARIO_BYTES = 1_048_576;
const strategies = [
  ['expected_value', 'Expected value'],
  ['risk_averse', 'Risk averse'],
  ['risk_seeking', 'Risk seeking'],
  ['lower_confidence', 'Downside aware'],
  ['cvar_robust', 'CVaR robust'],
  ['random', 'Random baseline'],
];
const distributions = [
  ['normal', 'Normal'],
  ['uniform', 'Uniform'],
  ['triangular', 'Triangular'],
  ['lognormal', 'Lognormal'],
];
const sample = {
  name: 'Strategic Portfolio Allocation',
  description: 'Compare decision policies across uncertain alternatives.',
  loss_threshold: 0,
  alternatives: [
    { id: 'stability', name: 'Capital preservation', expected_value: 5.2, volatility: 1.1, distribution: 'normal' },
    { id: 'balanced', name: 'Balanced growth', expected_value: 8.4, volatility: 3, distribution: 'normal' },
    { id: 'growth', name: 'High-growth strategy', expected_value: 11.2, volatility: 6.8, distribution: 'triangular' },
    { id: 'innovation', name: 'Frontier opportunity', expected_value: 12.1, volatility: 10.5, distribution: 'lognormal' },
  ],
  agents: [
    { id: 'expected', name: 'Expected-value analyst', strategy: 'expected_value', risk_factor: 1 },
    { id: 'cautious', name: 'Risk-controlled planner', strategy: 'risk_averse', risk_factor: 1 },
    { id: 'opportunity', name: 'Opportunity seeker', strategy: 'risk_seeking', risk_factor: 0.55 },
    { id: 'robust', name: 'Downside-aware planner', strategy: 'lower_confidence', risk_factor: 1 },
    { id: 'cvar', name: 'CVaR-robust planner', strategy: 'cvar_robust', risk_factor: 1 },
    { id: 'random', name: 'Random benchmark', strategy: 'random', risk_factor: 0 },
  ],
};
let latestResult = null;

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = text;
  return item;
}

function inputField(label, value, type, attrs) {
  const wrapper = node('label', 'field-control');
  wrapper.append(node('span', 'sr-only', label));
  const input = document.createElement('input');
  input.type = type;
  input.value = String(value);
  input.setAttribute('aria-label', label);
  Object.entries(attrs).forEach(([key, val]) => input.setAttribute(key, String(val)));
  wrapper.append(input);
  return { wrapper, input };
}

function selectField(label, value, options, className) {
  const wrapper = node('label', 'field-control');
  wrapper.append(node('span', 'sr-only', label));
  const select = document.createElement('select');
  select.className = className || '';
  select.setAttribute('aria-label', label);
  options.forEach(([optionValue, optionLabel]) => {
    const option = node('option', '', optionLabel);
    option.value = optionValue;
    option.selected = optionValue === value;
    select.append(option);
  });
  wrapper.append(select);
  return { wrapper, select };
}

function removeButton(label) {
  const button = node('button', 'remove-button', '×');
  button.type = 'button';
  button.setAttribute('aria-label', label);
  button.addEventListener('click', () => button.closest('.editable-row, .agent-row').remove());
  return button;
}

function showError(message) {
  $('formError').textContent = message;
  $('formError').hidden = false;
}

function addAlternative(item) {
  if ($('alternativesList').children.length >= 20) {
    showError('A scenario can contain at most 20 alternatives.');
    return;
  }
  const row = node('div', 'editable-row');
  row.dataset.id = item.id || '';
  const name = inputField('Alternative name', item.name, 'text', {
    maxlength: 80, required: true, placeholder: 'Alternative name',
  });
  name.input.dataset.field = 'name';
  const expected = inputField('Expected value', item.expected_value, 'number', {
    step: 'any', min: -1000000, max: 1000000, required: true,
  });
  expected.input.dataset.field = 'expected_value';
  const volatility = inputField('Volatility', item.volatility, 'number', {
    step: 'any', min: 0, max: 1000000, required: true,
  });
  volatility.input.dataset.field = 'volatility';
  const distribution = selectField(
    'Outcome distribution', item.distribution || 'normal', distributions, 'distribution-select',
  );
  distribution.select.dataset.field = 'distribution';
  row.append(
    name.wrapper, expected.wrapper, volatility.wrapper,
    distribution.wrapper, removeButton('Remove alternative'),
  );
  $('alternativesList').append(row);
}

function addAgent(item) {
  if ($('agentsList').children.length >= 25) {
    showError('A scenario can contain at most 25 agents.');
    return;
  }
  const row = node('div', 'agent-row');
  row.dataset.id = item.id || '';
  const name = document.createElement('input');
  name.type = 'text';
  name.value = item.name;
  name.maxLength = 80;
  name.required = true;
  name.placeholder = 'Agent name';
  name.setAttribute('aria-label', 'Agent name');
  name.dataset.field = 'name';
  const strategy = document.createElement('select');
  strategy.setAttribute('aria-label', 'Decision strategy');
  strategy.dataset.field = 'strategy';
  strategies.forEach(([value, label]) => {
    const option = node('option', '', label);
    option.value = value;
    option.selected = item.strategy === value;
    strategy.append(option);
  });
  const risk = document.createElement('input');
  risk.type = 'number';
  risk.value = String(item.risk_factor);
  risk.min = '0';
  risk.max = '5';
  risk.step = '0.1';
  risk.required = true;
  risk.className = 'risk-input';
  risk.setAttribute('aria-label', 'Risk factor');
  risk.dataset.field = 'risk_factor';
  row.append(name, strategy, risk, removeButton('Remove agent'));
  $('agentsList').append(row);
}

function loadScenario(scenario) {
  $('scenarioName').value = scenario.name;
  $('scenarioDescription').value = scenario.description || '';
  $('lossThreshold').value = String(scenario.loss_threshold ?? 0);
  $('alternativesList').replaceChildren();
  $('agentsList').replaceChildren();
  scenario.alternatives.forEach(addAlternative);
  scenario.agents.forEach(addAgent);
  $('formError').hidden = true;
  $('resultBadge').textContent = latestResult ? 'PREVIOUS RUN' : 'AWAITING RUN';
  $('resultBadge').classList.remove('complete');
}

function resetExample() {
  $('iterations').value = '1000';
  $('seed').value = '42';
  loadScenario(sample);
}

function collectRows(container, kind) {
  return Array.from($(container).children).map((row, index) => {
    const values = {};
    row.querySelectorAll('[data-field]').forEach((field) => {
      values[field.dataset.field] = field.type === 'number'
        ? Number(field.value)
        : field.value.trim();
    });
    const generatedId = values.name
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 40);
    values.id = row.dataset.id || generatedId || kind + '-' + (index + 1);
    return values;
  });
}

function collectPayload() {
  const seed = Number($('seed').value);
  if (!Number.isSafeInteger(seed)) throw new Error('Seed must be a safe whole number.');
  const lossThreshold = Number($('lossThreshold').value);
  if (!Number.isFinite(lossThreshold)) throw new Error('Loss threshold must be a finite number.');
  return {
    scenario: {
      name: $('scenarioName').value.trim(),
      description: $('scenarioDescription').value.trim(),
      loss_threshold: lossThreshold,
      alternatives: collectRows('alternativesList', 'alternative'),
      agents: collectRows('agentsList', 'agent'),
    },
    iterations: Number($('iterations').value),
    seed,
  };
}

function format(value, digits) {
  return new Intl.NumberFormat(undefined, {
    minimumFractionDigits: digits === undefined ? 2 : digits,
    maximumFractionDigits: digits === undefined ? 2 : digits,
  }).format(value);
}

function renderResults(result) {
  latestResult = result;
  $('emptyState').hidden = true;
  $('resultsContent').hidden = false;
  $('resultBadge').textContent = 'RUN COMPLETE';
  $('resultBadge').classList.add('complete');
  const best = result.agents[0];
  const strategy = strategies.find((entry) => entry[0] === best.strategy);
  $('kpiTop').textContent = best.agent_name;
  $('kpiTopStrategy').textContent = strategy ? strategy[1] : best.strategy;
  $('kpiReward').textContent = format(best.average_reward);
  $('kpiCvar').textContent = format(best.expected_shortfall_05);
  $('kpiLoss').textContent = format(best.loss_probability * 100, 1) + '%';
  $('kpiRegret').textContent = format(best.average_regret);
  $('kpiOracle').textContent = format(result.average_oracle_reward);
  $('runMeta').textContent = result.iterations.toLocaleString()
    + ' ITERATIONS · SEED ' + result.seed
    + ' · LOSS THRESHOLD ' + format(result.assumptions.loss_threshold);

  const values = result.agents.map((agent) => agent.average_reward);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const spread = high - low;
  const chart = $('agentChart');
  chart.replaceChildren();
  result.agents.forEach((agent, index) => {
    const wrapper = node('div', 'agent-bar');
    const labelRow = node('div', 'bar-label-row');
    labelRow.append(
      node('span', 'bar-label', agent.agent_name),
      node('span', 'bar-value', format(agent.average_reward)),
    );
    const track = node('div', 'bar-track');
    const fill = node('div', 'bar-fill' + (index > 0 ? ' secondary' : ''));
    const percent = spread === 0
      ? 100
      : Math.round(8 + ((agent.average_reward - low) / spread) * 92);
    fill.style.width = percent + '%';
    track.append(fill);
    const mostSelected = Object.entries(agent.decisions)
      .sort((a, b) => b[1] - a[1])[0];
    const share = mostSelected ? mostSelected[1] / result.iterations * 100 : 0;
    const note = agent.strategy.replaceAll('_', ' ').toUpperCase()
      + ' · CVAR 5% ' + format(agent.expected_shortfall_05)
      + ' · LOSS ' + format(agent.loss_probability * 100, 1) + '%'
      + ' · MOST SELECTED ' + (mostSelected ? mostSelected[0] : '—')
      + ' (' + format(share, 1) + '%)';
    wrapper.append(labelRow, track, node('div', 'bar-foot', note));
    chart.append(wrapper);
  });

  const rows = $('resultRows');
  rows.replaceChildren();
  result.agents.forEach((agent) => {
    const row = document.createElement('tr');
    const sortino = agent.sortino_ratio === null ? 'N/A' : format(agent.sortino_ratio, 2);
    const cells = [
      agent.agent_name,
      format(agent.average_reward),
      format(agent.median_reward),
      format(agent.expected_shortfall_05),
      format(agent.loss_probability * 100, 1) + '%',
      format(agent.downside_deviation),
      sortino,
      format(agent.average_regret),
    ];
    cells.forEach((value) => row.append(node('td', '', value)));
    rows.append(row);
  });

  const runnerUp = result.agents[1];
  $('insightText').textContent = runnerUp
    ? best.agent_name + ' leads by ' + format(best.average_reward - runnerUp.average_reward)
      + ' mean reward units over ' + runnerUp.agent_name
      + '. Its 5% expected shortfall is ' + format(best.expected_shortfall_05)
      + ' and estimated loss probability is ' + format(best.loss_probability * 100, 1)
      + '%. Compare tail outcomes and confidence intervals before treating the ranking as meaningful.'
    : best.agent_name + ' is the only configured policy. Add more agents to compare approaches.';
  $('completedAt').textContent = 'COMPLETED ' + new Date().toLocaleTimeString();
}

async function runSimulation(event) {
  event.preventDefault();
  $('formError').hidden = true;
  if (!$('scenarioForm').reportValidity()) return;
  let payload;
  try {
    payload = collectPayload();
  } catch (error) {
    showError(error.message);
    return;
  }
  const button = $('runButton');
  button.disabled = true;
  button.querySelector('.button-label').textContent = 'Simulating…';
  $('resultBadge').textContent = 'ENGINE RUNNING';
  try {
    const response = await fetch('/api/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Simulation failed (' + response.status + ').');
    renderResults(data.result);
  } catch (error) {
    $('resultBadge').textContent = 'RUN FAILED';
    showError(error.message || 'Unable to reach the local simulation engine.');
  } finally {
    button.disabled = false;
    button.querySelector('.button-label').textContent = 'Run simulation';
  }
}

function downloadJson(filename, value) {
  const blob = new Blob([JSON.stringify(value, null, 2) + '\n'], {
    type: 'application/json',
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

function downloadResults() {
  if (!latestResult) return;
  downloadJson('universe-results-' + latestResult.seed + '.json', latestResult);
}

function downloadScenario() {
  $('formError').hidden = true;
  try {
    const scenario = collectPayload().scenario;
    downloadJson(
      scenario.name.toLowerCase().replace(/[^a-z0-9]+/g, '-') + '.scenario.json',
      scenario,
    );
  } catch (error) {
    showError(error.message);
  }
}

async function importScenario(event) {
  const file = event.target.files && event.target.files[0];
  event.target.value = '';
  if (!file) return;
  $('formError').hidden = true;
  if (file.size > MAX_SCENARIO_BYTES) {
    showError('Scenario file exceeds the 1 MiB import limit.');
    return;
  }
  try {
    const parsed = JSON.parse(await file.text());
    const response = await fetch('/api/validate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario: parsed }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Scenario validation failed.');
    loadScenario(data.scenario);
  } catch (error) {
    showError(error.message || 'Unable to import this scenario file.');
  }
}

$('scenarioForm').addEventListener('submit', runSimulation);
$('addAlternative').addEventListener('click', () => addAlternative({
  name: '', expected_value: 0, volatility: 0, distribution: 'normal',
}));
$('addAgent').addEventListener('click', () => addAgent({
  name: '', strategy: 'expected_value', risk_factor: 1,
}));
$('resetButton').addEventListener('click', resetExample);
$('downloadButton').addEventListener('click', downloadResults);
$('importScenarioButton').addEventListener('click', () => $('importScenarioFile').click());
$('exportScenarioButton').addEventListener('click', downloadScenario);
$('importScenarioFile').addEventListener('change', importScenario);
resetExample();
