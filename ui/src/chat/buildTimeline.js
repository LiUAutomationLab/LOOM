// What a working agent did, in order, for the live build card (BuildTimeline.jsx): its thinking, its words, and each tool call with the
// change it made. Kept apart from the component so it is tested alone.
import { foldActivity } from '../agentic/activityFold.js';

const TARGETS = ['name', 'module', 'parameter', 'input', 'class', 'query', 'problem', 'title', 'url', 'direction', 'view'];
const plain = name => String(name || '').replace(/\./g, '_');

/** What a call was about, in a few characters: the module, class or words it named. */
export function targetOf(args = {}) {
  const key = TARGETS.find(name => args[name] && typeof args[name] === 'string');
  const text = key ? String(args[key]) : '';
  return text.length > 46 ? `${text.slice(0, 45)}…` : text;
}

/** [{kind: 'thinking' | 'note' | 'tool', ...}]. A call that changed the model carries the change in words (`did`, the live step's label); reads
 *  and looks of the same sort after each other are one row that names each target. `said`: the final answer, shown under the card already. */
export function timelineOf(events, steps = [], said = '') {
  const rows = [], left = [...steps], same = text => String(text || '').replace(/\s+/g, ' ').trim();
  for (const item of foldActivity(events)) {
    if (item.kind !== 'tool') { if (item.text && !(said && same(item.text) === same(said))) rows.push(item); continue; }
    if (item.look === 'plan' && item.state !== 'failed') continue;   // the card shows the to-do list itself
    const row = { ...item, target: targetOf(item.args), count: 1 };
    if (item.state === 'ok') {
      const at = left.findIndex(step => plain(step.tool) === plain(item.tool));
      if (at >= 0) row.did = left.splice(at, 1)[0].label;
    }
    const last = rows[rows.length - 1];
    if (last?.kind === 'tool' && ['read', 'look'].includes(row.look) && last.label === row.label && last.state === 'ok' && row.state === 'ok' && !row.did) {
      last.count += 1;
      if (row.target && !last.target.split(', ').includes(row.target)) last.target = [last.target, row.target].filter(Boolean).join(', ');
    } else rows.push(row);
  }
  return rows;
}

/** What it is doing now: {text, look}. A running call says which; between calls it thinks or writes. */
export function nowOf(rows, message = '') {
  const last = rows[rows.length - 1];
  if (last?.kind === 'tool' && last.state === 'running') return { text: [last.label, last.target].filter(Boolean).join(': '), look: last.look };
  return { text: (message || 'Starting').replace(/[.…]*$/, ''), look: 'think' };
}
