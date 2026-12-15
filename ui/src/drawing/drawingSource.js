// A drawing's settings read from, and written into, its MT source (grammar: mtstudio/language/mt_drawing.py). Inspect changes the source
// as a person typing would, so undo, Split and Save work the same for both.
export const DIRECTION_NAME = { front: 'Front', top: 'Top', bottom: 'Bottom', left: 'Left', right: 'Right', back: 'Back', iso: 'Isometric', exploded: 'Exploded' };
export const STANDARD_VIEWS = ['view V1 front;', 'view V2 top;', 'view V3 left;', 'view V4 iso;'];
const escaped = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// the same text with strings and comments blanked out, so that a brace or a word inside one is never taken for the source's own
const bare = source => source.replace(/"(?:[^"\\\n]|\\.)*"|\/\/[^\n]*|\/\*[\s\S]*?\*\//g, found => found.replace(/[^\n]/g, '_'));

/** Where the body of a block lies: { from, to }, or null when the drawing has no such block. */
function blockOf(source, name) {
  const text = bare(source), head = new RegExp(`(?:^|[\\s;{}])${name}\\s*\\{`).exec(text);
  if (!head) return null;
  const from = head.index + head[0].length;
  for (let at = from, depth = 1; at < text.length; at++) {
    if (text[at] === '{') depth++;
    else if (text[at] === '}' && --depth === 0) return { from, to: at };
  }
  return null;
}

// the statements of a block, each with where it starts and ends (the semicolon included)
function statements(source, name) {
  const block = blockOf(source, name);
  if (!block) return [];
  const rows = [], text = bare(source);
  for (let at = block.from; at < block.to;) {
    const end = text.indexOf(';', at);
    if (end < 0 || end >= block.to) break;
    const start = at + /^(?:\s|_{2,}(?=\s))*/.exec(text.slice(at, end))[0].length;   // a comment before the statement is not part of it
    rows.push({ text: source.slice(start, end).trim(), from: start, to: end + 1 });
    at = end + 1;
  }
  return rows;
}

export function sheetField(source, key) {
  const row = statements(source, 'sheet').find(item => new RegExp(`^${escaped(key)}\\s`).test(item.text));
  return row ? row.text.slice(key.length).trim().replace(/^"(.*)"$/, '$1') : '';
}

/** The source with a sheet setting changed, or added when it is not written yet. `null` when the drawing has no sheet block. */
export function setSheetField(source, key, value) {
  const block = blockOf(source, 'sheet');
  if (!block) return null;
  const said = key === 'generalTolerance' ? `"${String(value).replace(/["\\\n]/g, '')}"` : value;
  const row = statements(source, 'sheet').find(item => new RegExp(`^${escaped(key)}\\s`).test(item.text));
  return row ? `${source.slice(0, row.from)}${key} ${said};${source.slice(row.to)}` : insert(source, block, `${key} ${said};`);
}

function insert(source, block, statement) {
  const body = source.slice(block.from, block.to), end = block.from + body.trimEnd().length, rest = source.slice(end, block.to);
  const indent = /\n([ \t]*)\S[^\n]*$/.exec(source.slice(block.from, end))?.[1];
  return `${source.slice(0, end)}${indent === undefined ? ' ' : `\n${indent}`}${statement}${rest || ' '}${source.slice(block.to)}`;
}

/** The views the source names: [{ id, kind, name, statement }]. A drawing that leaves its views to the program gives none. */
export function viewsOf(source) {
  return statements(source, 'views').map(({ text }) => {
    const words = text.split(/\s+/), [kind, id] = words;
    if (kind === 'view') return { id, kind, direction: words[2], name: DIRECTION_NAME[words[2]] || words[2], statement: text };
    if (kind === 'section') return { id, kind, name: `Section ${id}-${id}`, note: text.replace(/^.*\bat\s+/, ''), statement: text };
    if (kind === 'detail') return { id, kind, name: `Detail ${id}`, note: /\bof\s+(\S+)/.exec(text)?.[1], statement: text };
    return kind === 'auxiliary' && words[2] === 'of' ? { id, kind, name: `Auxiliary ${id}`, statement: text } : null;
  }).filter(Boolean);
}

/** The source with a statement added to its views, for example `section A of V1 at x 30 mm;`. */
export function addView(source, statement) { const block = blockOf(source, 'views'); return block ? insert(source, block, statement) : null; }

export function removeView(source, statement) {
  const row = statements(source, 'views').find(item => item.text === statement);
  return row ? source.slice(0, row.from).replace(/[ \t]+$/, ' ') + source.slice(row.to).replace(/^[ \t]+/, '') : null;
}

/** The four usual views, put back in place of the ones written; sections, details and the other choices stay. */
export function standardViews(source) {
  let next = source;
  for (const row of viewsOf(source).filter(item => item.kind === 'view')) next = removeView(next, row.statement);
  const block = blockOf(next, 'views');
  if (!block) return null;
  return `${next.slice(0, block.from)} ${STANDARD_VIEWS.join(' ')} ${next.slice(block.from).replace(/^[ \t]+/, '')}`;
}

/** The next letter no section, detail or auxiliary view has taken. */
export function freeLetter(source) { const used = new Set(viewsOf(source).map(row => row.id)); return [...'ABCDEFGHJKLMNPRSTUVWXYZ'].find(letter => !used.has(letter)) || 'A'; }
export function freeViewName(source) { const used = new Set(viewsOf(source).map(row => row.id)); let number = 1; while (used.has(`V${number}`)) number++; return `V${number}`; }

// Small edits of a drawing's MT source from buttons (audit DM-150, DM-157): a line put in its annotations block, which is made when there is none.
const BLOCK = /(^|\n)([ \t]*)annotations\s*\{([^{}]*)\}/;

/** The source with `line` (no semicolon) added to the annotations; `replace` names a word whose older line it takes the place of (inspection on -> inspection off). */
export function withAnnotation(source, line, replace = '') {
  const found = BLOCK.exec(source), end = source.includes('\r\n') ? '\r\n' : '\n';
  if (!found) {
    const last = source.lastIndexOf('}');
    return last < 0 ? source : `${source.slice(0, last).trimEnd()}${end}  annotations { ${line}; }${end}${source.slice(last)}`;
  }
  let body = found[3];
  if (replace) body = body.replace(new RegExp(`(^|[;\\n]|\\s)${replace}\\s+[^;]*;`), '$1').replace(/[ \t]+$/, '');
  const many = body.includes('\n'), next = many ? `${body.trimEnd()}${end}${found[2]}  ${line};${end}${found[2]}` : `${body.trimEnd()} ${line}; `;
  const start = found.index + found[0].indexOf('{') + 1;
  return source.slice(0, start) + next + source.slice(start + found[3].length);
}

/** Is an on/off line of the annotations on? */
export const annotationOn = (source, name) => new RegExp(`\\b${name}\\s+on\\s*;`).test(BLOCK.exec(source || '')?.[3] || '');

const PLACED = /^(dim|radius|diameter|chamfer|datum|finish|gdt|leader|hole|edge|balloon)\s/;

/** The sizes and symbols put on the sheet by hand, as their lines: [{ line, name }]. */
export function placedLines(source) {
  return (BLOCK.exec(source || '')?.[3] || '').replace(/"[^"]*"/g, text => text.replace(/;/g, '\u0001')).split(';').map(row => row.replace(/\u0001/g, ';').trim()).filter(row => PLACED.test(row))
    .map(line => { const words = line.split(/\s+(?:at|between)\s+\(/)[0]; return { line, name: words.replace(/^dim /, 'size ').replace(/^gdt /, '').replace(/^leader /, '').replace(/^edge /, 'edge ').replace(/"/g, '') }; });
}

/** The source without one of those lines. */
export function withoutAnnotation(source, line) {
  const found = BLOCK.exec(source);
  if (!found) return source;
  const start = found.index + found[0].indexOf('{') + 1, at = found[3].indexOf(`${line};`);
  if (at < 0) return source;
  const before = found[3].slice(0, at).replace(/[ \t]+$/, '').replace(/\r?\n$/, ''), after = found[3].slice(at + line.length + 1);
  return source.slice(0, start) + before + after + source.slice(start + found[3].length);
}

/** A text of the sheet that can be a size of the model: { role, text }, or null for the title block, notes, tables and names. */
export const sizeAsked = (role, text) => (/^view:[^:]+:/.test(role || '') && !/:(?:title|name|label|centre|datum|finish|gdt)\b/.test(role) && /\d/.test(text || '') ? { role, text: text.trim() } : null);
