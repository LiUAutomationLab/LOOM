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

/** The agent's to-do list in one line, {at, all, text}: "To-do 2 of 5: fillet the edges". text is the item it works on, else the next one;
 *  '' once all are done. */
export function planLine(todos = []) {
  const kept = todos.filter(item => item.status !== 'dropped'), done = kept.filter(item => item.status === 'done').length;
  const now = kept.find(item => item.status === 'in_progress') || kept.find(item => item.status !== 'done');
  return { at: Math.min(done + (now ? 1 : 0), kept.length), all: kept.length, text: now ? String(now.text || '') : '' };
}

/** The Latest view: the newest finished rows and how many came before them. A call that runs is left to the status line under the list, which names it. */
export function latestOf(rows, most = 3) {
  const past = rows.filter(row => !(row.kind === 'tool' && row.state === 'running')), shown = past.slice(-most);
  return { shown, earlier: past.length - shown.length };
}
const VIEW = 'mt-chat.build-view';
/** 'all' or 'latest': what the build card shows while an agent works, kept from one build to the next. */
export function buildView(store = globalThis.localStorage) { try { return store.getItem(VIEW) === 'latest' ? 'latest' : 'all'; } catch { return 'all'; } }
export function keepBuildView(view, store = globalThis.localStorage) { try { store.setItem(VIEW, view); } catch { /* private mode: it holds for this build */ } }

/** The events of the agent that leads, and of each agent that draws one part beside it (harness/product_team.py): {own, beside: Map(part -> events)}. A call's
 *  end carries no name of its own, so it goes with its start. */
export function byAgent(events) {
  const own = [], beside = new Map(), whose = new Map();
  for (const event of events || []) {
    const part = event.by || whose.get(event.i);
    if (!part) { own.push(event); continue; }
    whose.set(event.i, part);
    if (!beside.has(part)) beside.set(part, []);
    beside.get(part).push(event);
  }
  return { own, beside };
}


/** Whether a list of steps goes on following its newest row: yes while it glides down to it, no once the person scrolls up. */
export const staysAtEnd = ({ top, height, view }, topBefore, following) => height - top - view < 30 || (following && top >= topBefore - 1);

/** Minutes since a model was last heard, or 0 while that is nothing to mention: a call that runs, a question that waits, under two minutes. */
export const quietMinutes = ({ last, now, running = false, asking = false }) => { const minutes = Math.floor((now - last) / 60000); return running || asking || minutes < 2 ? 0 : minutes; };

/** What it is doing now: {text, look}. A running call says which; between calls it thinks or writes. */
export function nowOf(rows, message = '') {
  const last = rows[rows.length - 1];
  if (last?.kind === 'tool' && last.state === 'running') return { text: [last.label, last.target].filter(Boolean).join(': '), look: last.look };
  return { text: (message || 'Starting').replace(/[.…]*$/, ''), look: 'think' };
}

