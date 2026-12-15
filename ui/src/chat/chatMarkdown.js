// A small, safe markdown reader for assistant replies: paragraphs, headings, bullet and numbered lists, quotes, fenced code,
// **bold**, *italic*, `code` and links ([text](https://...) or a bare https:// address; only web addresses become links). It returns plain data (never HTML), so whatever the model writes is shown as text, not run.

const FENCE = /^\s*```/;
const HEADING = /^\s{0,3}#{1,4}\s+(.*)$/;
const BULLET = /^(\s*)[-*•]\s+(.*)$/;
const NUMBER = /^(\s*)(\d+)[.)]\s+(.*)$/;

// a citation of the turn's tool results: [2], [1, 3]; not a link "[1](...)" nor an index "x[1]" (the server's studio_chat_cite.CITE)
const CITE = /^\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\](?!\()/;
const REF = /^\[([^[\]\n]*[@#][^[\]\n]*)\](?!\()/;   // a line of a document: [DRW-1120@B#N-4a] (the server's documents.cite_lines)
const LINK = /^\[([^\]\n]{1,200})\]\((https?:\/\/[^\s)]{1,500})\)/;   // [text](https://...)
const URL_AT = /^https?:\/\/[^\s<>()]+[^\s<>().,;:!?'"]/;               // a bare web address, without the full stop after it
const QUOTE = /^\s{0,3}>\s?(.*)$/;

/** Inline text -> [{ t: 'text' | 'bold' | 'italic' | 'code' | 'cite' | 'ref' | 'link', v | children | href }]. An unclosed marker stays literal text. */
export function parseInline(text, allowBold = true) {
  const out = [];
  let rest = String(text), buffer = '';
  const flush = () => { if (buffer) { out.push({ t: 'text', v: buffer }); buffer = ''; } };
  while (rest) {
    const cite = rest[0] === '[' && !/[\w`]$/.test(buffer) ? CITE.exec(rest) : null;
    if (cite) { flush(); out.push({ t: 'cite', v: cite[1].split(',').map(Number) }); rest = rest.slice(cite[0].length); continue; }
    const ref = rest[0] === '[' && !/[\w`]$/.test(buffer) ? REF.exec(rest) : null;
    if (ref) { flush(); out.push({ t: 'ref', v: ref[1] }); rest = rest.slice(ref[0].length); continue; }
    const link = rest[0] === '[' ? LINK.exec(rest) : null;
    if (link) { flush(); out.push({ t: 'link', href: link[2], children: parseInline(link[1], allowBold) }); rest = rest.slice(link[0].length); continue; }
    const address = rest[0] === 'h' && !/[\w/]$/.test(buffer) ? URL_AT.exec(rest) : null;
    if (address) { flush(); out.push({ t: 'link', href: address[0], children: [{ t: 'text', v: address[0] }] }); rest = rest.slice(address[0].length); continue; }
    if (rest[0] === '`') {
      const end = rest.indexOf('`', 1);
      if (end > 1) { flush(); out.push({ t: 'code', v: rest.slice(1, end) }); rest = rest.slice(end + 1); continue; }
    } else if (allowBold && rest.startsWith('**') && rest[2] && !/\s/.test(rest[2])) {   // bold never opens before a space (so "2 ** 3" is maths)
      let end = rest.indexOf('**', 3);
      while (end > 0 && /\s/.test(rest[end - 1])) end = rest.indexOf('**', end + 2);      // ...and never closes after one
      if (end > 2) { flush(); out.push({ t: 'bold', children: parseInline(rest.slice(2, end), false) }); rest = rest.slice(end + 2); continue; }
    } else if (allowBold && (rest[0] === '*' || rest[0] === '_') && rest[1] && !/[\s*_]/.test(rest[1]) && !/\w$/.test(buffer)) {
      // *italic* or _italic_: never opens before a space or inside a word (snake_case, 2*3*4), never closes after a space
      const mark = rest[0];
      let end = rest.indexOf(mark, 2);
      while (end > 0 && (/\s/.test(rest[end - 1]) || (mark === '_' && /\w/.test(rest[end + 1] || '')))) end = rest.indexOf(mark, end + 1);
      if (end > 1 && !rest.slice(1, end).includes('\n')) { flush(); out.push({ t: 'italic', children: parseInline(rest.slice(1, end), false) }); rest = rest.slice(end + 1); continue; }
    }
    buffer += rest[0];
    rest = rest.slice(1);
  }
  flush();
  return out;
}

const SEPARATOR = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
const isRow = line => line.includes('|');

/** Split a table row into cells; an escaped \| stays inside its cell and the outer pipes are optional. */
function cells(line) {
  const parts = []; let current = '';
  for (let i = 0; i < line.length; i++) {
    if (line[i] === '\\' && line[i + 1] === '|') { current += '|'; i++; } else if (line[i] === '|') { parts.push(current); current = ''; } else current += line[i];
  }
  parts.push(current);
  if (parts[0].trim() === '') parts.shift();
  if (parts.length && parts[parts.length - 1].trim() === '') parts.pop();
  return parts.map(part => part.trim());
}
const startsTable = (lines, i) => i + 1 < lines.length && isRow(lines[i]) && SEPARATOR.test(lines[i + 1]) && lines[i + 1].includes('-');

const special = (line, lines, i) => FENCE.test(line) || HEADING.test(line) || BULLET.test(line) || NUMBER.test(line) || QUOTE.test(line) || (lines ? startsTable(lines, i) : false);

export function parseBlocks(source) {
  const lines = String(source ?? '').replace(/\r\n?/g, '\n').split('\n');
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (FENCE.test(line)) {
      const body = [], language = line.trim().slice(3).trim().split(/\s+/)[0].toLowerCase();   // ```mermaid -> 'mermaid'
      i++;
      while (i < lines.length && !FENCE.test(lines[i])) body.push(lines[i++]);
      i++;   // the closing fence, if there is one
      blocks.push({ type: 'code', text: body.join('\n'), ...(language ? { language } : {}) });
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) { blocks.push({ type: 'heading', inlines: parseInline(heading[1]) }); i++; continue; }
    if (startsTable(lines, i)) {
      const head = cells(line), align = cells(lines[i + 1]).map(cell => cell.startsWith(':') && cell.endsWith(':') ? 'center' : cell.endsWith(':') ? 'right' : 'left'), rows = [];
      i += 2;
      while (i < lines.length && lines[i].trim() && isRow(lines[i])) rows.push(cells(lines[i++]));
      const width = head.length;
      blocks.push({ type: 'table', align, head: head.map(text => parseInline(text)), rows: rows.map(row => Array.from({ length: width }, (_, k) => parseInline(row[k] ?? ''))) });
      continue;
    }
    if (QUOTE.test(line)) {
      const quoted = [];
      while (i < lines.length && QUOTE.test(lines[i])) quoted.push(QUOTE.exec(lines[i++])[1]);
      blocks.push({ type: 'quote', lines: quoted.filter(text => text.trim()).map(text => parseInline(text)) });
      continue;
    }
    const numbered = NUMBER.exec(line), bullet = BULLET.exec(line);
    if (numbered || bullet) {
      const ordered = Boolean(numbered), pattern = ordered ? NUMBER : BULLET, start = ordered ? Number(numbered[2]) : 1, items = [];
      while (i < lines.length) {
        const match = pattern.exec(lines[i]);
        if (!match) break;
        const parts = [ordered ? match[3] : match[2]];
        i++;
        while (i < lines.length && lines[i].trim() && /^\s{2,}\S/.test(lines[i]) && !special(lines[i], lines, i)) parts.push(lines[i++].trim());   // an indented continuation line
        items.push(parseInline(parts.join(' ')));
      }
      blocks.push({ type: ordered ? 'ol' : 'ul', start, items });
      continue;
    }
    const paragraph = [];
    while (i < lines.length && lines[i].trim() && !special(lines[i], lines, i)) paragraph.push(lines[i++]);
    if (!paragraph.length) { paragraph.push(lines[i++]); }   // a line that looks special but is not complete still has to go somewhere
    blocks.push({ type: 'p', lines: paragraph.map(text => parseInline(text)) });
  }
  return blocks;
}

/** The text of parsed inline parts, without markers. */
export function plainText(parts) {
  return (parts || []).map(part => part.t === 'bold' || part.t === 'italic' || part.t === 'link' ? plainText(part.children) : part.t === 'cite' ? `[${part.v.join(', ')}]` : part.t === 'ref' ? `[${part.v}]` : part.v).join('');
}

const number = text => {   // "12.5 mm", "-3", "1 234" read as numbers; anything else is text
  const match = /^\s*([-+]?\d[\d\s]*(?:[.,]\d+)?)/.exec(text);
  return match ? Number(match[1].replace(/\s/g, '').replace(',', '.')) : NaN;
};

/** Table rows sorted by one column: numbers by value, text alphabetically; rows that tie keep their order. */
export function sortRows(rows, column, down = false) {
  const keyed = rows.map((row, index) => ({ row, index, text: plainText(row[column]), value: number(plainText(row[column])) }));
  const numeric = keyed.every(item => !Number.isNaN(item.value) || !item.text.trim());
  keyed.sort((a, b) => {
    const order = numeric ? (a.value || 0) - (b.value || 0) : a.text.localeCompare(b.text, undefined, { numeric: true, sensitivity: 'base' });
    return (down ? -order : order) || a.index - b.index;
  });
  return keyed.map(item => item.row);
}

/** A parsed table as CSV (quoted where needed). */
export function tableCsv(block) {
  const quote = text => /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  return [block.head, ...block.rows].map(row => row.map(cell => quote(plainText(cell))).join(',')).join('\n');
}

// A block the model labelled "text" (or nothing) that is MT: a real answer showed `bore: HoleSolid(solid=disc.solid, x=0 mm, ...)` under
// "text", with no colours. A feature line (`name: Class(input=..., ...)`), a module, parameter or output line, or an MT class head.
const MT_LINE = /^\s*(?:[A-Za-z_]\w*\s*:\s*[A-Z]\w*(?:\.\w+)*\s*\(.*=|(?:module|parameter|output)\s+\w|MT\s+\w+\s*\{)/m;
export function looksLikeMt(language, text) {
  return ['', 'text', 'plain', 'plaintext', 'txt'].includes(String(language || '').toLowerCase()) && MT_LINE.test(String(text || ''));
}

