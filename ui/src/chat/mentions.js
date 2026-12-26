// @ mentions in the Chat box: typing @ offers the project's models, the open model's modules and parameters, and the faces, edges and
// corners pointed at in 3D; choosing one puts "@label " in the box. On send, every @label that names one of them goes with the message as
// { kind, id, label } (a pick also carries its description), and the Studio adds a line per mention to the model's context
// (mtstudio/studio/chat/mentions.py). An @word that names nothing stays plain text. Pure, so it is tested without a browser
// (ui/test-chat-mentions.mjs).
import { parameterRows } from './slashCommands.js';

const TOKEN = /(^|[\s(])@([A-Za-z_][\w.-]*)/g;
export const MENTION_KINDS = ['model', 'module', 'parameter', 'face', 'edge', 'corner', 'document', 'requirement', 'run', 'class'];

// What can be mentioned, in menu order: parameters, modules, picks, then the other models of the project. Each row is
// { kind, id, label, detail }; labels are unique (a clash gets the kind after it: "Block.model").
// more (CH-024): { requirements: [{id, title}], runs: [{id, task, status}], classes: [{name, detail}] } from the Studio
export function mentionRows({ source = '', models = [], picks = [], sourcePath = '', more = {} } = {}) {
  const rows = [], taken = new Set();
  const add = row => {
    let label = row.label;
    if (taken.has(label.toLowerCase())) label = `${label}.${row.kind}`;
    if (taken.has(label.toLowerCase())) return;
    taken.add(label.toLowerCase()); rows.push({ ...row, label });
  };
  for (const row of parameterRows(source)) add({ kind: 'parameter', id: row.name, label: row.name, detail: row.detail ? `parameter, ${row.detail}` : 'parameter' });
  for (const match of String(source || '').matchAll(/^[ \t]*module\s+([\w.<>, ]+?)\s+(\w+)\s*[;{]/gm))
    add({ kind: 'module', id: match[2], label: match[2], detail: `module ${match[1].split('.').pop()}` });
  const seen = new Set();
  for (const pick of picks) {
    if (!pick || !['face', 'edge', 'corner'].includes(pick.kind)) continue;
    const id = pick.selector || `${pick.owner || 'part'}@${(pick.point_mm || []).join(',')}`;
    if (seen.has(id)) continue;
    seen.add(id);
    const words = (pick.words || []).join(', ');
    add({ kind: pick.kind, id, label: `${pick.owner || 'picked'}.${pick.kind}${seen.size > 1 ? seen.size : ''}`,
      detail: `${pick.kind} pointed at in 3D${words ? `: ${words}` : ''}`,
      description: [pick.selector, pick.meaning, pick.point_mm?.length ? `at ${pick.point_mm.join(', ')} mm` : ''].filter(Boolean).join('; ') });
  }
  for (const model of models) {
    const path = typeof model === 'string' ? model : model?.id;
    if (!path || path === sourcePath) continue;
    const kind = model?.kind === 'document' ? 'document' : 'model';
    add({ kind, id: path, label: path.split('/').pop().replace(/\.mt$/, ''), detail: `${kind} ${path.split('/').slice(2).join('/') || path}` });
  }
  for (const row of more.requirements || []) if (row?.id) add({ kind: 'requirement', id: row.id, label: row.id, detail: `requirement${row.title ? `, ${row.title}` : ''}` });
  for (const row of more.runs || []) if (row?.id) add({ kind: 'run', id: row.id, label: `run-${String(row.id).replace(/[^\w.-]/g, '').slice(-12).replace(/^[.-]+/, '')}`, detail: `run, ${row.status || ''}: ${row.task || ''}`.slice(0, 120) });
  for (const row of more.classes || []) if (row?.name && /^[A-Za-z_][\w.-]*$/.test(row.name)) add({ kind: 'class', id: row.name, label: row.name, detail: `class${row.detail ? `, ${row.detail}` : ''}`.slice(0, 120) });
  return rows;
}

// The @ being typed at the caret: { start, query } (start is the index of "@"), or null when the caret is not in an @word.
export function mentionAt(text, caret = String(text || '').length) {
  const before = String(text || '').slice(0, caret);
  const found = /(^|[\s(])@([\w.-]*)$/.exec(before);
  return found ? { start: before.length - found[2].length - 1, query: found[2] } : null;
}

// The rows that match a query, the ones that start with it first, then the ones that hold it (in the detail from two letters), at most `limit`.
export function filterMentions(rows, query = '', limit = 8) {
  const q = String(query || '').toLowerCase();
  const starts = rows.filter(row => row.label.toLowerCase().startsWith(q));
  const inside = q ? rows.filter(row => !row.label.toLowerCase().startsWith(q) && (row.label.toLowerCase().includes(q) || (q.length > 1 && String(row.detail || '').toLowerCase().includes(q)))) : [];
  return [...starts, ...inside].slice(0, limit);
}

// What the @ menu shows for the box: null, or { start, query, items }.
export function mentionMenu(text, caret, rows) {
  const at = mentionAt(text, caret);
  if (!at) return null;
  return { ...at, items: filterMentions(rows, at.query) };
}

// The box after choosing a row: the @word at the caret becomes "@label " -> { text, caret }.
export function insertMention(text, caret, row) {
  const value = String(text || ''), at = mentionAt(value, caret);
  if (!at || !row) return { text: value, caret };
  const head = `${value.slice(0, at.start)}@${row.label} `;
  const tail = value.slice(caret).replace(/^[\w.-]*\s?/, '');
  return { text: head + tail, caret: head.length };
}

// The mentions a message carries: each @label in it that names a row, once, in the order written: [{ kind, id, label, detail? }].
export function mentionsIn(text, rows) {
  const byLabel = new Map(rows.map(row => [row.label.toLowerCase(), row]));
  const out = [], have = new Set();
  for (const match of String(text || '').matchAll(TOKEN)) {
    let word = match[2], row = byLabel.get(word.toLowerCase());
    while (!row && /[.-]$/.test(word)) { word = word.slice(0, -1); row = byLabel.get(word.toLowerCase()); }   // "@width." at a sentence end
    if (!row || have.has(row.label)) continue;
    have.add(row.label);
    out.push({ kind: row.kind, id: row.id, label: row.label, ...(row.description ? { detail: row.description.slice(0, 400) } : {}) });
  }
  return out.slice(0, 12);
}

// A key in the box while the @ menu is open: what to do, so the panel only applies it.
//   { move: +1 | -1 } | { choose: index } | { hide: true } | null (the key is not the menu's)
export function mentionKey(key, menu, index = 0, { shift = false } = {}) {
  if (!menu || !menu.items.length) return key === 'Escape' && menu ? { hide: true } : null;
  if (key === 'ArrowDown') return { move: 1 };
  if (key === 'ArrowUp') return { move: -1 };
  if ((key === 'Enter' && !shift) || key === 'Tab') return { choose: Math.min(index, menu.items.length - 1) };
  if (key === 'Escape') return { hide: true };
  return null;
}
