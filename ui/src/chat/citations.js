// Citations in an answer: [n] points at the n-th tool result of the turn (the server numbers them as the model reads them,
// chat/cite.py), and a module or parameter name in backticks points at its line in the open file.

const FENCE = /^\s*```/;
const CITE = /(^|[^\w`])\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\](?!\()/g;

/** The source numbers an answer cites, in the order first cited (code blocks skipped). */
export function citedNumbers(reply) {
  const seen = [];
  let fenced = false;
  for (const line of String(reply || '').split('\n')) {
    if (FENCE.test(line)) { fenced = !fenced; continue; }
    if (fenced) continue;
    for (const match of line.matchAll(CITE)) match[2].split(',').map(Number).forEach(n => { if (!seen.includes(n)) seen.push(n); });
  }
  return seen;
}

const SKILL_NAMES = { inspect_model: 'Read the model', evaluate_model: 'Measured the model', measure: 'Measured the model', find_producers: 'Found methods that make it', match_group: 'Matched similar groups',
  plan_construction: 'Planned the construction', propose_edit: 'Proposed change', plan_part: 'Plan of the part', understand_request: 'Read the request' };

/** The turn's sources: one per tool result, numbered from 1 as the model saw them; `cited` says whether the answer points at it. */
export function sourcesOf(turn) {
  const cited = citedNumbers(turn?.reply);
  return (turn?.observations || []).map((item, i) => ({
    n: i + 1, skill: item.skill, label: item.label || SKILL_NAMES[item.skill] || String(item.skill || '').replace(/_/g, ' '),
    failed: Boolean(item.result?.error), cited: cited.includes(i + 1), order: cited.indexOf(i + 1), observation: item,
  }));
}

/** Names declared in an MT file -> { kind: 'module' | 'parameter', from } (the offset of the declaration), for links in answers. */
export function sourceNames(source) {
  const names = new Map();
  const text = String(source || '');
  for (const match of text.matchAll(/^[ \t]*module\s+[\w.<>, ]+?\s+(\w+)\s*;/gm)) if (!names.has(match[1])) names.set(match[1], { kind: 'module', from: match.index });
  for (const match of text.matchAll(/^[ \t]*parameter\s+[\w.<>]+\s+(\w+)/gm)) if (!names.has(match[1])) names.set(match[1], { kind: 'parameter', from: match.index });
  return names;
}

/** A short, readable list of what a tool result holds: its plain values first, then how many items each list has. */
export function resultSummary(result, limit = 8) {
  if (!result || typeof result !== 'object') return [];
  if (result.error) return [['Failed', String(result.error)]];
  const rows = [];
  for (const [key, value] of Object.entries(result)) {
    if (rows.length >= limit) break;
    const name = key.replace(/_/g, ' ');
    if (value === null || value === undefined || value === '') continue;
    if (['string', 'number', 'boolean'].includes(typeof value)) rows.push([name, typeof value === 'number' ? String(Number(value.toPrecision(4))) : String(value).slice(0, 160)]);
    else if (Array.isArray(value)) { if (value.length && value.every(item => ['string', 'number'].includes(typeof item)) && value.length <= 4) rows.push([name, value.join(' × ')]); else rows.push([name, `${value.length} item${value.length === 1 ? '' : 's'}`]); }
  }
  return rows;
}
