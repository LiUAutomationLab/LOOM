import { EditorView, ViewPlugin } from '@codemirror/view';
import { foldEffect } from '@codemirror/language';
import { highlightMt } from './mtHighlight.js';

// Finding your way in a long MT file, as in VS Code: the blocks you are inside stay pinned at the top while you scroll
// (sticky scroll), and very long strings (a naturalLanguage summary of 2,000 characters) open folded to their start.

// The `{ … }` blocks of a masked text (strings and comments blanked, as indexSource makes it) that span more than one
// line: [{ openLine, closeLine, from }], lines 1-based, outer blocks before the blocks inside them.
export function blockScopes(masked) {
  const scopes = [], open = [];
  let line = 1;
  for (let at = 0; at < masked.length; at++) {
    const char = masked[at];
    if (char === '\n') line++;
    else if (char === '{') open.push({ openLine: line, from: at });
    else if (char === '}' && open.length) {
      const scope = open.pop();
      if (line > scope.openLine) scopes.push({ ...scope, closeLine: line });
    }
  }
  return scopes.sort((a, b) => a.from - b.from);
}

// The headers to pin when `line` is the first one showing: each block that opened above it and is still open, outermost
// first, one per opening line, at most `limit` (the innermost are kept).
export function stickyAt(scopes, line, limit = 5) {
  const seen = new Set(), found = [];
  for (const scope of scopes) {
    if (scope.openLine >= line || scope.closeLine < line || seen.has(scope.openLine)) continue;
    seen.add(scope.openLine); found.push(scope);
  }
  return found.slice(-limit);
}

// The header rows depend on how many there are (each row covers a line), so settle: pin, look again below the pins.
export function settleSticky(scopes, lineAtOffset, limit = 5) {
  let headers = stickyAt(scopes, lineAtOffset(0), limit);
  for (let round = 0; round < 4; round++) {
    const next = stickyAt(scopes, lineAtOffset(headers.length), limit);
    if (next.length === headers.length && next.every((row, at) => row === headers[at])) break;
    headers = next;
  }
  return headers;
}

function codeRow(text) {
  const code = document.createElement('span');
  code.className = 'cm-mt-sticky-code';
  for (const [piece, cls] of highlightMt(text)[0] || []) {
    const span = document.createElement('span');
    if (cls) span.className = cls;
    span.textContent = piece;
    code.appendChild(span);
  }
  return code;
}

// `indexOf(state)` gives the symbol index the rest of the editor keeps (its `masked` text has strings and comments blanked).
export const stickyHeaders = indexOf => ViewPlugin.fromClass(class {
  constructor(view) {
    this.view = view;
    this.box = document.createElement('div');
    this.box.className = 'cm-mt-sticky';
    this.box.setAttribute('aria-hidden', 'true');
    this.box.addEventListener('mousedown', event => {
      const row = event.target.closest('[data-line]');
      if (!row) return;
      event.preventDefault();
      const line = view.state.doc.line(Number(row.dataset.line));
      view.dispatch({ selection: { anchor: line.from + (line.text.length - line.text.trimStart().length) }, effects: EditorView.scrollIntoView(line.from, { y: 'start' }) });
      view.focus();
    });
    view.dom.appendChild(this.box);
    this.onScroll = () => this.schedule();
    view.scrollDOM.addEventListener('scroll', this.onScroll, { passive: true });
    this.scopes = this.read(view.state);
    this.shown = ''; this.height = 0;
    this.schedule();
  }
  read(state) { try { return blockScopes(indexOf(state).masked); } catch { return []; } }
  update(update) {
    if (update.docChanged) this.scopes = this.read(update.state);
    if (update.docChanged || update.geometryChanged || update.viewportChanged) this.schedule();
  }
  // CodeMirror allows layout reads only in a measure's read phase and DOM changes only in its write phase
  schedule() { this.view.requestMeasure({ key: this, read: view => this.measure(view), write: measured => this.draw(measured) }); }
  measure(view) {
    const doc = view.state.doc, scroller = view.scrollDOM, top = scroller.scrollTop, lineHeight = view.defaultLineHeight;
    const lineAtOffset = rows => doc.lineAt(view.lineBlockAtHeight(top + rows * lineHeight + 1).from).number;
    const gutters = view.dom.querySelector('.cm-gutters'), numbers = view.dom.querySelector('.cm-lineNumbers'), line = view.dom.querySelector('.cm-line');
    return { headers: top > 0 ? settleSticky(this.scopes, lineAtOffset) : [], width: scroller.clientWidth, scrollLeft: scroller.scrollLeft,
      gutterWidth: gutters ? gutters.offsetWidth : 0, numbersWidth: numbers ? numbers.offsetWidth : 0,
      indent: (parseFloat(getComputedStyle(view.contentDOM).paddingLeft) || 0) + (line ? parseFloat(getComputedStyle(line).paddingLeft) || 0 : 0) };
  }
  draw({ headers, width, scrollLeft, gutterWidth, numbersWidth, indent }) {
    const doc = this.view.state.doc;
    const key = headers.map(row => row.openLine).join(',') + `|${gutterWidth}|${indent}|${doc.length}`;
    this.box.style.left = '0px';
    this.box.style.width = `${width}px`;
    this.box.style.setProperty('--sticky-gutter', `${gutterWidth}px`);
    this.box.style.setProperty('--sticky-numbers', `${numbersWidth}px`);
    this.box.style.setProperty('--sticky-scroll', `${-scrollLeft}px`);
    this.box.hidden = !headers.length;
    this.height = headers.length * this.view.defaultLineHeight;
    if (key === this.shown) return;
    this.shown = key;
    this.box.replaceChildren(...headers.map(scope => {
      const row = document.createElement('div'), number = document.createElement('span'), lane = document.createElement('span');
      row.className = 'cm-mt-sticky-row'; row.dataset.line = String(scope.openLine);
      row.title = `Line ${scope.openLine}: go to the start of this block`;
      number.className = 'cm-mt-sticky-number'; number.textContent = String(scope.openLine);
      lane.className = 'cm-mt-sticky-lane';
      const code = codeRow(doc.line(scope.openLine).text);
      code.style.paddingLeft = `${indent}px`;
      lane.appendChild(code);
      row.append(number, lane);
      return row;
    }));
  }
  destroy() { this.view.scrollDOM.removeEventListener('scroll', this.onScroll); this.box.remove(); }
}, {
  // the pins cover the top of the editor: scrolling a line into view (go to definition, search, the caret) keeps it below them
  provide: plugin => EditorView.scrollMargins.of(view => { const pins = view.plugin(plugin); return pins?.height ? { top: pins.height } : null; }),
});

// Long strings fold to their first `keep` characters on open; the … placeholder unfolds them. [{ from, to }]
export function longStringFolds(state, { longer = 160, keep = 100 } = {}) {
  const ranges = [], text = state.doc.toString();
  const pattern = /"(?:[^"\\\n]|\\.)*"/g;
  for (const match of text.matchAll(pattern)) {
    if (match[0].length <= longer) continue;
    // never fold inside a comment
    const lineStart = text.lastIndexOf('\n', match.index) + 1, before = text.slice(lineStart, match.index);
    if (before.includes('//')) continue;
    let cut = match.index + 1 + keep;
    const space = text.lastIndexOf(' ', cut);
    if (space > match.index + keep / 2) cut = space;   // end the visible part on a word
    ranges.push({ from: cut, to: match.index + match[0].length - 1 });
  }
  return ranges;
}

export const foldLongStrings = (view, options) => {
  const effects = longStringFolds(view.state, options).map(range => foldEffect.of(range));
  if (effects.length) view.dispatch({ effects });
  return effects.length;
};

// The outline of a file: its sections, and in each the declarations a person looks for (parameters, values, outputs,
// modules, lets). Long sections are organised by their comment headings (`// ---- camera plateau: ...`): a full-line
// comment that starts a run of comments opens a group, and the declarations after it sit inside it.
//   [{ kind: 'section', name, from, line, children: [item | { kind: 'heading', name, strong, from, line, children: [item] }] }]
const OUTLINED = new Set(['parameter', 'value', 'output', 'instance', 'let']);
export function outlineOf(text, index) {
  const lines = String(text ?? '').split('\n'), sections = index.sections;
  const outline = sections.map((section, at) => ({ kind: 'section', name: section.name, from: section.from, line: section.line,
    end: at + 1 < sections.length ? sections[at + 1].line : lines.length, children: [] }));
  const sectionAt = line => { for (let at = outline.length - 1; at >= 0; at--) if (outline[at].line <= line) return outline[at]; return null; };
  const entries = [];
  lines.forEach((line, number) => {
    const comment = /^\s*\/\/\s*(.*)$/.exec(line);
    if (!comment || /^\s*\/\//.test(lines[number - 1] || '')) return;
    const words = comment[1].replace(/^[-=*#\s]+/, '').replace(/[-=*#\s]+$/, '').trim();
    if (!words) return;
    const section = sectionAt(number);
    if (!section || number === section.line) return;
    entries.push({ kind: 'heading', name: words.length > 64 ? words.slice(0, 63).trimEnd() + '…' : words, strong: /^\s*\/\/\s*[-=*#]{2,}/.test(line),
      from: index.lineStarts[number] + line.indexOf('//'), line: number, children: [] });
  });
  for (const symbol of index.symbols) if (OUTLINED.has(symbol.kind)) entries.push({ kind: symbol.kind, name: symbol.name, detail: symbol.className ? symbol.className.split('.').pop() : '', from: symbol.from, line: symbol.line });
  entries.sort((a, b) => a.from - b.from);
  let heading = null, owner = null;
  for (const entry of entries) {
    const section = sectionAt(entry.line);
    if (!section) continue;
    if (section !== owner) { owner = section; heading = null; }
    if (entry.kind === 'heading') { heading = entry; section.children.push(entry); }
    else (heading || section).children.push(entry);
  }
  // a heading with nothing under it (a remark between two statements) is not a group
  for (const section of outline) section.children = section.children.filter(child => child.kind !== 'heading' || child.children.length);
  return outline;
}
