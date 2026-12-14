import { RangeSetBuilder } from '@codemirror/state';
import { Decoration, ViewPlugin } from '@codemirror/view';

// VS Code-style helpers for the MT editor: vertical indent guides and coloured bracket pairs.
// The two rules are plain functions so they can be tested alone; the plugin at the bottom puts them on screen.

const INDENT = 2;   // MT is indented by two spaces

// The indent level of each line. A blank line takes the smaller level of the code around it, so a guide runs
// unbroken through blank lines, as it does in VS Code.
export function indentLevels(lines, unit = INDENT) {
  const raw = lines.map(text => (text.trim() ? Math.floor((text.length - text.trimStart().length) / unit) : null));
  const before = [], after = [];
  let last = 0;
  raw.forEach((level, index) => { if (level !== null) last = level; before[index] = last; });
  last = 0;
  for (let index = raw.length - 1; index >= 0; index--) { if (raw[index] !== null) last = raw[index]; after[index] = last; }
  return raw.map((level, index) => (level !== null ? level : Math.min(before[index], after[index])));
}

const OPEN = '([{', CLOSE = ')]}';

// Every bracket in the text with how deeply it is nested, skipping brackets inside "strings" and // comments.
// An opening and its closing bracket share a depth. A closing bracket with nothing open stays at depth 0.
export function bracketDepths(text) {
  const found = [], stack = [];
  let inString = false, inComment = false;
  for (let index = 0; index < text.length; index++) {
    const char = text[index];
    if (char === '\n') { inComment = false; if (inString) inString = false; continue; }
    if (inComment) continue;
    if (inString) { if (char === '\\') index++; else if (char === '"') inString = false; continue; }
    if (char === '"') { inString = true; continue; }
    if (char === '/' && text[index + 1] === '/') { inComment = true; continue; }
    if (OPEN.includes(char)) { found.push({ pos: index, depth: stack.length }); stack.push(char); }
    else if (CLOSE.includes(char)) { if (stack.length) stack.pop(); found.push({ pos: index, depth: stack.length }); }
  }
  return found;
}

const MAX_BRACKET_CHARS = 400000;   // a huge file skips bracket colours instead of slowing typing

function build(view) {
  const builder = new RangeSetBuilder();
  const doc = view.state.doc;
  const guides = [], marks = [];
  const lineTexts = [];
  for (let n = 1; n <= doc.lines; n++) lineTexts.push(doc.line(n).text);
  const levels = indentLevels(lineTexts);
  for (const { from, to } of view.visibleRanges) {
    for (let pos = from; pos <= to;) {
      const line = doc.lineAt(pos);
      const level = levels[line.number - 1];
      if (level > 0) guides.push({ from: line.from, value: Decoration.line({ attributes: { class: 'cm-indent-guides', style: `--ind:${level}` } }) });
      pos = line.to + 1;
    }
  }
  if (doc.length <= MAX_BRACKET_CHARS) {
    const visible = view.visibleRanges;
    for (const { pos, depth } of bracketDepths(doc.toString())) {
      if (visible.some(range => pos >= range.from && pos <= range.to)) marks.push({ from: pos, to: pos + 1, value: Decoration.mark({ class: `cm-bracket-${depth % 3}` }) });
    }
  }
  const all = [...guides.map(item => ({ ...item, to: item.from, kind: 0 })), ...marks.map(item => ({ ...item, kind: 1 }))];
  all.sort((a, b) => a.from - b.from || a.kind - b.kind);
  for (const item of all) builder.add(item.from, item.to, item.value);
  return builder.finish();
}

export const editorGuides = () => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = build(view); }
  update(update) { if (update.docChanged || update.viewportChanged) this.decorations = build(update.view); }
}, { decorations: instance => instance.decorations });
