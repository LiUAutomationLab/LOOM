import { Annotation, Prec } from '@codemirror/state';
import { EditorView, ViewPlugin } from '@codemirror/view';
import { evaluateExpression } from './mtValues.js';

// Live number tuning: hold Alt and drag a number sideways to change it, as in a design tool. It steps in sensible units
// (1 mm for a length, 0.1 mm under 10 mm, 0.5° for an angle; Shift steps ten times faster) and, for a parameter's default, stops at the
// parameter's `domain [a, b]`. The text changes as you drag; the app is told at most every 250 ms (see CodeEditor), so
// the 3D view rebuilds while you drag, and one drag is one undo step.

const LENGTH = { m: 1, mm: 0.001, cm: 0.01, ft: 0.3048, in: 0.0254 }, ANGLE = { rad: 1, deg: Math.PI / 180 };
export const scrubbing = Annotation.define();   // { group, end } on the edits a drag makes
const PIXELS_PER_STEP = 4;

// The number literal at `pos` in `text` (with its unit when it has one): { from, to, value, unit, decimals } or null.
export function numberAt(text, pos) {
  const pattern = /(?<![\w.])(-?\d+(?:\.\d+)?)(?:([ \t]*)(mm|cm|m|ft|in|rad|deg)(?![\w.]))?/g;
  for (const match of text.matchAll(pattern)) {
    const from = match.index, to = from + match[1].length;
    if (pos < from || pos > to + (match[3] ? match[2].length + match[3].length : 0)) continue;
    return { from, to, value: Number(match[1]), unit: match[3] || '', decimals: (match[1].split('.')[1] || '').length };
  }
  return null;
}

const scaleOf = unit => LENGTH[unit] ?? ANGLE[unit] ?? 1;
const dimensionOf = unit => (unit in LENGTH ? 'length' : unit in ANGLE ? 'angle' : 'scalar');

// The step for a number, in its own unit, and how many decimals to write: 1 mm, 0.5°, 1 for a whole number, else the
// literal's last decimal place.
export function stepFor(number) {
  const dimension = dimensionOf(number.unit), scale = scaleOf(number.unit);
  // lengths step 1 mm, or 0.1 mm under 10 mm (a 3 mm wall would otherwise jump by a third of itself)
  const metres = Math.abs(number.value) * scale;
  const step = dimension === 'length' ? (metres < 0.01 ? 0.0001 : 0.001) / scale : dimension === 'angle' ? (0.5 * Math.PI / 180) / scale : 10 ** -number.decimals;
  const stepDecimals = Math.max(0, Math.ceil(-Math.log10(step) - 1e-9));
  return { step, decimals: Math.min(6, Math.max(number.decimals, number.unit === 'rad' ? 3 : stepDecimals)) };
}

// When the number is a parameter's default, the parameter's domain in the number's unit: { min, max } or null.
export function domainFor(lineText, numberFromInLine, unit) {
  const match = /\bparameter\b[^;]*?\bdomain\s*\[([^\],]+),([^\]]+)\][^;]*?\bdefault\s+/.exec(lineText);
  if (!match || numberFromInLine !== match.index + match[0].length) return null;
  try {
    const none = () => null, low = evaluateExpression(match[1], none), high = evaluateExpression(match[2], none);
    if (low.dimension !== dimensionOf(unit) || high.dimension !== dimensionOf(unit)) return null;
    const scale = scaleOf(unit);
    return { min: Math.min(low.value, high.value) / scale, max: Math.max(low.value, high.value) / scale, text: `${match[1].trim()} – ${match[2].trim()}` };
  } catch { return null; }
}

// The value after dragging `pixels` sideways from `start`: stepped, clamped to the domain, written with fixed decimals.
export function scrubbed(number, pixels, { coarse = false, domain = null } = {}) {
  const { step, decimals } = stepFor(number);
  let value = number.value + Math.round(pixels / PIXELS_PER_STEP) * step * (coarse ? 10 : 1);
  let limit = '';
  if (domain && value <= domain.min) { value = domain.min; limit = 'min'; }
  if (domain && value >= domain.max) { value = domain.max; limit = 'max'; }
  // a limit is written exactly (0.0005 must not round to 0.001), so it may need more decimals than the step
  const places = limit ? Math.max(decimals, (String(Number(value.toPrecision(10))).split('.')[1] || '').length) : decimals;
  const text = (Math.abs(value) < 10 ** -(places + 1) ? 0 : value).toFixed(places);
  return { value: Number(text), text, limit };
}

export const numberScrub = Prec.high(ViewPlugin.fromClass(class {
  constructor(view) {
    this.view = view; this.drag = null; this.groups = 0;
    this.badge = document.createElement('div');
    this.badge.className = 'cm-mt-scrub-badge'; this.badge.hidden = true;
    view.dom.appendChild(this.badge);
    this.move = event => this.onMove(event);
    this.up = event => this.onUp(event);
  }
  start(event) {
    const view = this.view;
    if (!event.altKey || event.button !== 0 || view.state.readOnly) return false;
    const pos = view.posAtCoords({ x: event.clientX, y: event.clientY });
    if (pos === null) return false;
    const line = view.state.doc.lineAt(pos), number = numberAt(line.text, pos - line.from);
    if (!number) return false;
    event.preventDefault();
    const domain = domainFor(line.text, number.from, number.unit);
    this.drag = { x: event.clientX, number, from: line.from + number.from, to: line.from + number.to, domain, group: ++this.groups, text: line.text.slice(number.from, number.to) };
    view.dom.classList.add('cm-mt-scrubbing');
    window.addEventListener('mousemove', this.move, true);
    window.addEventListener('mouseup', this.up, true);
    this.show(event, { text: this.drag.text, limit: '' });
    return true;
  }
  onMove(event) {
    const drag = this.drag;
    if (!drag) return;
    event.preventDefault();
    const next = scrubbed(drag.number, event.clientX - drag.x, { coarse: event.shiftKey, domain: drag.domain });
    if (next.text !== drag.text) {
      this.view.dispatch({ changes: { from: drag.from, to: drag.to, insert: next.text }, annotations: scrubbing.of({ group: drag.group, end: false }) });
      drag.to = drag.from + next.text.length; drag.text = next.text;
    }
    this.show(event, next);
  }
  onUp() {
    const drag = this.drag;
    window.removeEventListener('mousemove', this.move, true);
    window.removeEventListener('mouseup', this.up, true);
    this.view.dom.classList.remove('cm-mt-scrubbing');
    this.badge.hidden = true;
    this.drag = null;
    // the last value goes to the app at once (an empty edit carries the "end" mark when nothing changed since)
    if (drag) this.view.dispatch({ annotations: scrubbing.of({ group: drag.group, end: true }) });
  }
  show(event, next) {
    const drag = this.drag, box = this.view.dom.getBoundingClientRect();
    const unit = drag.number.unit ? ` ${drag.number.unit}` : '';
    this.badge.textContent = `${next.text}${unit}${drag.domain ? `   domain ${drag.domain.text}` : ''}${next.limit ? `  (${next.limit === 'min' ? 'lowest' : 'highest'} allowed)` : ''}`;
    this.badge.classList.toggle('at-limit', Boolean(next.limit));
    this.badge.hidden = false;
    // beside the pointer, but always inside the editor (the pane may end just right of the number)
    const width = this.badge.offsetWidth;
    this.badge.style.left = `${Math.max(4, Math.min(event.clientX - box.left + 12, box.width - width - 8))}px`;
    this.badge.style.top = `${Math.max(4, event.clientY - box.top - 34)}px`;
  }
  destroy() { this.onUp(); this.badge.remove(); }
}, {
  eventHandlers: { mousedown(event) { return this.start(event); } },
}));

// Alt held: the numbers say they can be dragged.
export const scrubHint = EditorView.domEventHandlers({
  keydown(event, view) { if (event.key === 'Alt') view.dom.classList.add('cm-mt-alt'); return false; },
  keyup(event, view) { if (event.key === 'Alt') view.dom.classList.remove('cm-mt-alt'); return false; },
  mousemove(event, view) { view.dom.classList.toggle('cm-mt-alt', event.altKey); return false; },
  blur(event, view) { view.dom.classList.remove('cm-mt-alt'); return false; },
});
