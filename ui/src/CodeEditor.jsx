import React, { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import { Annotation, Compartment, EditorState } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, crosshairCursor, drawSelection, highlightActiveLine, highlightActiveLineGutter, keymap, lineNumbers, rectangularSelection } from '@codemirror/view';
import { defaultKeymap, indentWithTab } from '@codemirror/commands';
import { bracketMatching, codeFolding, foldGutter, foldKeymap, foldService, indentOnInput } from '@codemirror/language';
import { closeBrackets, closeBracketsKeymap, autocompletion, completionKeymap } from '@codemirror/autocomplete';
import { highlightSelectionMatches, search, searchKeymap } from '@codemirror/search';
import { forEachDiagnostic, lintGutter, lintKeymap, openLintPanel, setDiagnostics } from '@codemirror/lint';
import { diffGutter, setBaseline } from './diffGutter.js';
import { setBuildStatus } from './mtBuildStatus.js';
import { foldLongStrings } from './mtNavigation.js';
import { numberScrub, scrubHint, scrubbing } from './mtScrub.js';
import { mtLanguage } from './mtLanguage.js';
import { editorGuides } from './editorGuides.js';
import { mtMinimap } from './mtMinimap.js';
import { formatMt, intelligentCompletions, mtIntelligence, openSymbolPicker, renameSymbol } from './mtIntelligence.js';
import { refreshDefaults } from './mtValues.js';
import { useSetting } from './useSettings.js';
import { getValues, updateSetting } from './settings.js';

// The fold arrow in the gutter: a chevron that points down when the block is open and right when it is folded.
// CSS shows the open ones only while the pointer is over the gutter, as VS Code does; a folded block always shows.
function foldMarker(open) {
  const marker = document.createElement('span');
  marker.className = open ? 'cm-fold-chevron' : 'cm-fold-chevron folded';
  marker.title = open ? 'Fold' : 'Unfold';
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('width', '14'); svg.setAttribute('height', '14');
  svg.setAttribute('fill', 'none'); svg.setAttribute('stroke', 'currentColor'); svg.setAttribute('stroke-width', '2.2'); svg.setAttribute('stroke-linecap', 'round'); svg.setAttribute('stroke-linejoin', 'round');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'm6 9 6 6 6-6');
  svg.appendChild(path); marker.appendChild(svg);
  return marker;
}

const external = Annotation.define();   // marks a change that came from props, so it is not sent back as an edit

const theme = EditorView.theme({
  '&': { height: '100%', fontSize: 'var(--code-size)', backgroundColor: 'transparent', color: 'inherit' },
  '&.cm-focused': { outline: 'none' },
  '.cm-scroller': { fontFamily: 'var(--code-font)', lineHeight: 'var(--code-line)', overflow: 'auto' },
  '.cm-content': { padding: '8px 0 8px 4px', caretColor: 'var(--c18765c)' },
  '.cm-gutters': { backgroundColor: 'var(--cffffff)', color: 'var(--c8a989d, #8a989d)', border: 'none', paddingLeft: '4px' },
  '.cm-activeLine': { backgroundColor: 'var(--code-active-line)' },
  '.cm-activeLineGutter': { backgroundColor: 'transparent', color: 'var(--c20282c)' },
  '.cm-selectionBackground, &.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground': { backgroundColor: 'var(--code-selection)' },
  '.cm-tooltip': { border: '1px solid var(--ccfd6d9)', borderRadius: '8px', backgroundColor: 'var(--cffffff)', color: 'var(--c20282c)' },
  '.cm-panels': { backgroundColor: 'var(--cf8fafb)', color: 'var(--c20282c)', borderColor: 'var(--cdce3e5)' },
  '.cm-searchMatch': { backgroundColor: 'var(--code-match)' },
}, {});

// Ctrl+. : the first fix of the problem at the caret (or on its line). Hovering the squiggle lists every fix.
function quickFix(view) {
  const head = view.state.selection.main.head, line = view.state.doc.lineAt(head);
  let best = null;
  forEachDiagnostic(view.state, (diagnostic, from, to) => {
    if (!diagnostic.actions?.length || to < line.from || from > line.to) return;
    const covers = head >= from && head <= to;
    if (!best || (covers && !best.covers)) best = { diagnostic, covers, from, to };
  });
  if (!best) return false;
  best.diagnostic.actions[0].apply(view, best.from, best.to);
  return true;
}

// A VS Code-style editor for MT: colours, line numbers, folding, find and replace, autocomplete, hover help, error markers.
// The caller owns the text (`value`); the editor reports edits through onChange and its caret through onCaret.
// A module line folds away the indented `name.port = value;` lines under it, leaving the module line (with its dim defaults hint).
const moduleFold = foldService.of((state, from) => {
  const line = state.doc.lineAt(from), found = /^(\s*)module\s+[\w.<>, ]+?\s+([A-Za-z_]\w*)\s*;\s*$/.exec(line.text);
  if (!found) return null;
  const base = found[1].length, mine = new RegExp(`^\\s*${found[2]}\\.\\w+\\s*=`);
  let last = null;
  for (let number = line.number + 1; number <= state.doc.lines; number++) {
    const next = state.doc.line(number), lead = next.text.length - next.text.trimStart().length;
    if (lead > base && mine.test(next.text)) last = next; else break;
  }
  return last ? { from: line.to, to: last.to } : null;
});

// A line that ends in `[` or `{` folds to the line holding its closing bracket (which stays visible): a sketch's entities list, a section, the algorithm.
// Brackets inside "strings" and after // are not counted.
const bracketFold = foldService.of((state, from) => {
  const line = state.doc.lineAt(from), code = line.text.replace(/\/\/.*$/, '').trimEnd();
  if (!/[[{]$/.test(code) || /^\s*\/\//.test(line.text)) return null;
  let depth = 0;
  for (let number = line.number; number <= state.doc.lines; number++) {
    const text = state.doc.line(number).text, start = number === line.number ? code.length - 1 : 0;
    let quoted = false;
    for (let at = start; at < text.length; at++) {
      const char = text[at];
      if (quoted) { if (char === String.fromCharCode(92)) at++; else if (char === '"') quoted = false; continue; }
      if (char === '"') quoted = true;
      else if (char === '/' && text[at + 1] === '/') break;
      else if (char === '[' || char === '{') depth++;
      else if (char === ']' || char === '}') {
        depth--;
        if (depth === 0) return number > line.number + 1 ? { from: line.to, to: state.doc.line(number).from + text.length - text.trimStart().length } : null;   // the closing bracket's line stays; a block of one line has nothing to fold
      }
    }
  }
  return null;
});

// What a folded block says about itself: "10 entries" for a list, "12 lines" for a block; a folded string keeps the plain "…".
const foldNote = text => {
  const lines = text.split(String.fromCharCode(10)).filter(line => line.trim());
  if (lines.length < 2) return '…';
  const inner = lines, lead = Math.min(...inner.map(line => line.length - line.trimStart().length));
  const entries = inner.filter(line => line.length - line.trimStart().length === lead).length;
  return entries === inner.length ? `${entries} ${entries === 1 ? 'entry' : 'entries'}` : `${inner.length} lines`;
};
const foldNotes = codeFolding({
  preparePlaceholder: (state, range) => foldNote(state.sliceDoc(range.from, range.to)),
  placeholderDOM: (view, onclick, prepared) => { const span = document.createElement('span'); span.className = 'cm-foldPlaceholder'; span.textContent = `… ${prepared} …`.replace('… … …', '…'); span.title = 'Unfold'; span.onclick = onclick; return span; },
});

// Wrapped lines carry on indented one step past the line's own indent, as in VS Code (a long line used to continue flush left, under the line number).
const hanging = ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged || update.viewportChanged) this.decorations = this.build(update.view); }
  build(view) {
    const marks = [], seen = new Set();
    for (const { from, to } of view.visibleRanges) {
      for (let at = from; at <= to;) {
        const line = view.state.doc.lineAt(at);
        if (!seen.has(line.from)) { seen.add(line.from); const lead = line.text.length - line.text.trimStart().length + 2; marks.push(Decoration.line({ attributes: { style: `padding-left: ${lead}ch; text-indent: -${lead}ch` } }).range(line.from)); }
        at = line.to + 1;
      }
    }
    return Decoration.set(marks);
  }
}, { decorations: instance => instance.decorations });
const wrapLines = [EditorView.lineWrapping, hanging];

const CodeEditor = forwardRef(function CodeEditor({ value, onChange, onCaret, onUndo, onRedo, readOnly = false, diagnostics = [], classes, onOpenFile, baseline, buildStatus = null, dockProblems = false, label = 'MT editor' }, ref) {
  const host = useRef(null), view = useRef(null), latest = useRef({}), pendingScrub = useRef(null);
  latest.current = { onChange, onCaret, onUndo, onRedo, classes, onOpenFile, value, dockProblems };
  const defaultsOn = useSetting('appearance.codeDefaults');
  useEffect(() => { view.current?.dispatch({ effects: refreshDefaults.of(null) }); }, [classes, defaultsOn]);   // the hints follow the class list as it loads, and the setting
  const editable = useRef(new Compartment()), wrapping = useRef(new Compartment());
  const wrapOn = useSetting('appearance.codeWrap');   // long lines carry on in the next row (Alt+Z switches it)

  useImperativeHandle(ref, () => ({
    focus: () => view.current?.focus(),
    select(from, to) {
      const v = view.current; if (!v) return;
      const max = v.state.doc.length;
      v.dispatch({ selection: { anchor: Math.min(from, max), head: Math.min(to, max) }, effects: EditorView.scrollIntoView(Math.min(from, max), { y: 'center' }) });
      v.focus();
    },
    lineAt: line => { const v = view.current; return v && line >= 1 && line <= v.state.doc.lines ? v.state.doc.line(line) : null; },
    openSymbols: () => view.current && openSymbolPicker(view.current),
    rename: () => view.current && renameSymbol(view.current),
    format: () => view.current && formatMt(view.current),
    openProblems: () => view.current && openLintPanel(view.current),
  }));

  useEffect(() => {
    const context = () => ({ classes: latest.current.classes || new Map(), openFile: latest.current.onOpenFile });
    const state = EditorState.create({
      doc: value,
      extensions: [
        lintGutter(), lineNumbers(), diffGutter(), highlightActiveLineGutter(), highlightActiveLine(), drawSelection(), foldGutter({ markerDOM: foldMarker }),   // problems and build dots left of the numbers (VS Code's glyph margin); the fold arrow next to the code
        EditorState.allowMultipleSelections.of(true), EditorView.clickAddsSelectionRange.of(event => (event.altKey || event.ctrlKey || event.metaKey) && !(event.altKey && (event.ctrlKey || event.metaKey))), moduleFold, bracketFold, foldNotes, rectangularSelection(), crosshairCursor(), bracketMatching(), closeBrackets(), indentOnInput(),   // Alt+click adds a cursor (Ctrl+click too); Ctrl+Alt+click is Peek
        highlightSelectionMatches(), search({ top: true }), autocompletion({ override: [intelligentCompletions(context)] }), mtIntelligence(context), ...mtLanguage, editorGuides(), mtMinimap(), theme, numberScrub, scrubHint,
        keymap.of([
          { key: 'Alt-z', run: () => { updateSetting('appearance.codeWrap', getValues()['appearance.codeWrap'] === false); return true; } },
          { key: 'Mod-.', run: quickFix, preventDefault: true },
          { key: 'Mod-Shift-m', run: view => { if (!latest.current.dockProblems) return openLintPanel(view); window.dispatchEvent(new Event('mt-open-problems')); return true; }, preventDefault: true },
          { key: 'Mod-z', run: () => { latest.current.onUndo?.(); return true; } },
          { key: 'Mod-y', run: () => { latest.current.onRedo?.(); return true; } },
          { key: 'Mod-Shift-z', run: () => { latest.current.onRedo?.(); return true; } },
          ...closeBracketsKeymap, ...defaultKeymap, ...searchKeymap, ...foldKeymap, ...completionKeymap, ...lintKeymap, indentWithTab,
        ]),
        editable.current.of([EditorView.editable.of(!readOnly), EditorState.readOnly.of(readOnly)]),
        wrapping.current.of(getValues()['appearance.codeWrap'] === false ? [] : wrapLines),
        EditorView.contentAttributes.of({ 'aria-label': label, spellcheck: 'false' }),
        EditorView.updateListener.of(update => {
          // a number being dragged (mtScrub.js) reaches the app at most every 250 ms, so the 3D view rebuilds as you drag;
          // all of one drag carries its group, so the app keeps it as one undo step
          const scrub = update.transactions.map(tr => tr.annotation(scrubbing)).find(Boolean);
          if (scrub) {
            const send = () => {
              clearTimeout(pendingScrub.current?.timer); pendingScrub.current = { at: Date.now() };
              const text = update.view.state.doc.toString();
              if (text !== latest.current.value) latest.current.onChange?.(text, { group: `scrub-${scrub.group}` });   // a click that did not move changes nothing
            };
            if (scrub.end || Date.now() - (pendingScrub.current?.at || 0) >= 250) send();
            else if (!pendingScrub.current?.timer) pendingScrub.current = { ...pendingScrub.current, timer: setTimeout(send, 250) };
          } else if (update.docChanged && !update.transactions.some(tr => tr.annotation(external))) latest.current.onChange?.(update.state.doc.toString());
          if (update.selectionSet || update.docChanged) {
            const head = update.state.selection.main.head, line = update.state.doc.lineAt(head);
            latest.current.onCaret?.({ cursors: update.state.selection.ranges.length, offset: head, line: line.number, column: head - line.from + 1, lines: update.state.doc.lines, userEvent: update.transactions.some(tr => tr.isUserEvent('select') || tr.isUserEvent('input')), from: update.state.selection.main.from, to: update.state.selection.main.to });
          }
        }),
      ],
    });
    view.current = new EditorView({ state, parent: host.current });
    if (value) foldLongStrings(view.current);   // a 2,000-character summary opens as its first words and …
    return () => { view.current?.destroy(); view.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {   // text changed outside the editor: undo, a form, the node modeller, a reload
    const v = view.current;
    if (!v || v.state.doc.toString() === value) return;
    const opening = v.state.doc.length === 0;
    v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: value }, annotations: external.of(true), selection: { anchor: Math.min(v.state.selection.main.head, value.length) } });
    if (opening) foldLongStrings(v);   // the file's text arrived after the editor opened
  }, [value]);

  useEffect(() => {   // the saved text the change bars compare against
    view.current?.dispatch({ effects: setBaseline.of(baseline ?? null) });
  }, [baseline]);

  useEffect(() => {   // what each module built, from the latest evaluation: Map(name -> status), see mtBuildStatus.js
    view.current?.dispatch({ effects: setBuildStatus.of(buildStatus) });
  }, [buildStatus]);

  useEffect(() => {
    view.current?.dispatch({ effects: wrapping.current.reconfigure(wrapOn === false ? [] : wrapLines) });
  }, [wrapOn]);

  useEffect(() => {
    view.current?.dispatch({ effects: editable.current.reconfigure([EditorView.editable.of(!readOnly), EditorState.readOnly.of(readOnly)]) });
  }, [readOnly]);

  useEffect(() => {   // error markers: { line, column?, message } -> a squiggle on that line and a gutter marker
    const v = view.current; if (!v) return;
    const marks = diagnostics.flatMap(item => {
      if (Number.isInteger(item.from)) return item.from >= 0 && item.from <= v.state.doc.length ? [{ from: item.from, to: Math.min(Math.max(item.to, item.from + 1), v.state.doc.length), severity: item.severity || 'warning', message: item.message,
        ...(item.markClass ? { markClass: item.markClass } : {}), ...(item.actions ? { actions: item.actions } : {}), ...(item.source ? { source: item.source } : {}) }] : [];   // faded unused code and its Remove fix (mtEfficiency.js)
      if (!(item.line >= 1 && item.line <= v.state.doc.lines)) return [];
      const line = v.state.doc.line(item.line), from = item.column ? Math.min(line.from + item.column - 1, line.to) : line.from + (line.text.length - line.text.trimStart().length);
      return [{ from, to: item.column ? Math.max(from + 1, Math.min(line.to, from + 1)) : Math.max(from + 1, line.to), severity: 'error', message: item.message }];
    });
    v.dispatch(setDiagnostics(v.state, marks));
  }, [diagnostics, value]);

  return <div className="code-editor" ref={host} />;
});

export default CodeEditor;
