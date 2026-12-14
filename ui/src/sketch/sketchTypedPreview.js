// Audit SK-012 (2026-12-08): values typed while drawing drive the preview at once, as SolidWorks' on-screen numeric input does. Once a
// length is typed the rubber band is that long and the pointer only gives the direction (and the side); an angle typed locks the direction.
// The editor draws its usual preview through the point worked out here instead of the pointer, so what is shown is what Enter places.
// Pure, so it is tested without a browser (ui/test-sketch-typed-preview.mjs).
import { readDegrees } from './sketchModel.js';
import { circleBy, typedPoint } from './sketchTyped.js';

const has = Number.isFinite;
const unitFrom = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy); return l < 1e-12 ? [1, 0] : [dx / l, dy / l]; };

// Whether typed box `index` holds an angle in degrees (the line's Angle, the centre arc's Sweep) rather than a length.
export const angleBox = (tool, variants = {}, draft = null, index = 0) =>
  ((tool === 'line' || tool === 'axis') && index === 1) || (tool === 'arc' && variants.arc === 'centre' && Boolean(draft?.start) && index === 0);

// The typed boxes as numbers: a length in metres (`readLength(text)`, the editor's own reader with parameters and units), an angle in degrees
// read as "30", "30 deg" or "30°" (readDegrees). NaN for a box that is empty or half-typed, so the pointer still decides that value.
export function typedValues(tool, variants, draft, fields, readLength) {
  return (fields || []).map((text, index) => {
    if (String(text ?? '').trim() === '') return NaN;
    if (angleBox(tool, variants, draft, index)) return readDegrees(text);
    try { return Number(readLength(text)); } catch { return NaN; }
  });
}

// Where the shape being drawn reaches while values are typed: the point the preview is drawn to in place of the pointer (`cursor`, world).
// `values` from typedValues. `pointOf(name)` gives [u, v] of a named point (a line chained from an end has only the name). Null when nothing
// typed so far can be used: the preview then follows the pointer as before.
export function typedTarget(tool, variants = {}, draft = null, values = [], cursor = null, pointOf = null) {
  if (!cursor || !values.some(has)) return null;
  const [first, second] = values, positive = value => has(value) && value > 0;
  if ((tool === 'line' || tool === 'axis') && draft?.start && !draft.arcMode) {
    const a = draft.start.at || pointOf?.(draft.start.name);
    if (!a) return null;
    const angle = has(second) ? second * Math.PI / 180 : Math.atan2(cursor[1] - a[1], cursor[0] - a[0]), u = [Math.cos(angle), Math.sin(angle)];
    // a typed length is the length; with only the angle typed the pointer slides along the locked direction
    const length = positive(first) ? first : Math.max(0, (cursor[0] - a[0]) * u[0] + (cursor[1] - a[1]) * u[1]);
    return [a[0] + u[0] * length, a[1] + u[1] * length];
  }
  if (tool === 'rect' && draft?.corner) {
    const [cu, cv] = draft.corner, su = cursor[0] >= cu ? 1 : -1, sv = cursor[1] >= cv ? 1 : -1;
    if (variants.rect === 'centre') {      // the typed width and height are the whole rectangle; the preview takes the half from the centre
      const du = positive(first) ? first / 2 : Math.abs(cursor[0] - cu), dv = positive(second) ? second / 2 : Math.abs(cursor[1] - cv);
      return [cu + su * du, cv + sv * dv];
    }
    return [positive(first) ? cu + su * first : cursor[0], positive(second) ? cv + sv * second : cursor[1]];
  }
  if (tool === 'circle' && draft?.center?.at) {
    if (!positive(first)) return null;
    const c = draft.center.at, u = unitFrom(c, cursor), r = circleBy(variants) === 'diameter' ? first / 2 : first;      // SK-062: a typed diameter
    return [c[0] + u[0] * r, c[1] + u[1] * r];
  }
  if (tool === 'point' || tool === 'spline') {      // X or Y alone: the other still follows the pointer
    return typedPoint(tool, draft, [has(first) ? first : cursor[0], has(second) ? second : cursor[1]], cursor, variants);
  }
  const sweeping = tool === 'arc' && variants.arc === 'centre' && Boolean(draft?.start);
  if (sweeping ? !(first > 0 && first < 360) : !positive(first)) return null;
  const point = typedPoint(tool, draft, [first], cursor, variants);
  return point && point.every(has) ? point : null;
}

// The typed box stays where typing started (`at`, screen pixels in the editor): it followed the pointer, so moving the pointer to aim the
// line slid the box from under the eye. Kept inside the drawing (`size` its width and height), as before.
export const typedBoxSpot = (at, size) => ({ left: Math.min((at?.x ?? 100) + 16, size.w - 230), top: Math.min((at?.y ?? 100) + 16, size.h - 112) });

// Tab and Shift+Tab go round the typed boxes (Length, Angle, Length...) and do not leave for the rest of the page.
export function typedTab(event) {
  if (event.key !== 'Tab') return;
  const boxes = [...(event.currentTarget?.form?.querySelectorAll('.sk-step-field > input') || [])];
  const index = boxes.indexOf(event.currentTarget);
  if (boxes.length < 2 || index < 0) return;
  event.preventDefault();
  const next = boxes[(index + (event.shiftKey ? -1 : 1) + boxes.length) % boxes.length];
  next.focus(); next.select?.();
}
