// Alt-drag a part onto another to mate it (audit AS-012 round 3, 2026-12-09), as SolidWorks does: hold Alt, press on a face or edge of the part,
// drag onto a face or edge of the other part and let go. The Mate panel opens with the mate that most likely fits the two (Quick mates' first
// choice: faces against each other, a pin into a hole ...), the first part moving onto the second, its picks where you pressed and let go.
// An Alt-click that does not move stays Select Other (the view's own click). While the drag is on, the view does not orbit.
import { quickMateInsert, quickMateKinds, quickMatePair } from './quickMates.js';

export const DRAG_PIXELS = 6;

/** The Mate panel's class and bindings for a drag from pick `a` (on the moving part) to pick `b`, or null when the two cannot be mated. */
export function altDragMateInsert(a, b) {
  const pair = quickMatePair([a, b]);
  if (!pair) return null;
  const [first] = quickMateKinds(...pair);
  return first ? { ...quickMateInsert(pair[0], pair[1], first.id), kind: first.id, label: first.label } : null;
}

/** Hooks the drag on the view's canvas. pick(event) -> a face or edge pick ({kind, facts, at, way, solid}) or null; controls: the orbit, held while
 * dragging; line(from, to) draws (or with nulls clears) a rubber band between the two pointer places. Returns {dispose}. */
export function attachAltDragMate({ dom, pick, controls, onInsert = detail => window.dispatchEvent(new CustomEvent('mt-insert-module', { detail })), notice = () => {} }) {
  let drag = null;
  const down = event => {
    if (event.button !== 0 || !event.altKey) return;
    const from = pick(event);
    if (!from?.solid) return;
    drag = { from, x: event.clientX, y: event.clientY, orbit: controls?.enabled };
    if (controls) controls.enabled = false;
    dom.style.cursor = 'alias';
  };
  const up = event => {
    if (!drag) return;
    const { from, x, y, orbit } = drag;
    drag = null;
    if (controls) controls.enabled = orbit !== false;
    dom.style.cursor = '';
    if (Math.hypot(event.clientX - x, event.clientY - y) < DRAG_PIXELS) return;      // an Alt-click: Select Other
    const to = pick(event);
    const made = to && altDragMateInsert(from, to);
    if (made) { const { kind, label, ...insert } = made; onInsert(insert); notice(`Mate: ${label || kind}, the part dragged moves onto the other`); }
    else notice(to?.solid && to.solid === from.solid ? 'Drag onto another part to mate them' : 'Let go on a face or edge of another part to mate them');
  };
  dom.addEventListener('pointerdown', down, true);
  window.addEventListener('pointerup', up, true);
  return { dispose: () => { dom.removeEventListener('pointerdown', down, true); window.removeEventListener('pointerup', up, true); } };
}
