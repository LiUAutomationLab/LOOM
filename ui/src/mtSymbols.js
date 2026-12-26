import { CONSTANTS, KEYWORDS, NAMESPACES, OLD_SECTIONS, SECTIONS } from './mtStream.js';
import { LENGTH_UNITS as LENGTH_FACTORS, NESTED_BLOCKS } from './mtLexicon.js';
import { mateLines } from './mtMateLines.js';
import { everyParameterIsAnInput, sectionId } from './mtWords.js';
import { isPlacePort, placeableRow } from './placeBindings.js';
// A light index of an MT source for the editor: what is declared where, what a dotted name refers to, which names are unknown.
// It works on text with comments and strings blanked out, so it never reads a declaration out of a comment.
// Offsets are UTF-16 positions in the text, which is what the editor uses.

export const SECTION_NAMES = [...SECTIONS, ...Object.keys(OLD_SECTIONS), ...NESTED_BLOCKS];

export function maskSource(text) {
  const out = text.split('');
  let index = 0;
  while (index < text.length) {
    const start = index;
    if (text.startsWith('//', index)) { const end = text.indexOf('\n', index); index = end < 0 ? text.length : end; }
    else if (text.startsWith('/*', index)) { const end = text.indexOf('*/', index + 2); index = end < 0 ? text.length : end + 2; }
    else if (text[index] === '"') { index++; while (index < text.length && text[index] !== '"' && text[index] !== '\n') index += text[index] === '\\' ? 2 : 1; index = Math.min(text.length, index + 1); }
    else { index++; continue; }
    for (let at = start; at < index; at++) if (out[at] !== '\n' && out[at] !== '\r') out[at] = ' ';
  }
  return out.join('');
}

// A declaration starts a statement: after `;`, `{`, `}` or at a line start. Several statements often share a line.
const DECLARATIONS = [
  // each declaration sits on one line: an unfinished `module Geometry.Solids.Ex` must not swallow the next line's first word
  ['instance', /(?:^|[;{}])([ \t]*)module[ \t]+([\w.]+)(?:[ \t]*<[^>\n]*>)?[ \t]+([A-Za-z_]\w*)/gm],
  ['parameter', /(?:^|[;{}])([ \t]*)parameter[ \t]+[\w.<>, ]+?[ \t]+([A-Za-z_]\w*)\b/gm],
  ['value', /(?:^|[;{}])([ \t]*)value[ \t]+[\w.<>, ]+?[ \t]+([A-Za-z_]\w*)\b/gm],
  ['output', /(?:^|[;{}])([ \t]*)output[ \t]+[\w.<>, ]+?[ \t]+([A-Za-z_]\w*)\b/gm],
  ['let', /(?:^|[;{}])([ \t]*)let[ \t]+(?:[A-Za-z_][\w.]*(?:[ \t]*<[^;=\n]*>)?[ \t]+)?([A-Za-z_]\w*)(?=[ \t]*=)/gm],
  // `for each item in ...` and `for item in ...`: the loop variable is a local of the loop body
  ['loop', /(?:^|[;{}])([ \t]*)for[ \t]+(?:each[ \t]+)?([A-Za-z_]\w*)(?=[ \t]+in\b)/gm],
];

// The editor and the Code view around it index the same text on every keystroke (8 ms for a 1,200-line file): the last
// few results are kept, so the second asks for nothing. An index is never changed once built, so sharing it is safe.
const recent = [];
export function indexSource(text) {
  const key = String(text ?? '');
  const known = recent.find(entry => entry.text === key);
  if (known) return known.index;
  const index = buildIndex(key);
  recent.unshift({ text: key, index }); recent.length = Math.min(recent.length, 4);
  return index;
}

function buildIndex(text) {
  const masked = maskSource(text), lines = masked.split('\n');
  const lineStarts = [];
  let position = 0;
  for (const line of lines) { lineStarts.push(position); position += line.length + 1; }
  const lineOf = offset => { let low = 0, high = lineStarts.length - 1; while (low < high) { const mid = (low + high + 1) >> 1; if (lineStarts[mid] <= offset) low = mid; else high = mid - 1; } return low; };
  const index = { instances: new Map(), parameters: new Map(), values: new Map(), outputs: new Map(), lets: new Map(), loops: new Map(), symbols: [], sections: [], duplicates: [], lineStarts, masked, classLine: null };
  lines.forEach((line, number) => {
    const start = lineStarts[number];
    const klass = /^\s*MT\s+([A-Za-z_]\w*)/.exec(line);
    if (klass) { const at = start + line.indexOf(klass[1], klass.index); index.classLine = number; index.symbols.push({ kind: 'class', name: klass[1], line: number, from: at, to: at + klass[1].length }); return; }
    const section = /^\s*([A-Za-z_]\w*)\s*\{/.exec(line);
    if (section && SECTION_NAMES.includes(section[1])) {
      const from = start + line.indexOf(section[1]);
      index.sections.push({ name: section[1], id: sectionId(section[1]), line: number, from, to: from + section[1].length });
      index.symbols.push({ kind: 'section', name: section[1], line: number, from, to: from + section[1].length });
    }
  });
  const found = [];
  for (const [kind, pattern] of DECLARATIONS) {
    for (const match of masked.matchAll(pattern)) {
      const name = match[kind === 'instance' ? 3 : 2], from = match.index + match[0].length - name.length;
      const classFrom = kind === 'instance' ? match.index + match[0].indexOf(match[2], match[0].indexOf('module') + 6) : 0;
      found.push({ kind, name, line: lineOf(from), from, to: from + name.length, ...(kind === 'instance' ? { className: match[2], classFrom, classTo: classFrom + match[2].length } : {}) });
    }
  }
  index.mateLines = mateLines(masked, new Set(found.filter(symbol => symbol.kind === 'instance').map(symbol => symbol.name)));      // `hinge door.pin in frame.barrel;` is a step too
  index.mateWords = new Set(index.mateLines.flatMap(line => line.words.map(([from]) => from)));
  for (const line of index.mateLines) found.push({ ...line, line: lineOf(line.from) });
  found.sort((a, b) => a.from - b.from);
  // the block each declaration sits in, so `if` and `else` branches can reuse a name without it counting as a duplicate
  const open = [];
  let cursor = 0;
  for (const symbol of found) {
    for (; cursor < symbol.from; cursor++) { if (masked[cursor] === '{') open.push(cursor); else if (masked[cursor] === '}') open.pop(); }
    symbol.scope = open.length ? open[open.length - 1] : -1;
  }
  const tables = { instance: index.instances, parameter: index.parameters, value: index.values, output: index.outputs, let: index.lets, loop: index.loops }, taken = new Set();
  for (const symbol of found) {
    const key = `${symbol.kind}:${symbol.scope}:${symbol.name}`;
    if (taken.has(key)) index.duplicates.push(symbol); else taken.add(key);
    if (!tables[symbol.kind].has(symbol.name)) tables[symbol.kind].set(symbol.name, symbol);
    index.symbols.push(symbol);
  }
  index.symbols.sort((a, b) => a.from - b.from);
  // `outputs { }` (or `values configuration;` in an older file): every parameter without a value line of its own is an input of the same name (it points at its parameter)
  if (everyParameterIsAnInput(masked)) {
    for (const [name, symbol] of index.parameters) if (!index.values.has(name)) index.values.set(name, { ...symbol, kind: 'value', implied: true });
  }
  return index;
}

// The dotted name around an offset: `Geometry.Solids.Box`, `top.solid`, `inputs.width`. `part` is the segment under the offset.
export function dottedAt(masked, offset) {
  const isWord = char => char !== undefined && /[\w.]/.test(char);
  let from = offset, to = offset;
  while (from > 0 && isWord(masked[from - 1])) from--;
  while (to < masked.length && isWord(masked[to])) to++;
  if (from === to) return null;
  const parts = [];
  let at = from;
  for (const piece of masked.slice(from, to).split('.')) { parts.push({ name: piece, from: at, to: at + piece.length }); at += piece.length + 1; }
  const part = parts.findIndex(item => offset >= item.from && offset <= item.to);
  if (part < 0 || !parts[part].name) return null;
  return { full: masked.slice(from, to), from, to, parts, part };
}

const portOf = (row, name) => row?.inputs?.find(item => item.name === name) ? { ...row.inputs.find(item => item.name === name), direction: 'input' }
  : row?.outputs?.find(item => item.name === name) ? { ...row.outputs.find(item => item.name === name), direction: 'output' } : null;

// What the name at `offset` refers to. `classes` maps a class path to its catalog row.
// Returns { kind, range: [from, to], ... } or null. `local` is a declaration in this file; `row` is a library class.
// `use Geometry.Hardware.*;` and `use Geometry.Hardware.HoleWizard;` lines at the top of a file: a module may then name its class by its short name.
export function importsOf(text) {
  const uses = { exact: new Map(), wildcard: [] };
  for (const match of maskSource(text).matchAll(/^\s*use\s+([\w.]+?)(\.\*)?\s*;/gm)) {
    if (match[2]) uses.wildcard.push(match[1]); else uses.exact.set(match[1].split('.').pop(), match[1]);
  }
  return uses;
}

// The class catalog seen through a file's imports: a short name that an import brings in finds its class.
export function importedClasses(classes, text) {
  if (!classes || !/^\s*use\s/m.test(text)) return classes;
  const uses = importsOf(text);
  if (!uses.exact.size && !uses.wildcard.length) return classes;
  const find = name => {
    if (classes.has(name) || name.includes('.')) return name;
    if (uses.exact.has(name)) return uses.exact.get(name);
    return uses.wildcard.map(prefix => `${prefix}.${name}`).find(full => classes.has(full)) || name;
  };
  return { get: name => classes.get(find(name)), has: name => classes.has(find(name)), get size() { return classes.size; }, values: () => classes.values(), keys: () => classes.keys(), entries: () => classes.entries() };
}

export function resolveAt(text, offset, index, classes) {
  classes = importedClasses(classes, text);
  const hit = dottedAt(index.masked, offset);
  if (!hit) return null;
  const { parts, part, full } = hit;
  // a class path: the whole dotted name
  const classAt = (path, from, to) => classes.get(path) ? { kind: 'class', range: [from, to], row: classes.get(path), name: path } : null;
  if (classes.has(full)) return classAt(full, hit.from, hit.to);
  const first = index.instances.has(parts[0].name) ? parts[0].name : sectionId(parts[0].name), seg = parts[part];
  const decl = (map, name) => map.get(name);
  const local = (kind, symbol, range) => symbol && { kind, range, name: symbol.name, local: symbol, ...(symbol.className ? { className: symbol.className } : {}) };
  if (part === 0) {
    return local('instance', decl(index.instances, first), [seg.from, seg.to]) || local('let', decl(index.lets, first), [seg.from, seg.to])
      || local('parameter', decl(index.parameters, first), [seg.from, seg.to]) || local('value', decl(index.values, first), [seg.from, seg.to]);
  }
  if (first === 'inputs' && part === 1) return local('value', decl(index.values, seg.name), [seg.from, seg.to]);
  if (first === 'configuration' && part === 1) return local('parameter', decl(index.parameters, seg.name), [seg.from, seg.to]);
  // `steps.name` may also be a let (output Boolean less source steps.less;)
  if (first === 'algorithm' && part === 1 && !index.instances.has(seg.name)) return local('let', decl(index.lets, seg.name), [seg.from, seg.to]);
  const instanceIndex = first === 'algorithm' ? 1 : 0;
  if (part >= instanceIndex) {
    const owner = decl(index.instances, parts[instanceIndex]?.name);
    if (!owner) return null;
    if (part === instanceIndex) return local('instance', owner, [seg.from, seg.to]);
    if (part === instanceIndex + 1) {
      const row = classes.get(owner.className.split('<')[0]);
      return { kind: 'port', range: [seg.from, seg.to], name: seg.name, instance: owner, row, port: portOf(row, seg.name) };
    }
  }
  return null;
}

// What declaration the name at `offset` belongs to, as "kind:name": a declaration's own name is that declaration (so
// `output Solid top` is the output, not the module `top`), any other use is what it resolves to. null when it is no
// declared name. Two declarations of one kind and name (the branches of an `if`) count as one.
export function declarationAt(index, offset) {
  if (blockPorts(index).some(([from, to]) => offset >= from && offset <= to)) return null;   // `module X b { width = ...; }`: `width` is b's input, not a local
  if (index.mateLines?.some(line => line.words.some(([from, to]) => offset >= from && offset <= to))) return null;   // `on`, `top` of edge(top, front): words of a mate line, whatever else has that name
  const own = index.symbols.find(symbol => symbol.kind !== 'section' && symbol.kind !== 'class' && offset >= symbol.from && offset <= symbol.to);
  if (own) return `${own.kind}:${own.name}`;
  const hit = resolveAt('', offset, index, new Map());
  return hit?.local ? `${hit.kind}:${hit.local.name}` : null;
}

// The input names of a step's bracket form, `module X name(input: value, ...)`: only those at the first level, not the ones of a call inside a
// value. { ports: [[from, to, name]], after: where the text goes on }.
function bracketPorts(masked, start) {
  let at = start, depth = 0, label = true;   // label: just after ( or a comma of this step's own, where an input's name stands
  const ports = [];
  while (/\s/.test(masked[at] || '')) at++;
  if (masked[at] !== '(') return { ports, after: at };
  for (; at < masked.length; at++) {
    const mark = masked[at];
    if ('([{'.includes(mark)) depth++;
    else if (')]}'.includes(mark)) { if (--depth === 0) { at++; break; } }
    else if (depth === 1 && mark === ',') label = true;
    else if (depth === 1 && label && !/\s/.test(mark)) {
      const name = /^([A-Za-z_]\w*)\s*:/.exec(masked.slice(at, at + 200));
      if (name) ports.push([at, at + name[1].length, name[1]]);
      label = false;
    }
  }
  while (/\s/.test(masked[at] || '')) at++;
  return { ports, after: at };
}

// The input names written on the left in a module's block form, `module X b { width = inputs.w; }`: [[from, to]]. They are ports of
// that module, so renaming a parameter or let that happens to share the name must leave them alone.
function blockPorts(index) {
  if (index.blockPorts) return index.blockPorts;
  const found = [];
  for (const symbol of index.instances.values()) {
    const { ports, after: at } = bracketPorts(index.masked, symbol.to);
    found.push(...ports.map(([from, to]) => [from, to]));
    if (index.masked[at] !== '{') continue;
    let depth = 0, close = at;
    for (; close < index.masked.length; close++) { if (index.masked[close] === '{') depth++; else if (index.masked[close] === '}' && --depth === 0) break; }
    for (const match of index.masked.slice(at + 1, close).matchAll(/(^|[;{\s])([A-Za-z_]\w*)(?=\s*(?:\[[^\]]*\])?\s*=(?!=))/g)) {
      const from = at + 1 + match.index + match[1].length;
      found.push([from, from + match[2].length]);
    }
  }
  index.blockPorts = found;
  return found;
}

// The uses of the declaration at `offset`, and only those: [[from, to]].
export function usesOfDeclarationAt(index, offset) {
  const target = declarationAt(index, offset);
  if (!target) return [];
  const name = target.slice(target.indexOf(':') + 1);
  // where every parameter is an input, a value without a line of its own IS its parameter: renaming either renames both, or
  // `inputs.name` would point at a value that no longer exists
  const targets = new Set([target]);
  if ((target.startsWith('value:') || target.startsWith('parameter:')) && index.values.get(name)?.implied) {
    targets.add(`value:${name}`); targets.add(`parameter:${name}`);
  }
  return occurrencesOf(index.masked, name).filter(([from]) => targets.has(declarationAt(index, from)));
}

// Every use of a declared name: `name`, `steps.name`, `inputs.name`, `parameters.name`, never `other.name`.
export function occurrencesOf(masked, name) {
  const found = [], pattern = new RegExp(`(?<![\\w.])${name}\\b|(?<=\\b(?:steps|algorithm|inputs|parameters|configuration)\\.)${name}\\b`, 'g');
  let match;
  while ((match = pattern.exec(masked))) found.push([match.index, match.index + name.length]);
  return found;
}

// Warnings the editor can raise at once, from the library catalog: unknown classes, unknown inputs, duplicate names.
export function localDiagnostics(text, index, classes) {
  classes = importedClasses(classes, text);
  const found = unknownNames(index);   // needs no catalog, so it runs first
  if (!classes?.size) return found;
  for (const symbol of index.instances.values()) {
    const base = symbol.className.split('<')[0];
    if (!classes.has(base)) {
      found.push({ from: symbol.classFrom, to: symbol.classTo, severity: 'warning', message: `Unknown module class ${symbol.className}` });
    }
  }
  for (const symbol of index.duplicates.filter(item => item.kind === 'instance')) found.push({ from: symbol.from, to: symbol.to, severity: 'warning', message: `${symbol.name} is already declared in this file` });
  for (const line of index.mateLines) for (const part of line.parts) {
    if (!index.instances.has(part.name)) found.push({ from: part.from, to: part.to, severity: 'warning', message: `There is no part called ${part.name} in this file` });
  }
  const lines = index.masked.split('\n');
  lines.forEach((line, number) => {
    const match = /^(\s*)([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*=(?!=)/.exec(line);
    if (!match) return;
    const owner = index.instances.get(match[2]);
    const row = owner && classes.get(owner.className.split('<')[0]);
    if (!row || row.inputs.some(item => item.name === match[3])) return;
    // placeDx, placeDy, placeDz, placeAngle: any module that makes a solid takes them without declaring them (AS-014, placeBindings.js)
    const placing = isPlacePort(match[3]);
    if (placing && placeableRow(row)) return;
    const from = index.lineStarts[number] + match[1].length + match[2].length + 1;
    found.push({ from, to: from + match[3].length, severity: 'warning', message: placing
      ? `${match[2]}.${match[3]}: ${match[3]} places a part's solids, and ${row.name} has no Solid or List<Solid> output, so there is nothing to place`
      : `${row.name} has no input ${match[3]}. Inputs: ${row.inputs.map(item => item.name).join(', ') || 'none'}` });
  });
  // a required input that nothing sets: `name.input = ...;` anywhere, `module X name { input = ...; }` or `module X name(input: ...);`
  const assigned = new Map([...index.instances.keys()].map(name => [name, new Set()]));
  for (const match of index.masked.matchAll(/(?:^|[;{}\s])([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*=(?!=)/g)) assigned.get(match[1])?.add(match[2]);
  for (const symbol of index.instances.values()) {
    const { ports, after: at } = bracketPorts(index.masked, symbol.to);
    for (const port of ports) assigned.get(symbol.name)?.add(port[2]);
    if (index.masked[at] !== '{') continue;
    let depth = 0, close = at;
    for (; close < index.masked.length; close++) { if (index.masked[close] === '{') depth++; else if (index.masked[close] === '}' && --depth === 0) break; }
    for (const match of index.masked.slice(at + 1, close).matchAll(/(?:^|[;{\s])([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*=(?!=)/g)) assigned.get(symbol.name)?.add(match[1]);
  }
  for (const symbol of index.instances.values()) {
    if (symbol.mateLine) continue;      // a mate line gives its joint everything it needs
    const row = classes.get(symbol.className.split('<')[0]);
    // `required unless solids` (a joint given several bodies): the other input set is enough
    const missing = row ? row.inputs.filter(item => item.required && !assigned.get(symbol.name).has(item.name) && !(item.unless && assigned.get(symbol.name).has(item.unless))) : [];
    if (missing.length) found.push({ from: symbol.from, to: symbol.to, severity: 'warning', missing: missing.map(item => item.name), instance: symbol.name,
      message: `Required input${missing.length > 1 ? 's' : ''} not set on ${symbol.name}: ${missing.map(item => item.name).join(', ')}` });
  }
  return found;
}

// Where the caret sits: MT Table > steps > legs, for the breadcrumb.
export function breadcrumbAt(index, offset) {
  const line = Math.max(0, index.lineStarts.findLastIndex(start => start <= offset));
  const trail = [];
  const klass = index.symbols.find(item => item.kind === 'class');
  if (klass) trail.push({ label: klass.name, kind: 'class', from: klass.from });
  const section = [...index.sections].reverse().find(item => item.line <= line);
  if (section) trail.push({ label: section.name, kind: 'section', from: section.from });
  const here = index.symbols.find(item => item.line === line && item.kind !== 'section' && item.kind !== 'class');
  const lineText = index.masked.split('\n')[line] || '';
  const owner = here || (/^\s*([A-Za-z_]\w*)\./.exec(lineText) && index.instances.get(/^\s*([A-Za-z_]\w*)\./.exec(lineText)[1]));
  if (owner) trail.push({ label: owner.name, kind: owner.kind, from: owner.from });
  return trail;
}

// Reindent by brace depth: two spaces per level, a closing brace dedents its own line.
// Two spaces per level. With `indentBindings` (the default) a module's `name.port = value;` lines sit one level deeper than its `module` line, so a long block reads
// as module, then what it is given, instead of one flat list.
export function formatSource(text, { indentBindings = true, alignEquals = true, spaceBlocks = false } = {}) {
  const masked = maskSource(text), lines = text.split('\n'), maskedLines = masked.split('\n');
  let depth = 0;
  const modules = new Set();
  const out = lines.map((line, number) => {
    const bare = line.trim(), code = maskedLines[number].trim();
    if (!bare) return '';
    const declared = /^module\s+[\w.<>, ]+?\s+([A-Za-z_]\w*)\s*;/.exec(code);
    if (declared) modules.add(declared[1]);
    const binding = indentBindings ? /^([A-Za-z_]\w*)\.\w+\s*=/.exec(code) : null;
    const nested = binding && modules.has(binding[1]) ? 1 : 0;
    const leading = (code.match(/^[}\])]+/) || [''])[0].length;
    const indent = '  '.repeat(Math.max(0, depth - leading + nested));
    for (const char of code) { if ('{(['.includes(char)) depth++; else if ('})]'.includes(char)) depth = Math.max(0, depth - 1); }
    return indent + bare;
  });
  const formatted = (alignEquals ? alignBindings(out, maskedLines) : out).join('\n');
  return spaceBlocks ? spaceTopLevelBlocks(formatted) : formatted;
}

// One blank line before each top-level block (descriptor, about, outputs, parameters, steps, knowledge, document ...), above the `//` comment
// that sits directly over it, so a comment stays attached to its block. A run of blank lines there becomes one; the first block follows the `MT Name {` line closely, and
// nothing inside a block is touched. Whitespace only, and doing it twice changes nothing.
const BLOCK_HEADS = new Set([...SECTIONS, ...Object.keys(OLD_SECTIONS), 'document']);
export function spaceTopLevelBlocks(text) {
  const lines = text.split('\n'), masked = maskSource(text).split('\n'), heads = [];
  let depth = 0;
  masked.forEach((line, number) => {
    const code = line.trim(), word = /^([A-Za-z]\w*)\b/.exec(code);
    if (line.startsWith('MT ')) depth = 0;   // a new class starts here (a view can hold several): count from nothing again
    if (depth === 1 && word && BLOCK_HEADS.has(word[1]) && code.includes('{')) heads.push(number);
    for (const char of code) { if ('{(['.includes(char)) depth++; else if ('})]'.includes(char)) depth = Math.max(0, depth - 1); }
  });
  for (const head of heads.reverse()) {
    let start = head;
    while (start > 0 && lines[start - 1].trim().startsWith('//')) start--;
    let above = start;
    while (above > 0 && lines[above - 1].trim() === '') above--;
    const afterHeader = above > 0 && /^MT\s/.test(lines[above - 1].trim());
    lines.splice(above, start - above, ...(afterHeader || above === 0 ? [] : ['']));
  }
  return lines.join('\n');
}

// In a run of one module's `name.port = value;` lines the `=` signs line up, so the values read as a column.
function alignBindings(lines, maskedLines) {
  const result = [...lines], pattern = /^(\s*)([A-Za-z_]\w*\.\w+)\s*=\s*([^;]*;(?:\s*\/\/.*)?)$/;
  const owner = line => pattern.exec(line)[2].split('.')[0];
  for (let start = 0; start < lines.length;) {
    const first = maskedLines[start] && pattern.exec(lines[start]);
    if (!first) { start++; continue; }
    let end = start + 1;
    while (end < lines.length) {
      const next = pattern.exec(lines[end]);
      if (!next || owner(lines[end]) !== owner(lines[start]) || next[1] !== first[1]) break;
      end++;
    }
    const width = Math.max(...lines.slice(start, end).map(line => pattern.exec(line)[2].length));
    for (let at = start; at < end; at++) {
      const match = pattern.exec(lines[at]);
      result[at] = match[1] + match[2].padEnd(width) + ' = ' + match[3];
    }
    start = end;
  }
  return result;
}

// Names used in an expression of the steps that nothing in the file declares: a typo, or a name from another file.
// Only expressions are read (right of `=`, `if` conditions, `for ... in` sequences, `append ... to` values), and only
// inside `steps`, so the words of descriptors, interfaces and documents are never mistaken for names.
const NOT_NAMES = new Set([...KEYWORDS, ...SECTIONS, ...SECTION_NAMES, ...NAMESPACES, ...CONSTANTS, 'each', 'to', 'then', 'and', 'or', 'not']);
export function unknownNames(index) {
  const algorithm = index.sections.find(section => section.id === 'algorithm');
  if (!algorithm) return [];
  const masked = index.masked, open = masked.indexOf('{', algorithm.to);
  if (open < 0) return [];
  let depth = 0, close = open;
  for (; close < masked.length; close++) { if (masked[close] === '{') depth++; else if (masked[close] === '}' && --depth === 0) break; }
  const known = new Set([index.instances, index.lets, index.parameters, index.values, index.outputs, index.loops].flatMap(map => [...map.keys()]));
  const body = masked.slice(open + 1, close), found = [], seen = new Set();
  const sized = namedSizes(body);
  const spans = [/(?<![=!<>])=(?!=)([^;{}]*)/g, /\bin\b([^{;]*)\{/g, /\bif\b([^{;]*)\{/g, /\bappend\b([^;]*?)\bto\b/g];
  for (const pattern of spans) {
    for (const match of body.matchAll(pattern)) {
      const start = open + 1 + match.index + match[0].indexOf(match[1], 1);
      for (const word of match[1].matchAll(/(?<![\w.])([A-Za-z_]\w*)(?!\s*[\w(.])/g)) {
        const name = word[1], from = start + word.index;
        if (seen.has(from) || known.has(name) || NOT_NAMES.has(name) || /^[A-Z]/.test(name)) continue;
        if (sized.some(list => from > open + list.from && from <= open + 1 + list.to && list.names.has(name))) continue;
        if (/\d\s*$/.test(masked.slice(Math.max(0, from - 24), from))) continue;   // a unit: 0.5 m, 90 deg
        seen.add(from);
        found.push({ from, to: from + name.length, severity: 'warning', message: `${name} is not declared in this file` });
      }
    }
  }
  return found.sort((a, b) => a.from - b.from);
}

// The lists of named sizes of the sketches in `body`, `plate.sizes = [width = 80 mm, half = width / 2]`: [{ from, to, names }]. Their names hold inside the list. A size may read a list, `a = radii[i]`.
function namedSizes(body) {
  return [...body.matchAll(/(?<!\w)sizes\s*=\s*\[((?:[^[\]]|\[[^[\]]*\])*)\]/g)].map(match => ({ from: match.index, to: match.index + match[0].length,
    names: new Set([...match[1].matchAll(/(?:^|,)\s*([A-Za-z_]\w*)\s*=(?!=)/g)].map(name => name[1])) })).filter(list => list.names.size);
}

const LENGTH_UNITS = new Set(Object.keys(LENGTH_FACTORS));
const RESERVED = new Set([...KEYWORDS, ...SECTIONS, ...NAMESPACES, ...CONSTANTS]);   // names the parser reads as the language itself

// Turn the selected length (`5 mm`) into a parameter: a `parameter` line in `parameters`, a `value` line in an older file's `methodSignature`, and `inputs.name` in its place.
// Returns { changes: [{ from, to?, insert }] } for the editor, or { problem } when the selection is not a plain length or the file has no such sections.
export function extractParameter(text, from, to, name) {
  const selected = text.slice(from, to).trim(), found = /^(-?\d+(?:\.\d+)?)\s*([a-z]+)$/.exec(selected);
  if (!found || !LENGTH_UNITS.has(found[2])) return { problem: 'Select a length such as 5 mm.' };
  if (!/^[A-Za-z_]\w*$/.test(name)) return { problem: 'A name starts with a letter and uses letters, digits and underscores.' };
  const index = indexSource(text), taken = [index.parameters, index.values, index.instances, index.lets, index.outputs, index.loops].some(map => map.has(name));
  if (taken) return { problem: `${name} is already in use here.` };
  if (RESERVED.has(name)) return { problem: `${name} is a word of the MT language; choose another name.` };
  const algorithm = index.sections.find(section => section.id === 'algorithm');
  if (!algorithm || from < algorithm.from) return { problem: 'Select a length inside the steps.' };
  const closeOf = section => {
    if (!section) return -1;
    const open = index.masked.indexOf('{', section.to);
    let depth = 0;
    for (let at = open; at >= 0 && at < index.masked.length; at++) { if (index.masked[at] === '{') depth++; else if (index.masked[at] === '}' && --depth === 0) return at; }
    return -1;
  };
  const signature = closeOf(index.sections.find(section => section.id === 'methodSignature')), configuration = closeOf(index.sections.find(section => section.id === 'configuration'));
  if (signature < 0 || configuration < 0) return { problem: 'The file needs an outputs and a parameters section to hold a parameter.' };
  const amount = Number(found[1]), unit = found[2], high = Math.abs(amount) * 10 || 1, low = amount < 0 ? -high : 0;
  // before the closing brace: on a line of its own the new line goes above it; a section written on one line (`parameters { }`) gets
  // it just before the brace, or it would land above the section's first line, outside the section
  const before = (close, line) => {
    const start = text.lastIndexOf('\n', close - 1) + 1;
    return text.slice(start, close).trim() === '' ? { from: start, insert: `    ${line}\n` } : { from: close, insert: `\n    ${line}\n  ` };
  };
  const adds = [
    ...(everyParameterIsAnInput(index.masked) ? [] : [before(signature, `value Length ${name} source parameters.${name};`)]),
    before(configuration, `parameter Length ${name} domain [${low} ${unit},${high} ${unit}] default ${amount} ${unit};`),
  ];
  const changes = [...adds, { from, to, insert: `inputs.${name}` }].sort((a, b) => a.from - b.from);
  return { changes };
}
