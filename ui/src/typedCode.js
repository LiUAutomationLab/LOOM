import { EditorView, Decoration, WidgetType } from '@codemirror/view';
import { StateEffect, StateField } from '@codemirror/state';
import { changedRange } from './followChanges.js';

// Code an agent writes appears as if it were typed, with a cursor (the user, 2026-12-12: proposal A). A step arrives as a whole, and the whole
// of it is in the editor at once; what is not "typed" yet is only hidden. So the text in the editor is always the real one: a click, a save,
// an error marker or an undo in the middle of the typing finds nothing half-written.

const AT_ONCE = 4000 * 4000;   // lines before times lines after: above this the change is one piece

/** The pieces of `after` that an edit wrote, in order: [{ from, to }] in `after`. Whole lines, or the characters that differ in one line. */
export function writtenPieces(before, after) {
  const span = changedRange(before, after);
  if (!span || span.toNew === span.from) return [];
  const start = after.lastIndexOf('\n', span.from - 1) + 1, endOf = (text, at) => { const end = text.indexOf('\n', at); return end < 0 ? text.length : end + 1; };
  const was = before.slice(start, endOf(before, Math.max(span.from, span.toOld - 1))), now = after.slice(start, endOf(after, Math.max(span.from, span.toNew - 1)));
  const split = text => text.match(/[^\n]*\n|[^\n]+$/g) || [], a = split(was), b = split(now);
  const pieces = [];
  if (a.length * b.length > AT_ONCE) return [{ from: span.from, to: span.toNew }];
  const width = b.length + 1, best = new Uint32Array((a.length + 1) * width);   // longest common lines
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) best[i * width + j] = a[i] === b[j] ? best[(i + 1) * width + j + 1] + 1 : Math.max(best[(i + 1) * width + j], best[i * width + j + 1]);
  let i = 0, j = 0, at = start;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { at += b[j].length; i++; j++; continue; }
    const gone = [], come = [];
    while ((i < a.length || j < b.length) && !(i < a.length && j < b.length && a[i] === b[j])) {
      if (j < b.length && (i >= a.length || best[i * width + j + 1] >= best[(i + 1) * width + j])) come.push(b[j++]); else gone.push(a[i++]);
    }
    const text = come.join('');
    if (text) {
      const inside = gone.length === 1 && come.length === 1 ? changedRange(gone[0], come[0]) : null;   // a value changed in its line: only that is typed
      if (inside) { if (inside.toNew > inside.from) pieces.push({ from: at + inside.from, to: at + inside.toNew }); }
      else pieces.push({ from: at, to: at + text.length });
    }
    at += text.length;
  }
  return pieces;
}

/** Which pieces are typed: the last one and those near it. The rest is out of sight, and is simply there. */
export function typedPieces(pieces, text, near = 30) {
  const last = pieces.at(-1);
  if (!last) return [];
  return pieces.filter(piece => text.slice(piece.to, last.from).split('\n').length <= near);
}

export const SPEEDS = { normal: { perSecond: 110, most: 2600 }, fast: { perSecond: 260, most: 1300 } };   // characters a second, and the longest a step may take (ms)

/** How many characters a second for this much text: the normal pace, or faster when that would take too long, so the typing never falls behind the agent. */
export function paceOf(length, speed = SPEEDS.normal) { return Math.max(speed.perSecond, length / (speed.most / 1000)); }

/** Where the cursor stands in `piece` after `count` typed characters. The spaces a line begins with come with its first letter. */
export function typedTo(text, piece, count) {
  let at = Math.min(piece.to, piece.from + Math.max(0, Math.floor(count)));
  while (at < piece.to && text[at] === ' ' && /^ *$/.test(text.slice(text.lastIndexOf('\n', at - 1) + 1, at))) at++;
  return at;
}

const setHidden = StateEffect.define();
class Cursor extends WidgetType {
  constructor(kind = '') { super(); this.kind = kind; }
  eq(other) { return other.kind === this.kind; }
  toDOM() { const mark = document.createElement('span'); mark.className = `cm-typing-cursor ${this.kind}`.trim(); mark.setAttribute('aria-hidden', 'true'); return mark; }
}
const cursor = Decoration.replace({ widget: new Cursor() }), nothing = Decoration.replace({}), bare = Decoration.widget({ widget: new Cursor(), side: 1 });

const hidden = StateField.define({
  create: () => Decoration.none,
  update(marks, tr) {
    for (const effect of tr.effects) if (effect.is(setHidden)) {
      const { at, pieces, text } = effect.value || {};
      if (!pieces) return Decoration.none;
      const rows = [];
      pieces.forEach((piece, index) => {
        if (index) { rows.push(nothing.range(piece.from, piece.to)); return; }
        const end = text[piece.to - 1] === '\n' ? piece.to - 1 : piece.to;   // the line being typed keeps its end, so the next line stays under it
        rows.push(at < end ? cursor.range(at, end) : bare.range(Math.min(at, end)));
      });
      return Decoration.set(rows, true);
    }
    return tr.docChanged ? Decoration.none : marks;   // a change while it types shows everything
  },
  provide: field => EditorView.decorations.from(field),
});

// Between two steps the agent is thinking, and the code stands still: the cursor then waits where it stopped, blinking, until the work is done
// (the user, 2026-12-13). While a step is being typed only that cursor shows.
export const setWaiting = StateEffect.define();   // where it waits (a place in the new text), or null
const blinking = Decoration.widget({ widget: new Cursor('waiting'), side: 1 });
export const waiting = StateField.define({
  create: () => null,
  update(at, tr) {
    for (const effect of tr.effects) if (effect.is(setWaiting)) return effect.value;
    return at === null ? null : tr.changes.mapPos(at, 1);
  },
  provide: field => EditorView.decorations.compute([field, hidden], state => {
    const at = state.field(field);
    return at === null || state.field(hidden).size ? Decoration.none : Decoration.set([blinking.range(Math.min(at, state.doc.length))]);
  }),
});

/** Where the cursor waits before the first edit: after the last line of the work, not after the brackets that close the file. */
export function endOfWork(text) {
  const end = text.replace(/[\s}\]]+$/, '').length;
  return end || text.length;
}

/** The end of the line `at` is on: where the cursor waits after an edit, also one that changed a digit in the middle of the line. */
export function lineEnd(text, at) { const end = text.indexOf('\n', at); return end < 0 ? text.length : end; }

// the caret and a selection step over what is not shown yet
const steppedOver = EditorView.atomicRanges.of(view => view.state.field(hidden));
export const typedCode = [hidden, waiting, steppedOver];

/** Types what an edit wrote. `onLine(from, to)` is told each time the cursor reaches another line. `finish()` shows the rest at once. */
export function typist(view, { onLine, onEnd, now = () => performance.now(), frame = run => requestAnimationFrame(run), cancel = id => cancelAnimationFrame(id) } = {}) {
  let job = null;
  const finish = () => {
    if (!job) return;
    cancel(job.frame); job = null;
    view.dispatch({ effects: setHidden.of(null) });
    onEnd?.();
  };
  const show = () => {
    if (!job) return;
    if (view.state.doc.length !== job.text.length) { finish(); return; }   // somebody changed the text meanwhile
    let count = (now() - job.began) / 1000 * job.pace, index = 0;
    while (index < job.pieces.length && count >= job.pieces[index].to - job.pieces[index].from) { count -= job.pieces[index].to - job.pieces[index].from; index++; }
    if (index >= job.pieces.length) { finish(); return; }
    const piece = job.pieces[index], at = typedTo(job.text, piece, count), line = job.text.lastIndexOf('\n', at - 1) + 1;
    if (at !== job.at) {
      job.at = at;
      view.dispatch({ effects: setHidden.of({ at, pieces: job.pieces.slice(index), text: job.text }) });
      if (line !== job.line) { job.line = line; onLine?.(line, at); }
    }
    job.frame = frame(show);
  };
  return {
    finish,
    typing: () => Boolean(job),
    /** The effect that hides the pieces goes in the same change as the text, so nothing flashes; then `go()`. */
    ready(text, pieces, speed) {
      if (job) { cancel(job.frame); job = null; }
      job = { text, pieces, pace: paceOf(pieces.reduce((sum, piece) => sum + piece.to - piece.from, 0), speed), at: -1, line: -1 };
      return setHidden.of({ at: pieces[0].from, pieces, text });
    },
    go() { if (job) { job.began = now(); show(); } },
  };
}
