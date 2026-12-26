// The Add buttons of the Documents ribbon (proposal D, 2026-12-18): each writes ordinary MT text into the document's source, after the line a
// person chose (or inside it, when it holds lines), else at the end of the document. Undo, Split and Save then work as for typed text.
// Nothing here knows more of the language than its block words (docs/architecture/MT_DOCUMENT_GRAMMAR.md); the server checks what is written.

const CONTAINERS = new Set(['section', 'clause', 'procedure', 'message', 'list']);

/** The statements of `text` between `from` and `to`: { word, start, end, open, close, children }. `open` and `close` are the braces of a block. */
function statements(text, from, to) {
  const found = [];
  let index = from;
  while (index < to) {
    while (index < to && /\s/.test(text[index])) index += 1;
    if (text.startsWith('//', index)) { index = text.indexOf('\n', index); if (index < 0) index = to; continue; }
    if (index >= to || text[index] === '}') break;
    const start = index, word = /^[A-Za-z]\w*/.exec(text.slice(index, index + 40))?.[0] || '';
    let open = -1, close = -1;
    while (index < to) {
      const letter = text[index];
      if (letter === '"') { index += 1; while (index < to && text[index] !== '"') index += text[index] === '\\' ? 2 : 1; index += 1; continue; }
      if (text.startsWith('//', index)) { index = text.indexOf('\n', index); if (index < 0) index = to; continue; }
      if (letter === ';') { index += 1; break; }
      if (letter === '{') { open = index; close = matching(text, index, to); index = close + 1; if (text[index] === ';') index += 1; break; }
      index += 1;
    }
    const row = { word, start, end: index, open, close, children: [] };
    if (open >= 0 && CONTAINERS.has(word)) row.children = statements(text, open + 1, close);
    found.push(row);
  }
  return found;
}

function matching(text, open, to) {
  let depth = 0;
  for (let index = open; index < to; index += 1) {
    const letter = text[index];
    if (letter === '"') { index += 1; while (index < to && text[index] !== '"') index += text[index] === '\\' ? 2 : 1; continue; }
    if (text.startsWith('//', index)) { const end = text.indexOf('\n', index); index = end < 0 ? to : end; continue; }
    if (letter === '{') depth += 1;
    else if (letter === '}') { depth -= 1; if (depth === 0) return index; }
  }
  return to - 1;
}

/** The `document { }` block of the source and the statements in it, or null when the source has none. */
export function documentBody(text) {
  const head = /\bdocument\s*\{/.exec(text);
  if (!head) return null;
  const open = head.index + head[0].length - 1, close = matching(text, open, text.length);
  return { open, close, blocks: statements(text, open + 1, close) };
}

const lineOf = (text, offset) => text.slice(0, offset).split('\n').length;
const indentAt = (text, offset) => /[ \t]*$/.exec(text.slice(text.lastIndexOf('\n', offset - 1) + 1, offset))[0];
const lineIndent = (text, offset) => /^[ \t]*/.exec(text.slice(text.lastIndexOf('\n', offset - 1) + 1))[0];   // the indent of the line that holds offset

/** The statement that begins on `line` (1-based), deepest first, with the chain of blocks it sits in. */
export function statementAt(text, line) {
  const body = documentBody(text);
  if (!body || !line) return null;
  let path = null;
  const walk = (rows, chain) => rows.forEach(row => {
    const from = lineOf(text, row.start), to = lineOf(text, row.end);
    if (line < from || line > to) return;
    path = [...chain, row];
    walk(row.children, path);
  });
  walk(body.blocks, []);
  return path ? { row: path.at(-1), chain: path.slice(0, -1), body } : null;
}

// The code without its strings and comments: "See R-12 of ISO 9001" is prose, not an anchor (DOC-053). Same length, so offsets hold.
const codeOnly = text => text.replace(/"(?:[^"\\\n]|\\.)*"|\/\/[^\n]*/g, found => found.replace(/[^\n]/g, ' '));

/** The line (1-based) where the unit with this anchor is written in the code now, or 0: `requirement R-4`, `table T-2`. The page may be a little behind the code (DOC-058). */
export function lineOfAnchor(text, anchor) {
  if (!anchor) return 0;
  const escaped = anchor.replace(/[.*+?^${}()|[\]\\]/g, '\\/** The next free number of an anchor such as R-4 or T-2: one more than the highest written in the code (not in its strings). */');
  const found = new RegExp(`\\b[A-Za-z]\\w*\\s+${escaped}(?![\\w.-])`).exec(codeOnly(text));
  return found ? text.slice(0, found.index).split('\n').length : 0;
}

/** The next free number of an anchor such as R-4 or T-2: one more than the highest written in the code (not in its strings). */
export function nextAnchor(text, prefix) {
  const numbers = [...codeOnly(text).matchAll(new RegExp(`\\b${prefix}-(\\d+)\\b`, 'g'))].map(found => Number(found[1]));
  return `${prefix}-${numbers.length ? Math.max(...numbers) + 1 : 1}`;
}

/** One more than the highest leading number of a section or clause title ("4 Torque" -> 5). */
function nextSectionNumber(text) {
  const numbers = [...text.matchAll(/\b(?:section|clause)\s+(?:[\w.-]+\s+)?"(\d+)[ .]/g)].map(found => Number(found[1]));
  return numbers.length ? Math.max(...numbers) + 1 : 1;
}

/** The number of a clause written inside the chosen section: "4 Torque" holding 4.1 gives 4.2. Null when the clause does not go inside a numbered section. */
function nextClauseNumber(text, near) {
  if (near?.row.word !== 'section' || near.row.open < 0) return null;
  const own = /"(\d+(?:\.\d+)*)[ .]/.exec(text.slice(near.row.start, near.row.open))?.[1];
  if (!own) return null;
  const escaped = own.replace(/\./g, '\\.'), anchor = new RegExp(`^(?:section|clause)\\s+${escaped}\\.(\\d+)\\b`), title = new RegExp(`"${escaped}\\.(\\d+)\\b`);
  const numbers = near.row.children.filter(row => row.word === 'clause' || row.word === 'section').map(row => text.slice(row.start, row.open >= 0 ? row.open : row.end))
    .map(head => Number((anchor.exec(head) || title.exec(head))?.[1] ?? NaN)).filter(Number.isFinite);
  return `${own}.${numbers.length ? Math.max(...numbers) + 1 : 1}`;
}

const today = () => new Date().toISOString().slice(0, 10);
const quoted = text => `"${text}"`;
const PLACE = '…';   // what a person writes over: chosen in the code once the line is in

/** The lines each Add button writes. `near` is the statement chosen, `text` the whole source. Each gives { kind: 'block' | 'leaf', lines } or a refusal. */
const ADD = {
  clause: (text, near) => { const number = nextClauseNumber(text, near) ?? nextSectionNumber(text); return { kind: 'block', lines: [`clause ${number} ${quoted(`${number} ${PLACE}`)} {`, `  paragraph ${quoted(PLACE)};`, '}'] }; },
  section: text => { const number = nextSectionNumber(text); return { kind: 'block', lines: [`section ${quoted(`${number} ${PLACE}`)} {`, `  paragraph ${quoted(PLACE)};`, '}'] }; },
  requirement: text => ({ kind: 'leaf', lines: [`requirement ${nextAnchor(text, 'R')} shall ${quoted(PLACE)} { }`] }),
  table: text => ({ kind: 'leaf', lines: [`table ${nextAnchor(text, 'T')} ${quoted(PLACE)} {`, `  columns ${quoted('What')}, ${quoted('Value')};`, `  row ${quoted(PLACE)}, ${quoted('')};`, '}'] }),
  value: text => ({ kind: 'leaf', lines: [`value ${nextAnchor(text, 'V')} measured ${quoted(PLACE)} 0 mm;`] }),
  figure: text => ({ kind: 'leaf', lines: [`figure ${nextAnchor(text, 'F')} ${quoted(PLACE)} from ${quoted('Figures/picture.png')};`] }),
  decision: text => ({ kind: 'leaf', lines: [`decision ${nextAnchor(text, 'D')} accepted ${quoted(PLACE)} applies when ${quoted('serial … and later')} authority ${quoted('Change board')} signed ${quoted(today())} effective ${quoted(today())};`] }),
  limit: text => ({ kind: 'leaf', lines: [`decision ${nextAnchor(text, 'D')} accepted ${quoted(`New limit: ${PLACE}`)} limit <= 0 mm applies when ${quoted('serial … and later')} authority ${quoted('Change board')} signed ${quoted(today())} effective ${quoted(today())};`] }),
  step: (text, near) => {
    const holder = near?.row.word === 'procedure' ? near.row : near?.chain.findLast(row => row.word === 'procedure');
    const steps = holder ? [...text.slice(holder.open, holder.close).matchAll(/\bstep\s+(\d+)/g)].map(found => Number(found[1])) : [];
    return { kind: 'leaf', lines: [`step ${steps.length ? Math.max(...steps) + 1 : 1} ${quoted(PLACE)};`] };
  },
  warning: () => ({ kind: 'leaf', lines: [`warning ${quoted(PLACE)};`] }),
  attachment: text => ({ kind: 'leaf', lines: [`attachment ${nextAnchor(text, 'A')} ${quoted('file name')} type ${quoted('application/octet-stream')};`] }),
};

/** The source with a new unit written into it: { text, from, to } (the placeholder to write over), or { refused } saying why nothing was written.
 * A file with CRLF line ends keeps them (DOC-055): the work is done on \n and the result written back with the file's own ending. */
export function addUnit(text, what, line = 0) {
  if (!text.includes('\r\n')) return addUnitLines(text, what, line);
  const made = addUnitLines(text.replace(/\r\n/g, '\n'), what, line);
  if (made.refused) return made;
  const shift = offset => offset + (made.text.slice(0, offset).match(/\n/g) || []).length;
  return { ...made, text: made.text.replace(/\n/g, '\r\n'), from: shift(made.from), to: shift(made.to) };
}

function addUnitLines(text, what, line = 0) {
  const body = documentBody(text);
  if (!body) return { refused: 'This document has no document block to write into.' };
  const near = statementAt(text, line);
  if (what === 'answer') return answer(text, body);
  if (what === 'proposal') return proposal(text, body, near);
  if (what === 'when') return appliesWhen(text, near, ` applies when ${quoted('…')}`, 'applies when');
  if (what === 'from') return appliesWhen(text, near, near?.row.word === 'decision' ? ` effective ${quoted(today())}` : ` applies when ${quoted('serial … and later')}`, near?.row.word === 'decision' ? 'effective' : 'applies when');
  if (what === 'row') return tableRow(text, near);
  if (what === 'column') return tableColumn(text, near);
  const made = ADD[what]?.(text, near);
  if (!made) return { refused: `There is no Add for ${what}.` };
  return place(text, body, near, made);
}

function place(text, body, near, made) {
  let at, indent;
  const inside = near && (CONTAINERS.has(near.row.word) && near.row.open >= 0 && (made.kind === 'leaf' || near.row.word === 'section' && made.lines[0].startsWith('clause')));
  if (inside) { at = near.row.close; indent = `${indentAt(text, near.row.start)}  `; }                    // the last line of the chosen section, procedure or message
  else if (near && made.kind === 'leaf') { at = near.row.end; indent = indentAt(text, near.row.start); }   // just after the chosen line
  else if (near && made.kind === 'block') { const top = near.chain[0] || near.row; at = top.end; indent = indentAt(text, top.start); }   // a section after the section that holds the chosen line
  else if (body.blocks.length) { const last = body.blocks.at(-1); at = last.end; indent = indentAt(text, last.start); }
  else {   // an empty document { }: the first line inside, one step in from the line of document {, and the brace on its own line after it (DOC-054)
    const outer = lineIndent(text, body.open), between = text.slice(body.open + 1, body.close);
    const written = made.lines.map(row => `${outer}  ${row}`).join('\n'), head = text.slice(0, body.close).replace(/\s*$/, '');   // a comment inside stays
    const next = `${head}\n${written}\n${outer}${text.slice(body.close)}`, first = head.length + 1, spot = written.indexOf(PLACE);
    if (codeOnly(between).replace(/"\s*"/g, "").trim()) return { refused: 'The document block holds something that is not a statement: fix it in the code first.' };
    return spot >= 0 ? { text: next, from: first + spot, to: first + spot + PLACE.length } : { text: next, from: first, to: first };
  }
  const written = made.lines.map(row => indent + row).join('\n');
  const before = text.slice(0, at), after = text.slice(at), kept = inside ? before.replace(/[ \t]*$/, '') : before;
  const lead = inside && kept.endsWith('\n') ? '' : '\n', trail = inside && !/^\s*\n/.test(after) ? `\n${indentAt(text, near.row.start)}` : '';
  const next = `${kept}${lead}${written}${trail}${after}`, first = kept.length + lead.length, spot = written.indexOf(PLACE);
  return spot >= 0 ? { text: next, from: first + spot, to: first + spot + PLACE.length } : { text: next, from: first, to: first };
}

/** A word after the chosen line, before its semicolon (or as a line of its own inside a requirement written with braces). */
function appliesWhen(text, near, words, name) {
  if (!near) return { refused: `Choose a line on the page first: ${name} is said of one line.` };
  const { row } = near;
  if (CONTAINERS.has(row.word)) return { refused: `Choose a line inside the ${row.word}: ${name} is written on a statement here.` };
  const said = new RegExp(`\\b${name}\\s+"([^"]*)"`).exec(text.slice(row.start, row.end));   // it says so already: that value is chosen, to be written over
  if (said) { const from = row.start + said.index + said[0].indexOf('"') + 1; return { text, from, to: from + said[1].length }; }
  if (row.open >= 0 && row.word === 'requirement') {
    const indent = `${indentAt(text, row.start)}  `, line = `${words.trim()};`, at = row.close;
    const next = `${text.slice(0, at).replace(/[ \t]*$/, '')}${text.slice(0, at).endsWith('\n') ? '' : ' '}${line} ${text.slice(at)}`;
    const from = next.indexOf(line, row.open) + line.indexOf('"') + 1;
    return { text: next, from, to: from + (/"([^"]*)"/.exec(line)?.[1].length || 0) };
  }
  if (row.open >= 0) return { refused: `A ${row.word} with braces takes ${name} on its own lines: write it in the code.` };
  const semicolon = text.lastIndexOf(';', row.end);
  const next = text.slice(0, semicolon) + words + text.slice(semicolon);
  const from = semicolon + words.indexOf('"') + 1;
  return { text: next, from, to: from + (/"([^"]*)"/.exec(words)?.[1].length || 0) };
}

/** An answer to the last message: from and to swapped, Re: before its subject, at the end of the document. */
function answer(text, body) {
  const messages = [];
  const walk = rows => rows.forEach(row => { if (row.word === 'message') messages.push(row); walk(row.children); });
  walk(body.blocks);
  const last = messages.at(-1), head = last ? text.slice(last.start, last.open) : '';
  const field = name => new RegExp(`\\b${name}\\s+"([^"]*)"`).exec(head)?.[1];
  const subject = field('subject') || '', reply = subject && !/^re:/i.test(subject) ? `Re: ${subject}` : subject || PLACE;
  const made = { kind: 'block', lines: [
    `message ${nextAnchor(text, 'M')} from ${quoted(field('to') || 'you@example.com')} to ${quoted(field('from') || PLACE)} date ${quoted(new Date().toISOString().slice(0, 19))}${field('messageId') ? ` inReplyTo ${quoted(field('messageId'))}` : ''} subject ${quoted(reply)} {`,
    `  paragraph ${quoted(PLACE)};`, '}'] };
  return place(text, body, null, made);
}

/** A proposal in the chosen message (or the last one), quoting it. */
function proposal(text, body, near) {
  let message = near?.row.word === 'message' ? near.row : near?.chain.findLast(row => row.word === 'message');
  if (!message) { const all = []; const walk = rows => rows.forEach(row => { if (row.word === 'message') all.push(row); walk(row.children); }); walk(body.blocks); message = all.at(-1); }
  const anchor = message && /\bmessage\s+([\w.-]+)/.exec(text.slice(message.start, message.open))?.[1];
  const made = { kind: 'leaf', lines: [`decision ${nextAnchor(text, 'D')} proposed ${quoted(PLACE)}${anchor ? ` quotes ${anchor}` : ''};`] };
  return place(text, body, message ? { row: message, chain: [] } : near, made);
}

const tableOf = near => near && (near.row.word === 'table' ? near.row : null);
const columnsOf = (text, table) => /\bcolumns\s+((?:"[^"]*"\s*,?\s*)+);/.exec(text.slice(table.open, table.close));

/** A row at the end of the chosen table, with as many empty cells as it has columns. */
function tableRow(text, near) {
  const table = tableOf(near);
  if (!table) return { refused: 'Choose a table on the page first.' };
  const columns = columnsOf(text, table), lastRow = rowsOf(text, table).at(-1);
  const count = columns ? (columns[1].match(/"[^"]*"/g) || []).length : lastRow ? splitCells(lastRow.cells).length : 0;
  if (!count) return { refused: 'This table names its rows in its signature: add a member there, in the code.' };
  const line = `row ${[quoted(PLACE), ...Array(count - 1).fill(quoted(''))].join(', ')};`;
  const indent = `${indentAt(text, table.start)}  `, at = lastRow ? lastRow.end : table.close;
  const before = text.slice(0, at), lead = `\n${indent}`;
  const next = `${before}${lead}${line}${lastRow ? '' : `\n${indentAt(text, table.start)}`}${text.slice(at)}`;
  const from = before.length + lead.length + line.indexOf(PLACE);
  return { text: next, from, to: from + PLACE.length };
}

/** The rows of a table, found with the quote-aware scanner so a ";" inside a quoted cell does not end the row: { start, end, cells, semicolon }. */
function rowsOf(text, table) {
  return statements(text, table.open + 1, table.close).filter(row => row.word === 'row' && row.open < 0 && text[row.end - 1] === ';')
    .map(row => ({ start: row.start, end: row.end, semicolon: row.end - 1, cells: text.slice(row.start + 3, row.end - 1).trim() }));
}

const splitCells = list => (list.match(/"(?:[^"\\]|\\.)*"|[^,]+/g) || []).map(cell => cell.trim()).filter(Boolean);

/** A column at the end of the chosen table: its name after the others, and an empty cell at the end of every row. */
function tableColumn(text, near) {
  const table = tableOf(near);
  if (!table) return { refused: 'Choose a table on the page first.' };
  const columns = columnsOf(text, table);
  if (!columns) return { refused: 'This table declares its columns in its signature (after its title): add the column there, in the code.' };
  const name = 'New column';
  let changed = text.slice(0, table.close);
  for (const row of rowsOf(text, table).reverse()) changed = `${changed.slice(0, row.start)}row ${row.cells}, "";${changed.slice(row.end)}`;   // from the last row back, so earlier offsets hold
  const inner = changed.slice(table.open + 1).replace(/\bcolumns\s+((?:"[^"]*"\s*,?\s*)+);/, (line, list) => `columns ${list.trim()}, ${quoted(name)};`);
  const next = text.slice(0, table.open + 1) + inner + text.slice(table.close);
  const from = next.indexOf(quoted(name), table.open) + 1;
  return { text: next, from, to: from + name.length };
}

/** The Add buttons, and what each says in the ribbon (commandMap.js). Words the language has no way to say are not here: see the README of proposal D. */
export const ADDS = ['clause', 'section', 'requirement', 'when', 'table', 'value', 'figure', 'decision', 'limit', 'from', 'answer', 'proposal', 'attachment', 'step', 'warning', 'row', 'column'];
