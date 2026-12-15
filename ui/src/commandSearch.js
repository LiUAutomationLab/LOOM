// Ranking for the command palette: every query word must appear (case-insensitive); word-start
// matches in the label rank higher. Pure, so the palette behaves the same in tests and in the app.
const words = text => String(text || '').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);

export function scoreCommand(query, command) {
  const wanted = words(query);
  if (!wanted.length) return 1;
  const label = String(command.label || '').toLowerCase();
  const haystack = `${label} ${String(command.keywords || '').toLowerCase()} ${String(command.group || '').toLowerCase()} ${String(command.id || '').toLowerCase()}`;
  const labelWords = words(label);
  let score = 0;
  for (const word of wanted) {
    const at = haystack.indexOf(word);
    if (at < 0) return 0;
    score += labelWords.some(w => w.startsWith(word)) ? 10 : 3;
    if (labelWords.includes(word)) score += 4;   // the whole word: "table" finds Open Table before Open TableTop
    score += Math.max(0, 5 - at / 10);
  }
  // closing the model is the first answer only to someone who asks for it: typing the model's own name and Enter must not close it
  if (command.id === 'tab-close' && !wanted.some(word => word === 'tab' || (word.length > 1 && 'close'.startsWith(word)))) return 0.1;
  return score;
}

// `recents` (ids, newest first) lift what was used lately: a little among the matches of a query, and to the top of an empty one.
export function filterCommands(commands, query, limit = 50, recents = []) {
  const boost = command => { const at = recents.indexOf(command.id); return at < 0 ? 0 : 6 - at * 0.5; };
  if (!words(query).length && recents.length) {
    const byId = new Map(commands.map(command => [command.id, command]));
    const lately = recents.map(id => byId.get(id)).filter(Boolean).map(command => ({ ...command, recent: true }));
    return [...lately, ...commands.filter(command => !recents.includes(command.id))].slice(0, limit);
  }
  return commands.map((command, order) => ({ command, order, score: scoreCommand(query, command) + (scoreCommand(query, command) > 0 ? boost(command) : 0) }))
    .filter(row => row.score > 0)
    .sort((a, b) => b.score - a.score || a.order - b.order)
    .slice(0, limit).map(row => row.command);
}

// One "Open <name>" per model, so the palette finds a part by name.
export function libraryCommands(paths, open) {
  return paths.map(path => {
    const parts = path.split('/'), name = parts.at(-1).replace(/\.mt$/, '');
    return { id: `open:${path}`, label: `Open ${name}`, group: parts.slice(0, -1).join(' / '), keywords: path, run: () => open(path) };
  });
}

// The id shown beside a command, so it can be found again and typed with JSON values. Model shortcuts and the raw-command row have none worth showing.
export const visibleId = command => (!command.id || command.id === 'raw' || command.id.startsWith('open:') ? '' : command.id);
export const PALETTE_TIP = 'Tip: type a command id and JSON values to run it on the open model, for example module.suppress {"name": "tray", "bypass": true}.';

// "Did you mean": when nothing matches, the commands whose words are one or two typos away from every word typed (a slip like "filet" or "extrde").
function distance(a, b) {
  const row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    let previous = row[0]; row[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const kept = row[j];
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, previous + (a[i - 1] === b[j - 1] ? 0 : 1));
      previous = kept;
    }
  }
  return row[b.length];
}
export function suggestCommands(commands, query, limit = 5) {
  const wanted = words(query).filter(word => word.length >= 3);
  if (!wanted.length) return [];
  const rows = [];
  commands.forEach((command, order) => {
    const have = words(`${command.label} ${command.keywords || ''} ${command.id || ''}`);
    let total = 0;
    for (const word of wanted) {
      const slack = word.length >= 7 ? 2 : 1;
      const best = Math.min(...have.map(other => (other.startsWith(word) ? 0 : distance(word, other.slice(0, Math.max(word.length, 3)))) ), 99);
      const whole = Math.min(...have.map(other => distance(word, other)), 99);
      const fit = Math.min(best, whole);
      if (fit > slack) return;
      total += fit;
    }
    rows.push({ command, order, total });
  });
  return rows.sort((a, b) => a.total - b.total || a.order - b.order).slice(0, limit).map(row => row.command);
}

// The last commands run, newest first, kept in the browser (`storage` is localStorage; a missing or full one just means nothing is remembered).
const RECENT_KEY = 'mt-palette-recent', RECENT_MAX = 8;
export function readRecents(storage) {
  try { const list = JSON.parse(storage?.getItem(RECENT_KEY) ?? '[]'); return Array.isArray(list) ? list.filter(id => typeof id === 'string').slice(0, RECENT_MAX) : []; } catch { return []; }
}
export function rememberRecent(storage, id) {
  if (!id || id === 'raw') return readRecents(storage);
  const next = [id, ...readRecents(storage).filter(other => other !== id)].slice(0, RECENT_MAX);
  try { storage?.setItem(RECENT_KEY, JSON.stringify(next)); } catch { /* not remembered */ }
  return next;
}

// The label cut into pieces, the ones the query matched marked: [{ text, hit }]. Every word of the query is looked for, anywhere, without regard to case; overlapping
// and touching matches are one piece. An empty query gives the label whole.
export function highlightPieces(label, query) {
  const text = String(label ?? ''), words = String(query ?? '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length || !text) return [{ text, hit: false }];
  const lower = text.toLowerCase(), spans = [];
  for (const word of words) for (let at = lower.indexOf(word); at >= 0; at = lower.indexOf(word, at + word.length)) spans.push([at, at + word.length]);
  spans.sort((a, b) => a[0] - b[0]);
  const merged = [];
  for (const [start, end] of spans) { const last = merged[merged.length - 1]; if (last && start <= last[1]) last[1] = Math.max(last[1], end); else merged.push([start, end]); }
  const pieces = []; let from = 0;
  for (const [start, end] of merged) { if (start > from) pieces.push({ text: text.slice(from, start), hit: false }); pieces.push({ text: text.slice(start, end), hit: true }); from = end; }
  if (from < text.length) pieces.push({ text: text.slice(from), hit: false });
  return pieces;
}

// The commands as the list shows them when nothing is typed: the recent ones first, then each group in the order the commands came, under its name. Returns rows
// [{ head: 'View' } | { command }] and the commands in the order the keyboard walks them.
export function sectionRows(commands) {
  const rows = [], order = [], recent = commands.filter(command => command.recent);
  if (recent.length) { rows.push({ head: 'Recent' }); for (const command of recent) { rows.push({ command }); order.push(command); } }
  const groups = new Map();
  for (const command of commands) { if (command.recent) continue; const key = command.group || 'Other'; if (!groups.has(key)) groups.set(key, []); groups.get(key).push(command); }
  for (const [name, list] of groups) { rows.push({ head: name }); for (const command of list) { rows.push({ command }); order.push(command); } }
  return { rows, order };
}


// Insert commands that share the first word of their label (Mirror, Mirror feature, Mirror features) get the kind of each as a second line (`detail`), so the list
// says which is which. `cls` is a command's class and `kindByClass` maps classes to kinds (commandMap.js kindsByClass); a command with no sibling stays as it is.
const labelRoot = label => String(label || '').replace(/^Insert\s+/i, '').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean)[0] || '';
export function addKindNotes(commands, kindByClass) {
  const count = new Map();
  for (const command of commands) if (command.cls) count.set(labelRoot(command.label), (count.get(labelRoot(command.label)) || 0) + 1);
  return commands.map(command => { const kind = command.cls && kindByClass.get(command.cls); return kind && count.get(labelRoot(command.label)) > 1 ? { ...command, detail: kind } : command; });
}

// ---- palette layout (2026-12-11): one row of chips, commands before models, one line a row ----
// Scopes: '' is All, '@commands' and '@models' split by kind, any other is a family (Help, "Insert" for "Insert · Solids"). The chip row shows
// All, Commands, Models and the FRONT_CHIPS families; every other family sits under More.
export const FRONT_CHIPS = ['Help', 'Learn'];
export const isModel = command => String(command?.id || '').startsWith('open:');
export function inScope(command, scope) {
  if (!scope) return true;
  if (scope === '@commands') return !isModel(command);
  if (scope === '@models') return isModel(command);
  return command.group === scope || String(command.group || '').startsWith(`${scope} · `);
}
export function chipRows(families) {
  const front = FRONT_CHIPS.filter(name => families.includes(name));
  return { front: ['@commands', '@models', ...front], more: families.filter(name => !front.includes(name)) };
}
export const scopeLabel = scope => (scope === '@commands' ? 'Commands' : scope === '@models' ? 'Models' : scope);
// A search's hits under headings: commands whose name holds every word typed, then models, then commands found only by their keywords or id
// ("Other commands"), each in its ranked order; one kind alone gets no heading.
const named = (command, words) => words.every(word => String(command.label || '').toLowerCase().includes(word));
export function kindRows(results, query = '') {
  const words = String(query).toLowerCase().split(/\s+/).filter(Boolean);
  const all = results.filter(command => !isModel(command)), models = results.filter(isModel);
  const commands = words.length ? all.filter(command => named(command, words)) : all, others = all.filter(command => !commands.includes(command));
  const sections = [['Commands', commands], ['Models', models], ['Other commands', others]].filter(([, list]) => list.length);
  if (sections.length < 2) return { rows: results.map(command => ({ command })), order: results };
  return { rows: sections.flatMap(([head, list]) => [{ head }, ...list.map(command => ({ command }))]), order: sections.flatMap(([, list]) => list) };
}
