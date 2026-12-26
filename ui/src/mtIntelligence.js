import { Decoration, EditorView, ViewPlugin, WidgetType, hoverTooltip, keymap, showPanel } from '@codemirror/view';
import { EditorSelection, StateEffect, StateField } from '@codemirror/state';
import { snippet } from '@codemirror/autocomplete';
import { extractParameter, formatSource, importedClasses, indexSource, occurrencesOf, resolveAt, usesOfDeclarationAt } from './mtSymbols.js';
import { CONSTANTS, KEYWORDS, NAMESPACES, SECTIONS } from './mtLanguage.js';
import { MATE_WORDS } from './mtLexicon.js';
import { sectionId } from './mtWords.js';
import { semanticHighlights } from './mtSemanticsView.js';
import { defaultHints, valueHints } from './mtValuesView.js';
import { fixedHint } from './fixedHint.js';
import { partsPortHint } from './assemblyPartsPortHint.js';
import { mateCompletions } from './mtMateLines.js';
import { getValues } from './settings.js';
import { buildStatus, codeHoverLink } from './mtBuildStatusView.js';
import { stickyHeaders } from './mtNavigation.js';
import { mtPeek } from './mtPeek.js';
import { isPlacePort } from './placeBindings.js';

// What makes the editor feel like VS Code with a language server: it knows what every name refers to.
//   Ctrl+click / F12  go to definition        F2  rename          Ctrl+Shift+O  go to symbol        Shift+Alt+F  format
//   hover  what a name is                     completion that follows `instance.` and `inputs.`
//   Alt+F12  peek the definition in a box under the line (mtPeek.js)     Ctrl+F2  a cursor on every use of the name     Ctrl+.  apply the fix at the caret
// `getContext()` supplies { classes: Map<class, catalog row>, openFile(path) }.

const indexField = StateField.define({
  create: state => { const text = state.doc.toString(); return { text, index: indexSource(text) }; },
  update: (value, tr) => { if (!tr.docChanged) return value; const text = tr.state.doc.toString(); return { text, index: indexSource(text) }; },
});

// A thin header above three or more modules in a row that are the same tool ("Hole at points x4"): visual only, never part of the text.
class GroupHeader extends WidgetType {
  constructor(label) { super(); this.label = label; }
  eq(other) { return other.label === this.label; }
  toDOM() { const dom = document.createElement('div'); dom.className = 'cm-mt-group'; dom.textContent = this.label; return dom; }
  ignoreEvent() { return true; }
}
export function groupRuns(index, minimum = 3) {
  const rows = [...index.instances.values()].filter(row => !row.mateLine).sort((a, b) => a.line - b.line), runs = [];
  for (let at = 0; at < rows.length;) {
    let end = at + 1;
    while (end < rows.length && rows[end].className === rows[at].className) end++;
    if (end - at >= minimum) runs.push({ line: rows[at].line, count: end - at, className: rows[at].className });
    at = end;
  }
  return runs;
}
const groupHeaders = StateField.define({
  create: state => buildGroups(state),
  update: (value, tr) => (tr.docChanged ? buildGroups(tr.state) : value),
  provide: field => EditorView.decorations.from(field),
});
function buildGroups(state) {
  if (getValues()['appearance.codeGroups'] === false) return Decoration.none;
  const { index } = state.field(indexField), widgets = [];
  for (const run of groupRuns(index)) {
    if (run.line >= state.doc.lines) continue;
    const words = run.className.split('<')[0].split('.').pop().replace(/([a-z])([A-Z])/g, '$1 $2');
    widgets.push(Decoration.widget({ widget: new GroupHeader(`${words} ×${run.count}`), block: true, side: -1 }).range(state.doc.line(run.line + 1).from));
  }
  return Decoration.set(widgets, true);
}

// A faint line above each module that starts a block of two or more lines (the module and its `name.port = value` lines), so
// the eye can jump from one module to the next. Display only, never part of the text. No line under a section or body opening,
// none where a "Tool ×4" group header already draws one, and none between modules that are one line each (a run of
// one-line modules would turn into stripes).
// `rawLine(n)` gives line n's own text (comments included; the index's masked text has them blanked), so the line can go above the
// comments that sit right on top of a module and belong to it.
export function moduleSeparatorLines(index, lines, rawLine = () => '') {
  const masked = index.masked.split('\n');
  const starts = [...index.instances.values()].map(row => row.line).sort((a, b) => a - b);
  const sections = new Set(index.sections.map(row => row.line));
  const grouped = new Set(groupRuns(index).map(run => run.line));
  const blank = line => !String(masked[line] ?? '').trim() || /^\s*}\s*;?\s*$/.test(masked[line] ?? '');
  const blockSize = (at, next) => {   // non-blank lines from a module to the next module (or section)
    let size = 0;
    for (let line = at; line < next && line < lines; line++) { if (line > at && sections.has(line)) break; if (!blank(line)) size++; }
    return size;
  };
  const sizes = starts.map((line, i) => blockSize(line, starts[i + 1] ?? lines));
  const marked = [];
  starts.forEach((line, i) => {
    let before = line - 1;
    while (before >= 0 && (!String(masked[before]).trim() || /^\s*\/\//.test(rawLine(before)))) before--;   // past blank and comment lines
    if (before < 0 || /\{\s*$/.test(masked[before]) || grouped.has(line)) return;
    const previous = i > 0 && starts[i - 1] < line ? sizes[i - 1] : 0;
    if (!(sizes[i] >= 2 || previous >= 2)) return;
    let top = line;
    while (top - 1 > before && /^\s*\/\//.test(rawLine(top - 1))) top--;
    marked.push(top);
  });
  return marked;
}
const moduleSeparators = StateField.define({
  create: state => buildSeparators(state),
  update: (value, tr) => (tr.docChanged ? buildSeparators(tr.state) : value),
  provide: field => EditorView.decorations.from(field),
});
// The line starts where the text does (after its indentation), so it never crosses the indent guides on the left.
const separatorLine = indent => Decoration.line({ attributes: { class: 'cm-mt-module-start', style: `--mt-sep-indent:${indent}` } });
function buildSeparators(state) {
  if (getValues()['appearance.codeSeparators'] === false) return Decoration.none;
  const { index } = state.field(indexField);
  return Decoration.set(moduleSeparatorLines(index, state.doc.lines, n => (n >= 0 && n < state.doc.lines ? state.doc.line(n + 1).text : '')).filter(line => line < state.doc.lines)
    .map(line => { const row = state.doc.line(line + 1); return separatorLine(row.text.length - row.text.trimStart().length).range(row.from); }));
}

const resolveIn = (state, pos, classes) => { const { text, index } = state.field(indexField); return resolveAt(text, pos, index, classes); };

function jumpTo(view, from, to = from) {
  view.dispatch({ selection: { anchor: from, head: to }, effects: EditorView.scrollIntoView(from, { y: 'center' }) });
  view.focus();
}

export function goToDefinition(view, pos, getContext) {
  const { classes, openFile } = getContext();
  const hit = resolveIn(view.state, pos, classes);
  if (!hit) return false;
  if (hit.local) { jumpTo(view, hit.local.from, hit.local.to); return true; }
  const path = hit.row?.source_path;
  if (path && openFile) { openFile(path); return true; }
  return false;
}

// ---- Ctrl+hover underline and Ctrl+click
const linkMark = Decoration.mark({ class: 'cm-mt-link' });
const definitionLinks = getContext => [
  ViewPlugin.fromClass(class {
    constructor() { this.decorations = Decoration.none; this.pos = null; this.ctrl = false; }
    update(update) { if (update.docChanged) this.decorations = this.decorations.map(update.changes); }   // Ctrl+V with Ctrl held: the underline moves with its text
    refresh(view) {
      let next = Decoration.none;
      if (this.ctrl && this.pos !== null) {
        const hit = resolveIn(view.state, this.pos, getContext().classes);
        if (hit && (hit.local || hit.row)) next = Decoration.set([linkMark.range(hit.range[0], hit.range[1])]);
      }
      this.decorations = next;
      view.dispatch({});   // redraw with the new decorations
    }
  }, {
    decorations: plugin => plugin.decorations,
    eventHandlers: {
      mousemove(event, view) { const pos = view.posAtCoords({ x: event.clientX, y: event.clientY }); const ctrl = event.ctrlKey || event.metaKey; if (pos !== this.pos || ctrl !== this.ctrl) { this.pos = pos; this.ctrl = ctrl; this.refresh(view); } },
      keydown(event, view) { if ((event.key === 'Control' || event.key === 'Meta') && !this.ctrl) { this.ctrl = true; this.refresh(view); } },
      keyup(event, view) { if ((event.key === 'Control' || event.key === 'Meta') && this.ctrl) { this.ctrl = false; this.refresh(view); } },
      mouseleave(event, view) { if (this.ctrl) { this.ctrl = false; this.refresh(view); } },
    },
  }),
  EditorView.domEventHandlers({
    mousedown(event, view) {
      if (!(event.ctrlKey || event.metaKey) || event.button !== 0) return false;
      const pos = view.posAtCoords({ x: event.clientX, y: event.clientY });
      if (pos === null || !goToDefinition(view, pos, getContext)) return false;
      event.preventDefault();
      return true;
    },
  }),
];

// ---- hover: what is this name?
function hoverContent(hit, state) {
  const dom = document.createElement('div'); dom.className = 'cm-mt-hover';
  const add = (tag, text, cls) => { const el = document.createElement(tag); el.textContent = text; if (cls) el.className = cls; dom.append(el); return el; };
  const ports = (label, items) => { if (items?.length) add('div', `${label}: ${items.map(item => `${item.name}${item.type ? ` (${item.type})` : ''}${item.required ? '*' : ''}`).join(', ')}`, 'cm-mt-hover-list'); };
  const { text, index } = state.field(indexField);
  const declaration = symbol => text.slice(index.lineStarts[symbol.line], (index.lineStarts[symbol.line + 1] ?? text.length + 1) - 1).trim();
  if (hit.kind === 'class') {
    add('strong', hit.row.class); if (hit.row.summary) add('p', hit.row.summary); ports('Inputs', hit.row.inputs); ports('Outputs', hit.row.outputs);
    add('div', 'Ctrl+click to open', 'cm-mt-hover-hint');
  } else if (hit.kind === 'instance') {
    add('strong', `${hit.local.name}: ${hit.local.className}`); add('code', declaration(hit.local));
    add('div', `Declared on line ${hit.local.line + 1}. Ctrl+click to go there`, 'cm-mt-hover-hint');
  } else if (hit.kind === 'port') {
    add('strong', `${hit.name}${hit.port?.type ? `: ${hit.port.type}` : ''}`);
    add('p', hit.port ? `${hit.port.direction} of ${hit.row.name} (${hit.instance.name})`
      : isPlacePort(hit.name) ? `Where ${hit.instance.name} is placed (AS-014): after it is built its solids turn by placeAngle about the vertical axis through the origin, then move by placeDx, placeDy, placeDz. Absent is 0.`
      : `${hit.row?.name || hit.instance.className} has no port ${hit.name}`);
    if (hit.row) add('div', 'Ctrl+click to open the class', 'cm-mt-hover-hint');
  } else if (hit.local) {
    add('strong', `${hit.kind} ${hit.local.name}`); add('code', declaration(hit.local));
    add('div', `Declared on line ${hit.local.line + 1}. Ctrl+click to go there`, 'cm-mt-hover-hint');
  }
  return dom;
}

const hover = getContext => hoverTooltip((view, pos) => {
  const hit = resolveIn(view.state, pos, getContext().classes);
  if (!hit) return null;
  // an instance resolves to its declaration; also carry its class row for the summary
  if (hit.kind === 'instance') hit.row = importedClasses(getContext().classes, view.state.doc.toString()).get(hit.local.className.split('<')[0]);
  return { pos: hit.range[0], end: hit.range[1], above: true, create: () => ({ dom: hoverContent(hit, view.state) }) };
}, { hoverTime: 250 });

// ---- highlight every use of the name under the caret
const occurrenceMark = Decoration.mark({ class: 'cm-mt-occurrence' });
const occurrences = ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.selectionSet || update.docChanged) this.decorations = this.build(update.view); }
  build(view) {
    const selection = view.state.selection.main;
    if (!selection.empty) return Decoration.none;
    const { text, index } = view.state.field(indexField);
    const around = /[A-Za-z_]\w*/g;
    let name = null, match;
    while ((match = around.exec(text.slice(Math.max(0, selection.head - 64), selection.head + 64)))) {
      const start = Math.max(0, selection.head - 64) + match.index;
      if (selection.head >= start && selection.head <= start + match[0].length) { name = match[0]; break; }
    }
    if (!name || ![index.instances, index.lets, index.parameters, index.values, index.outputs].some(map => map.has(name))) return Decoration.none;
    return Decoration.set(usesOfDeclarationAt(index, selection.head).map(([from, to]) => occurrenceMark.range(from, to)));   // the same declaration, not every same name
  }
}, { decorations: plugin => plugin.decorations });

// ---- a small panel for rename and go-to-symbol, shown above the editor like VS Code's input box
const openPanel = StateEffect.define(), closePanel = StateEffect.define();
const panelField = StateField.define({
  create: () => null,
  update(value, tr) { for (const effect of tr.effects) { if (effect.is(openPanel)) return effect.value; if (effect.is(closePanel)) return null; } return value; },
  provide: field => showPanel.from(field, config => (config ? view => buildPanel(view, config) : null)),
});

function buildPanel(view, config) {
  const dom = document.createElement('div'); dom.className = 'cm-mt-panel';
  const label = document.createElement('label'); label.textContent = config.title;
  const input = document.createElement('input'); input.type = 'text'; input.value = config.initial || ''; input.placeholder = config.placeholder || ''; input.spellcheck = false;
  const list = document.createElement('ul'), note = document.createElement('div'); note.className = 'cm-mt-panel-note';
  let active = 0, items = [];
  const close = () => { view.dispatch({ effects: closePanel.of(null) }); view.focus(); };
  const render = () => {
    items = config.items ? config.items(input.value) : [];
    active = Math.min(active, Math.max(0, items.length - 1));
    list.replaceChildren(...items.map((item, i) => { const li = document.createElement('li'); li.className = i === active ? 'active' : ''; li.textContent = item.label; const kind = document.createElement('span'); kind.textContent = item.detail || ''; li.append(kind);
      li.addEventListener('mousedown', event => { event.preventDefault(); config.pick(item); close(); }); return li; }));
  };
  input.addEventListener('input', () => { note.textContent = ''; render(); });
  input.addEventListener('keydown', event => {
    if (event.key === 'Escape') { event.preventDefault(); close(); }
    else if (event.key === 'ArrowDown' && items.length) { event.preventDefault(); active = (active + 1) % items.length; render(); }
    else if (event.key === 'ArrowUp' && items.length) { event.preventDefault(); active = (active - 1 + items.length) % items.length; render(); }
    else if (event.key === 'Enter') {
      event.preventDefault();
      if (config.items) { if (items[active]) { config.pick(items[active]); close(); } return; }
      const problem = config.submit(input.value.trim());
      if (problem) note.textContent = problem; else close();
    }
  });
  dom.append(label, input, note, list);
  render();
  return { dom, top: true, mount: () => { input.focus(); input.select(); } };
}

function renameAtCaret(view) {
  const { text, index } = view.state.field(indexField);
  const pos = view.state.selection.main.head;
  const word = /[A-Za-z_]\w*/g;
  let name = null, match;
  while ((match = word.exec(text))) if (pos >= match.index && pos <= match.index + match[0].length) { name = match[0]; break; }
  const maps = [index.instances, index.lets, index.parameters, index.values, index.outputs];
  const own = index.mateLines.find(line => !line.named && pos >= line.from && pos <= line.to);      // F2 on the word of a mate line names that line
  if (own) name = own.name;
  if (!name || !maps.some(map => map.has(name))) return false;
  // only what this name means here: renaming the module `top` leaves an output that is also called `top` alone
  const uses = own ? occurrencesOf(index.masked, own.name) : usesOfDeclarationAt(index, pos);
  if (!uses.length && !own) return false;
  const opened = view.state.doc;   // the places to rename were found in this text
  view.dispatch({ effects: openPanel.of({
    title: `Rename ${name} to`, initial: name,
    submit(next) {
      if (view.state.doc !== opened) return 'The text changed while this was open. Press F2 again.';   // the found places have moved
      if (!/^[A-Za-z_]\w*$/.test(next)) return 'A name starts with a letter and uses letters, digits and underscores.';
      if (next === name) return null;
      if (maps.some(map => map.has(next)) || KEYWORDS.includes(next) || SECTIONS.includes(next) || NAMESPACES.includes(next) || CONSTANTS.includes(next)) return `${next} is already in use here.`;
      const line = index.instances.get(name), unnamed = line?.mateLine && !line.named ? [{ from: line.end, insert: ` as ${next}` }] : [];      // a mate line without a name of its own gets one
      for (const row of index.mateLines) if (!row.named && row !== line && row.parts[0]?.name === name && line?.className && !line.mateLine && occurrencesOf(index.masked, row.name).length) unnamed.push({ from: row.end, insert: ` as ${row.name}` });   // the part gets a new name; a line something reads by name keeps its own
      view.dispatch({ changes: [...uses.map(([from, to]) => ({ from, to, insert: next })), ...unnamed].sort((a, b) => a.from - b.from), userEvent: 'input.rename' });
      return null;
    },
  }) });
  return true;
}

// Shift+F12: every use of the name under the caret, as a list (line and text); picking one jumps to it.
function findUses(view) {
  const { index, text } = view.state.field(indexField), pos = view.state.selection.main.head;
  const uses = usesOfDeclarationAt(index, pos);
  if (!uses.length) return false;
  const name = text.slice(uses[0][0], uses[0][1]);
  const rows = uses.map(([from, to]) => { const line = view.state.doc.lineAt(from); return { label: `${line.number}: ${line.text.trim()}`, from, to }; });
  view.dispatch({ effects: openPanel.of({
    title: `${rows.length} use${rows.length === 1 ? '' : 's'} of ${name}`, placeholder: 'Filter',
    items: query => rows.filter(row => row.label.toLowerCase().includes(query.toLowerCase())).slice(0, 12),
    pick: item => jumpTo(view, item.from, item.to),
  }) });
  return true;
}

// Ctrl+Alt+P: the selected length (`5 mm`) becomes a parameter that the module reads as `inputs.name`.
function extractToParameter(view) {
  const { from, to } = view.state.selection.main;
  if (from === to) return false;
  const opened = view.state.doc;   // the selection's place belongs to this text
  view.dispatch({ effects: openPanel.of({
    title: 'Extract to parameter named', initial: 'size',
    submit(name) {
      if (view.state.doc !== opened) return 'The text changed while this was open. Select the length again.';
      const result = extractParameter(view.state.doc.toString(), from, to, name);
      if (result.problem) return result.problem;
      view.dispatch({ changes: result.changes, userEvent: 'input.extract' });
      return null;
    },
  }) });
  return true;
}

function symbolPicker(view) {
  // Asking again while the picker is open closes it (the Symbols button and Ctrl+Shift+O both toggle, like the Outline button).
  if (view.state.field(panelField, false)?.title === 'Go to symbol') { view.dispatch({ effects: closePanel.of(null) }); view.focus(); return true; }
  const { index } = view.state.field(indexField);
  const all = index.symbols.map(symbol => ({ label: symbol.name, detail: symbol.kind === 'instance' ? `${symbol.className.split('.').pop()} · line ${symbol.line + 1}` : `${symbol.kind} · line ${symbol.line + 1}`, from: symbol.from, to: symbol.to }));
  view.dispatch({ effects: openPanel.of({
    title: 'Go to symbol', placeholder: 'Type a name',
    items: query => all.filter(item => item.label.toLowerCase().includes(query.toLowerCase())).slice(0, 12),
    pick: item => jumpTo(view, item.from, item.to),
  }) });
  return true;
}

function formatDocument(view) {
  const text = view.state.doc.toString(), next = formatSource(text, { indentBindings: getValues()['appearance.codeIndent'] !== false, alignEquals: getValues()['appearance.codeAlign'] !== false, spaceBlocks: getValues()['appearance.codeSpacing'] !== false });
  if (next === text) return true;
  const line = view.state.doc.lineAt(view.state.selection.main.head).number;
  view.dispatch({ changes: { from: 0, to: text.length, insert: next }, userEvent: 'input.format' });
  const target = view.state.doc.line(Math.min(line, view.state.doc.lines));
  view.dispatch({ selection: { anchor: target.to } });
  return true;
}

// The text a picked class turns into, as a snippet: `Class name;` then `name.input = ;` for each required input.
// The name starts as the class's short name in camelCase, numbered if that is taken; typing it renames every mention.
export function scaffoldFor(row, index) {
  const taken = new Set([index.instances, index.lets, index.parameters, index.values, index.outputs].flatMap(map => [...map.keys()]));
  const stem = row.name.split('<')[0].replace(/^./, char => char.toLowerCase());
  let name = stem, number = 2;
  while (taken.has(name)) name = `${stem}_${number++}`;   // block_2: the number apart (the one separator an MT name may have)
  const needed = row.inputs.filter(input => input.required);
  const open = '${', close = '}';   // snippet field markers, kept apart so the template strings below stay readable
  const field = (at, text) => `${open}${at}${text ? ':' + text : ''}${close}`;
  const lines = [`${row.class}${row.generic ? `<${field(2, 'Type')}>` : ''} ${field(1, name)};`];
  needed.forEach((input, at) => lines.push(`${field(1, name)}.${input.name} = ${field(at + 3, input.type)};`));   // every mention carries the default, or it would start empty
  return lines.join('\n');
}

// ---- completion that follows what you typed
export function intelligentCompletions(getContext) {
  return context => {
    const word = context.matchBefore(/[\w.<>]*/);
    if (!word || (word.from === word.to && !context.explicit)) return null;
    const { classes } = getContext();
    const { index } = context.state.field(indexField);
    const line = context.state.doc.lineAt(context.pos), before = line.text.slice(0, context.pos - line.from);
    const classOptions = [...classes.values()].map(row => ({ label: row.class, type: 'class', detail: row.name === row.class ? '' : row.name, info: row.summary || undefined }));
    // after `module`, picking a class writes the whole call: a free name, then one line per required input, as tab stops
    if (/\bmodule\s+[\w.<>]*$/.test(before)) {
      const scaffolded = [...classes.values()].map(row => {
        const needed = row.inputs.filter(input => input.required);
        return { label: row.class, type: 'class', detail: [row.name === row.class ? '' : row.name, needed.length ? `${needed.length} required` : ''].filter(Boolean).join(' · '),
          info: [row.summary, needed.length ? `Required: ${needed.map(input => input.name).join(', ')}` : ''].filter(Boolean).join('\n') || undefined,
          apply: (view, completion, from, to) => snippet(scaffoldFor(row, view.state.field(indexField).index))(view, completion, from, to) };
      });
      return { from: word.from, options: scaffolded, validFor: /^[\w.<>]*$/ };
    }
    const mate = mateCompletions(before, [...index.instances.values()].filter(row => !row.mateLine && !/^Geometry\.(?:Points|Sketches)\./.test(row.className)).map(row => row.name));
    if (mate?.options.length) return { from: context.pos - mate.typed.length, options: mate.options, validFor: /^\w*$/ };
    const dot = /([A-Za-z_]\w*)\.(\w*)$/.exec(before);
    if (dot) {
      const owner = dot[1], from = context.pos - dot[2].length, names = (map, type) => [...map.values()].map(symbol => ({ label: symbol.name, type, detail: symbol.kind }));
      if (owner === 'inputs') return { from, options: names(index.values, 'property'), validFor: /^\w*$/ };
      if (sectionId(owner) === 'configuration') return { from, options: names(index.parameters, 'property'), validFor: /^\w*$/ };
      if (sectionId(owner) === 'algorithm' && !index.instances.has(owner)) return { from, options: names(index.instances, 'variable'), validFor: /^\w*$/ };
      const instance = index.instances.get(owner), row = instance && importedClasses(classes, context.state.doc.toString()).get(instance.className.split('<')[0]);
      if (!row) return null;
      const assigning = /^\s*[A-Za-z_]\w*\.\w*$/.test(before);   // the left of an assignment sets an input; elsewhere you read an output
      const options = (assigning ? row.inputs : [...row.outputs, ...row.inputs]).map(port => ({ label: port.name, type: 'property', detail: port.type,
        info: assigning ? (port.required ? 'Required input' : 'Input') : undefined, apply: assigning ? `${port.name} = ` : undefined }));
      return { from, options, validFor: /^\w*$/ };
    }
    const locals = map => [...map.values()].map(symbol => ({ label: symbol.name, type: 'variable', detail: symbol.kind, boost: 2 }));
    return { from: word.from, validFor: /^[\w.<>]*$/, options: [...locals(index.instances), ...locals(index.lets),
      ...NAMESPACES.map(label => ({ label, type: 'namespace', boost: 1 })),
      ...[...KEYWORDS, ...MATE_WORDS].map(label => ({ label, type: 'keyword' })), ...SECTIONS.map(label => ({ label, type: 'keyword', boost: -1 })), ...classOptions.map(item => ({ ...item, boost: -2 }))] };
  };
}

export const symbolIndex = view => view.state.field(indexField).index;
export const openSymbolPicker = symbolPicker, renameSymbol = renameAtCaret, formatMt = formatDocument, findAllUses = findUses, extractParameterInEditor = extractToParameter;

// Ctrl+F2 (VS Code's Change All Occurrences): a cursor on every use of the name under the caret, and only that declaration's uses,
// so typing renames them together while `other.name` and a different `name` elsewhere stay as they are.
export function selectAllUses(view) {
  const { index } = view.state.field(indexField), head = view.state.selection.main.head;
  const uses = usesOfDeclarationAt(index, head);
  if (!uses.length) return false;
  const here = Math.max(0, uses.findIndex(([from, to]) => head >= from && head <= to));
  view.dispatch({ selection: EditorSelection.create(uses.map(([from, to]) => EditorSelection.range(from, to)), here), scrollIntoView: true });
  return true;
}

export function mtIntelligence(getContext) {
  return [indexField, groupHeaders, moduleSeparators, panelField, semanticHighlights(state => state.field(indexField).index), valueHints(state => state.field(indexField).index), fixedHint(state => state.field(indexField).index), partsPortHint, defaultHints(state => state.field(indexField).index, () => getContext().classes, () => getValues()['appearance.codeDefaults'] !== false), buildStatus(state => state.field(indexField).index), stickyHeaders(state => state.field(indexField).index), codeHoverLink(state => state.field(indexField).index), definitionLinks(getContext), hover(getContext), occurrences, mtPeek(state => state.field(indexField).index, getContext),
    keymap.of([
      { key: 'F12', run: view => goToDefinition(view, view.state.selection.main.head, getContext) },
      { key: 'F2', run: renameAtCaret },
      { key: 'Ctrl-F2', run: selectAllUses },
      { key: 'Mod-Shift-o', run: symbolPicker },
      { key: 'Shift-Alt-f', run: formatDocument },
      { key: 'Shift-F12', run: findUses },
      { key: 'Mod-Alt-p', run: extractToParameter },
    ])];
}
