import { Annotation, EditorState, StateEffect, StateField } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, WidgetType, keymap, lineNumbers } from '@codemirror/view';
import { defaultKeymap } from '@codemirror/commands';
import { resolveAt } from './mtSymbols.js';
import { declarationRange, lineSpan } from './mtPeekRange.js';
import { mtLanguage } from './mtLanguage.js';
import { api } from './model.js';

// Peek definition (VS Code's Alt+F12): the definition of the name under the caret opens in a small box under that line,
// without leaving the place you are in.
//   a module, let or parameter of this file    its declaration lines, editable: what you type goes into this file's text
//   a class (Geometry.Solids.Box) or its port  the class's own MT, read only, with a button to open it in its own tab
// Alt+F12 or Ctrl+Alt+click opens it, Esc closes it. One peek at a time.

const openPeek = StateEffect.define(), closePeek = StateEffect.define(), setPeekRange = StateEffect.define(), setPeekText = StateEffect.define();
const fromParent = Annotation.define();   // a change the box got from the file: not sent back

const peekField = StateField.define({
  create: () => null,
  update(value, tr) {
    for (const effect of tr.effects) {
      if (effect.is(openPeek)) return effect.value;
      if (effect.is(closePeek)) return null;
      if (effect.is(setPeekRange) && value) value = { ...value, from: effect.value.from, to: effect.value.to };
      if (effect.is(setPeekText) && value) value = { ...value, text: effect.value };
    }
    if (value && tr.docChanged) {
      // the box sits under its line wherever that line goes (typing in the box changes the lines above it); the lines the box edits are
      // set by the box itself after its own change (setPeekRange), and followed through other edits here
      const anchor = tr.changes.mapPos(value.anchor, 1);
      value = tr.effects.some(effect => effect.is(setPeekRange)) || value.kind !== 'local' ? { ...value, anchor } : { ...value, from: tr.changes.mapPos(value.from, 1), to: tr.changes.mapPos(value.to, -1), anchor };
    }
    return value;
  },
});

// The box under its line. A block widget has to come straight from a state field (not from a function of the view), so this
// field builds it from the peek field above, which is listed first.
const peekDecorations = StateField.define({
  create: () => Decoration.none,
  update(value, tr) {
    const peek = tr.state.field(peekField);
    if (!peek) return Decoration.none;
    const doc = tr.state.doc, anchor = Math.min(peek.anchor, doc.length);
    const text = peek.kind === 'local' ? doc.sliceString(Math.min(peek.from, doc.length), Math.min(peek.to, doc.length)) : peek.text;
    return Decoration.set([Decoration.widget({ widget: new PeekWidget(peek, text), block: true, side: 1 }).range(doc.lineAt(anchor).to)]);
  },
  provide: field => EditorView.decorations.from(field),
});

const miniTheme = EditorView.theme({
  '&': { fontSize: 'var(--code-size)', backgroundColor: 'transparent', color: 'inherit', maxHeight: '260px' },
  '&.cm-focused': { outline: 'none' },
  '.cm-scroller': { fontFamily: 'var(--code-font)', lineHeight: 'var(--code-line)', overflow: 'auto' },
  '.cm-content': { padding: '4px 0' },
  '.cm-gutters': { backgroundColor: 'transparent', color: 'var(--sc-faint, #8a989d)', border: 'none' },
}, {});

class PeekWidget extends WidgetType {
  constructor(peek, text) { super(); this.peek = peek; this.text = text; }
  // the box stays as it is while you type in it (a new widget would lose the caret); it is rebuilt only for another target
  eq(other) { return other.peek.key === this.peek.key && other.peek.kind === this.peek.kind && (this.peek.kind === 'local' || other.text === this.text); }
  ignoreEvent() { return true; }
  destroy(dom) { dom._mini?.destroy(); }
  toDOM(parent) {
    const peek = this.peek, local = peek.kind === 'local';
    const dom = document.createElement('div');
    dom.className = `cm-mt-peek ${local ? 'local' : 'class'}`;
    dom.setAttribute('role', 'group'); dom.setAttribute('aria-label', `Peek: ${peek.title}`);
    const head = document.createElement('div'); head.className = 'cm-mt-peek-head';
    const title = document.createElement('strong'); title.textContent = peek.title;
    const where = document.createElement('span'); where.textContent = peek.where || '';
    const spacer = document.createElement('i');
    head.append(title, where, spacer);
    const button = (label, hint, run) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.title = hint; b.addEventListener('mousedown', event => event.preventDefault()); b.addEventListener('click', run); head.appendChild(b); return b; };
    if (peek.goto) button('Go to', 'Go to the definition in the code', () => { parent.dispatch({ effects: closePeek.of(null), selection: { anchor: peek.goto }, scrollIntoView: true }); parent.focus(); });
    if (peek.open) button('Open', 'Open this file in its own tab', () => peek.open());
    button('✕', 'Close (Esc)', () => { parent.dispatch({ effects: closePeek.of(null) }); parent.focus(); }).className = 'close';
    const body = document.createElement('div'); body.className = 'cm-mt-peek-body';
    dom.append(head, body);
    // keys typed in the box are the box's: the file's editor around it must not also act on them (Ctrl+End, Enter, F2 ...); the few
    // that belong to the whole app (save, palette, open, preferences, print) go on
    dom.addEventListener('keydown', event => { if (!((event.ctrlKey || event.metaKey) && ['s', 'k', 'o', ',', 'p'].includes(event.key.toLowerCase()))) event.stopPropagation(); });
    const mini = new EditorView({
      parent: body,
      state: EditorState.create({
        doc: this.text,
        extensions: [
          lineNumbers({ formatNumber: n => String((peek.firstLine || 1) + n - 1) }), EditorView.lineWrapping, ...mtLanguage, miniTheme,
          EditorState.readOnly.of(!local), EditorView.editable.of(local),
          keymap.of([
            { key: 'Escape', run: () => { parent.dispatch({ effects: closePeek.of(null) }); parent.focus(); return true; } },
            // undo and redo are the model's: the file's own history, not the box's
            ...[['Mod-z', 'z', false], ['Mod-y', 'y', false], ['Mod-Shift-z', 'z', true]].map(([key, letter, shift]) => ({ key, run: () => { parent.contentDOM.dispatchEvent(new KeyboardEvent('keydown', { key: letter, ctrlKey: true, shiftKey: shift, bubbles: true, cancelable: true })); for (const wait of [400, 1500]) window.setTimeout(() => syncMini(parent), wait); return true; } })),
            ...defaultKeymap,
          ]),
          EditorView.contentAttributes.of({ 'aria-label': `Peek ${peek.title}` }),
          EditorView.updateListener.of(update => {   // what you type in the box goes into the file's text, in place
            if (!local || !update.docChanged || update.transactions.some(tr => tr.annotation(fromParent))) return;
            const now = parent.state.field(peekField); if (!now) return;
            const text = update.state.doc.toString();
            parent.dispatch({ changes: { from: now.from, to: now.to, insert: text }, effects: setPeekRange.of({ from: now.from, to: now.from + text.length }), userEvent: 'input.peek' });
          }),
        ],
      }),
    });
    dom._mini = mini;
    dom.addEventListener('focusout', event => { if (!dom.contains(event.relatedTarget)) window.setTimeout(() => syncMini(parent), 0); });
    if (local) window.requestAnimationFrame(() => { if (dom.isConnected) mini.focus(); });
    return dom;
  }
}

// The file changed under the box (undo, a form, another edit): the box shows the new text of its lines. Only the part that differs is
// replaced, so a caret in the box stays put. While the caret is in the box, the box is the one being typed in and is left alone:
// the file's text comes back a moment behind each key (the model is rebuilt after it), and putting that older text into the box
// under the fingers moved the caret. It catches up when the box loses focus, or after an undo.
function syncMini(view) {
  const peek = view.state.field(peekField);
  if (!peek || peek.kind !== 'local') return;
  const doc = view.state.doc, want = doc.sliceString(Math.min(peek.from, doc.length), Math.min(peek.to, doc.length));
  const mini = view.dom.querySelector('.cm-mt-peek')?._mini;
  if (!mini) return;
  const have = mini.state.doc.toString();
  if (have === want) return;
  let start = 0; while (start < have.length && start < want.length && have[start] === want[start]) start++;
  let endHave = have.length, endWant = want.length; while (endHave > start && endWant > start && have[endHave - 1] === want[endWant - 1]) { endHave--; endWant--; }
  mini.dispatch({ changes: { from: start, to: endHave, insert: want.slice(start, endWant) }, annotations: fromParent.of(true) });
}
const syncPeek = ViewPlugin.fromClass(class {
  update(update) {
    if (!update.docChanged) return;
    const mini = update.view.dom.querySelector('.cm-mt-peek')?._mini;
    if (mini && !mini.hasFocus) syncMini(update.view);
  }
});

// Open the peek for the name at `pos`. `getContext()` gives { classes, openFile }. Returns true when there was something to show.
export function peekAt(view, pos, getContext, indexOf) {
  const { classes, openFile } = getContext(), state = view.state, text = state.doc.toString();
  const indexed = indexOf(state);
  const hit = resolveAt(text, pos, indexed, classes);
  if (!hit) return false;
  const anchor = pos;
  if (hit.local) {
    const range = declarationRange(text, indexed, hit.local);
    if (!range) return false;
    const span = lineSpan(text, range), same = state.doc.lineAt(hit.local.from).number === state.doc.lineAt(pos).number;
    if (same) return false;   // the definition is on this very line: it is already in sight
    view.dispatch({ effects: [EditorView.scrollIntoView(anchor, { y: 'center' }), openPeek.of({ key: `local:${hit.kind}:${hit.local.name}`, kind: 'local', title: hit.local.name, where: `${hit.kind} · line ${span.first}${span.last > span.first ? `-${span.last}` : ''}`, from: range.from, to: range.to, anchor, firstLine: span.first, goto: hit.local.from })] });
    return true;
  }
  const row = hit.row;
  if (row?.source_path) {
    const key = `class:${row.class}`;
    view.dispatch({ effects: [EditorView.scrollIntoView(anchor, { y: 'center' }), openPeek.of({ key, kind: 'class', title: row.name || row.class, where: row.class, text: 'Loading the class…', anchor, firstLine: 1, open: openFile ? () => openFile(row.source_path) : null })] });
    api('/api/library/source?path=' + encodeURIComponent(row.source_path)).then(reply => {
      const now = view.state.field(peekField);
      if (now?.key === key) view.dispatch({ effects: setPeekText.of(String(reply.source || '')) });
    }).catch(failure => { if (view.state.field(peekField)?.key === key) view.dispatch({ effects: setPeekText.of(`Could not read ${row.source_path}: ${failure.message}`) }); });
    return true;
  }
  return false;
}

export const closeOpenPeek = view => { if (!view.state.field(peekField)) return false; view.dispatch({ effects: closePeek.of(null) }); return true; };

// `indexOf(state)` gives the editor's symbol index; `getContext()` gives { classes, openFile }.
export function mtPeek(indexOf, getContext) {
  return [peekField, peekDecorations, syncPeek,
    keymap.of([
      { key: 'Alt-F12', run: view => { if (view.state.field(peekField)) return closeOpenPeek(view); return peekAt(view, view.state.selection.main.head, getContext, indexOf); } },
      { key: 'Escape', run: closeOpenPeek },
    ]),
    EditorView.domEventHandlers({
      mousedown(event, view) {
        if (!(event.ctrlKey || event.metaKey) || !event.altKey || event.button !== 0) return false;
        const pos = view.posAtCoords({ x: event.clientX, y: event.clientY });
        if (pos === null) return false;
        event.preventDefault();
        return peekAt(view, pos, getContext, indexOf);
      },
    })];
}

// Tests and the code editor's own handle.
export const peekState = state => state.field(peekField, false);
