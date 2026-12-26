// What the list and the tree of runs on Proposals share: the words for a run's state, and one filter for both. Plain functions, so they are tested without a browser.
export const RUN_STATUS = { queued: 'Waiting', running: 'Working', checking: 'Checking', waiting: 'Waiting for you', planned: 'Plan ready', proposed: 'Ready to review', merged: 'Applied', rejected: 'Rejected', failed: 'Not proposed', cancelled: 'Cancelled', answered: 'Answered' };
export const OUTCOME = { working: 'Working', waiting: 'Waiting for you', planned: 'Plan ready', proposed: 'Ready to review', merged: 'Applied', rejected: 'Rejected', failed: 'Not proposed', cancelled: 'Cancelled', answered: 'Answered' };
export const LIVE = new Set(['queued', 'running', 'checking']);

// Every run of a mission's tree, flattened.
export const walk = node => [node, ...node.children.flatMap(walk)];
export const missionRuns = missions => (missions || []).flatMap(mission => mission.tree.flatMap(walk).map(node => ({ ...node, mission: mission.id })));

const says = (row, text) => !text || `${row.task} ${row.source_path || ''} ${row.model || (row.models || []).join(' ')} ${row.agent || ''}`.toLowerCase().includes(text.trim().toLowerCase());
const stateOf = status => LIVE.has(status) ? 'working' : status;
// A run of the list, and a mission of the tree: a mission is kept when any of its runs is in the state asked for, so nothing the list shows is missing from the tree.
// model and when (PG-023): one model, or runs of today / the last 7 or 30 days (`now` for tests)
const DAYS = { today: 0, week: 7, month: 30 };
export const inWhen = (created, when, now = Date.now()) => {
  if (!when || !(when in DAYS)) return true;
  const at = Date.parse(created || ''); if (Number.isNaN(at)) return false;
  if (when === 'today') return new Date(at).toDateString() === new Date(now).toDateString();
  return now - at <= DAYS[when] * 86400000;
};
export const runMatches = (row, { state = '', text = '', model = '', when = '' }) => (!state || stateOf(row.status) === state) && says(row, text)
  && (!model || row.model === model) && inWhen(row.created, when);
export const missionMatches = (mission, { state = '', text = '' }) => (!state || mission.outcome === state || mission.tree.flatMap(walk).some(node => node.kind !== 'helper' && stateOf(node.status) === state)) && says(mission, text);

// The run shown when the page opens with none chosen: the newest that waits for a decision, else the newest.
export const firstRun = runs => (runs.find(row => ['proposed', 'planned', 'waiting'].includes(row.status) && !row.undone) || runs[0])?.id || '';

// Per model, over every agent and Chat run of the project: how often it reached a proposal and what a person did with it (audit AW-034).
export function modelRollup(missions) {
  const rows = {};
  for (const node of missionRuns(missions)) {
    if (!node.model || node.kind === 'helper') continue;
    const row = rows[node.model] ||= { model: node.model, runs: 0, proposed: 0, merged: 0, rejected: 0, failed: 0, seconds: 0 };
    row.runs += 1;
    if (['proposed', 'merged', 'rejected'].includes(node.status)) row.proposed += 1;
    if (node.status === 'merged') row.merged += 1;
    if (node.status === 'rejected') row.rejected += 1;
    if (node.status === 'failed' || node.status === 'cancelled') row.failed += 1;
    row.seconds += node.usage?.seconds || 0;
  }
  return Object.values(rows).sort((a, b) => b.runs - a.runs || a.model.localeCompare(b.model));
}

// What is set under Options on the ask form, said beside the word so nothing set there is forgotten.
export const optionsSet = ({ steps, minutes, variants, planFirst, safe, escalate, showThinking }) => [Number(steps) > 0 && `${steps} edit steps`, Number(minutes) > 0 && `${minutes} min`,
  planFirst ? 'plan first' : Number(variants) > 1 && `${variants} variants`, safe && 'safe moves only', !escalate && 'no hand-over', showThinking && 'shows thinking'].filter(Boolean).join(', ');
