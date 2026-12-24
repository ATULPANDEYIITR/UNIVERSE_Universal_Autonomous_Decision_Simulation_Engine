'use strict';

const $ = (id) => document.getElementById(id);
const strategies = [
  ['expected_value', 'Expected value'],
  ['risk_averse', 'Risk averse'],
  ['risk_seeking', 'Risk seeking'],
  ['lower_confidence', 'Downside aware'],
  ['random', 'Random baseline'],
];
const sample = {
  name: 'Strategic Portfolio Allocation',
  description: 'Compare decision policies across uncertain alternatives.',
  alternatives: [
    { id: 'stability', name: 'Capital preservation', expected_value: 5.2, volatility: 1.1 },
    { id: 'balanced', name: 'Balanced growth', expected_value: 8.4, volatility: 3 },
    { id: 'growth', name: 'High-growth strategy', expected_value: 11.2, volatility: 6.8 },
    { id: 'innovation', name: 'Frontier opportunity', expected_value: 12.1, volatility: 10.5 },
  ],
  agents: [
    { id: 'expected', name: 'Expected-value analyst', strategy: 'expected_value', risk_factor: 1 },
    { id: 'cautious', name: 'Risk-controlled planner', strategy: 'risk_averse', risk_factor: 1 },
    { id: 'opportunity', name: 'Opportunity seeker', strategy: 'risk_seeking', risk_factor: 0.55 },
    { id: 'robust', name: 'Downside-aware planner', strategy: 'lower_confidence', risk_factor: 1 },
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
  if ($('alternativesList').children.length >= 20) return showError('A scenario can contain at most 20 alternatives.');
  const row = node('div', 'editable-row');
  const name = inputField('Alternative name', item.name, 'text', { maxlength: 80, required: true, placeholder: 'Alternative name' });
  name.input.dataset.field = 'name';
  const expected = inputField('Expected value', item.expected_value, 'number', { step: 'any', min: -1000000, max: 1000000, required: true });
  expected.input.dataset.field = 'expected_value';
  const volatility = inputField('Volatility', item.volatility, 'number', { step: 'any', min: 0, max: 1000000, required: true });
  volatility.input.dataset.field = 'volatility';
  row.append(name.wrapper, expected.wrapper, volatility.wrapper, removeButton('Remove alternative'));
  $('alternativesList').append(row);
}

function addAgent(item) {
  if ($('agentsList').children.length >= 25) return showError('A scenario can contain at most 25 agents.');
  const row = node('div', 'agent-row');
  const name = document.createElement('input');
  name.type = 'text'; name.value = item.name; name.maxLength = 80; name.required = true;
  name.placeholder = 'Agent name'; name.setAttribute('aria-label', 'Agent name'); name.dataset.field = 'name';
  const strategy = document.createElement('select');
  strategy.setAttribute('aria-label', 'Decision strategy'); strategy.dataset.field = 'strategy';
  strategies.forEach(([value, label]) => {
    const option = node('option', '', label);
    option.value = value; option.selected = item.strategy === value; strategy.append(option);
  });
  const risk = document.createElement('input');
  risk.type = 'number'; risk.value = String(item.risk_factor); risk.min = '0'; risk.max = '5'; risk.step = '0.1';
  risk.required = true; risk.className = 'risk-input'; risk.setAttribute('aria-label', 'Risk factor'); risk.dataset.field = 'risk_factor';
  row.append(name, strategy, risk, removeButton('Remove agent'));
  $('agentsList').append(row);
}

function resetExample() {
  $('scenarioName').value = sample.name;
  $('scenarioDescription').value = sample.description;
  $('iterations').value = '1000';
  $('seed').value = '42';
  $('alternativesList').replaceChildren();
  $('agentsList').replaceChildren();
  sample.alternatives.forEach(addAlternative);
  sample.agents.forEach(addAgent);
  $('formError').hidden = true;
  $('resultBadge').textContent = latestResult ? 'PREVIOUS RUN' : 'AWAITING RUN';
}

function collectRows(container, kind) {
  return Array.from($(container).children).map((row, index) => {
    const values = {};
    row.querySelectorAll('[data-field]').forEach((field) => {
      values[field.dataset.field] = field.type === 'number' ? Number(field.value) : field.value.trim();
    });
    const id = values.name.toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-|-$/g, '').slice(0, 40);
    values.id = id || kind + '-' + (index + 1);
    return values;
  });
}

function collectPayload() {
  const seed = Number($('seed').value);
  if (!Number.isSafeInteger(seed)) throw new Error('Seed must be a safe whole number.');
  return {
    scenario: {
      name: $('scenarioName').value.trim(),
      description: $('scenarioDescription').value.trim(),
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
  $('kpiTop').textContent = best.agent_name;
  $('kpiTopStrategy').textContent = strategies.find((entry) => entry[0] === best.strategy)[1];
  $('kpiReward').textContent = format(best.average_reward);
  $('kpiRegret').textContent = format(best.average_regret);
  $('kpiOracle').textContent = format(result.average_oracle_reward);
  $('runMeta').textContent = result.iterations.toLocaleString() + ' ITERATIONS · SEED ' + result.seed;
  const values = result.agents.map((agent) => agent.average_reward);
  const low = Math.min(...values), high = Math.max(...values), spread = high - low;
  const chart = $('agentChart'); chart.replaceChildren();
  result.agents.forEach((agent, index) => {
    const wrapper = node('div', 'agent-bar');
    const labelRow = node('div', 'bar-label-row');
    labelRow.append(node('span', 'bar-label', agent.agent_name), node('span', 'bar-value', format(agent.average_reward)));
    const track = node('div', 'bar-track');
    const fill = node('div', 'bar-fill' + (index > 0 ? ' secondary' : ''));
    const percent = spread === 0 ? 100 : Math.round(8 + ((agent.average_reward - low) / spread) * 92);
    fill.style.width = percent + '%';
    track.append(fill);
    const mostSelected = Object.entries(agent.decisions).sort((a, b) => b[1] - a[1])[0];
    const share = mostSelected ? mostSelected[1] / result.iterations * 100 : 0;
    const note = agent.strategy.replaceAll('_', ' ').toUpperCase() + ' · ' + format(agent.optimal_decision_rate * 100, 1) + '% OPTIMAL · MOST SELECTED ' + (mostSelected ? mostSelected[0] : '—') + ' (' + format(share, 1) + '%)';
    wrapper.append(labelRow, track, node('div', 'bar-foot', note));
    chart.append(wrapper);
  });
  const rows = $('resultRows'); rows.replaceChildren();
  result.agents.forEach((agent) => {
    const row = document.createElement('tr');
    const cells = [agent.agent_name, format(agent.average_reward), format(agent.reward_std_dev), format(agent.average_regret), format(agent.optimal_decision_rate * 100, 1) + '%', format(agent.confidence_interval_95[0]) + ' to ' + format(agent.confidence_interval_95[1])];
    cells.forEach((value) => row.append(node('td', '', value)));
    rows.append(row);
  });
  const runnerUp = result.agents[1];
  $('insightText').textContent = runnerUp
    ? best.agent_name + ' leads this run by ' + format(best.average_reward - runnerUp.average_reward) + ' reward units over ' + runnerUp.agent_name + '. Compare regret and confidence intervals before treating the ranking as meaningful.'
    : best.agent_name + ' is the only configured policy. Add more agents to compare approaches.';
  $('completedAt').textContent = 'COMPLETED ' + new Date().toLocaleTimeString();
}

async function runSimulation(event) {
  event.preventDefault();
  $('formError').hidden = true;
  if (!$('scenarioForm').reportValidity()) return;
  let payload;
  try { payload = collectPayload(); } catch (error) { showError(error.message); return; }
  const button = $('runButton');
  button.disabled = true;
  button.querySelector('.button-label').textContent = 'Simulating…';
  $('resultBadge').textContent = 'ENGINE RUNNING';
  try {
    const response = await fetch('/api/simulate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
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

function downloadResults() {
  if (!latestResult) return;
  const blob = new Blob([JSON.stringify(latestResult, null, 2) + '\n'], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = 'universe-results-' + latestResult.seed + '.json';
  document.body.append(anchor); anchor.click(); anchor.remove();
  URL.revokeObjectURL(url);
}

$('scenarioForm').addEventListener('submit', runSimulation);
$('addAlternative').addEventListener('click', () => addAlternative({ name: '', expected_value: 0, volatility: 0 }));
$('addAgent').addEventListener('click', () => addAgent({ name: '', strategy: 'expected_value', risk_factor: 1 }));
$('resetButton').addEventListener('click', resetExample);
$('downloadButton').addEventListener('click', downloadResults);
resetExample();
