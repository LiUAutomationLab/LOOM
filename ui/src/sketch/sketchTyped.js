// Typing values where you draw (as SolidWorks' on-screen numeric input and SolidCraft's typed values do): which boxes a tool takes at each stage, where a typed size
// puts the next point, the live readout beside the pointer, and stepping a number with the arrow keys. Pure, so it is tested without a browser (ui/test-sketch-typed.mjs).

const MM = 'mm';
const unitFrom = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy); return l < 1e-12 ? [1, 0] : [dx / l, dy / l]; };

import { arcThrough, turnOf } from './sketchModel.js';
import { tangentArcFrom } from './sketchInput.js';
import { relativeDegrees } from './sketchRelAngle.js';
import { angleShown, displayUnit, lengthValue } from '../format.js';
import { getValues } from '../settings.js';

// Audit SK-062 (2026-12-08): a centre circle is typed and read out by its radius (SolidWorks) or its diameter (Fusion, Onshape), as Preferences
// > Sketch editing says (sketch.circleTyped). `variants.circleSize` overrides it (the tests).
export function circleBy(variants = {}) {
  if (variants?.circleSize) return variants.circleSize;
  try { return getValues()['sketch.circleTyped'] === 'diameter' ? 'diameter' : 'radius'; } catch { return 'radius'; }
}

// The sweep of an arc about `centre` from `from` to `to`, in degrees (0 to 360), counter-clockwise unless `cw`.
const sweepOf = (centre, from, to, cw = false) => {
  const turn = (Math.atan2(to[1] - centre[1], to[0] - centre[0]) - Math.atan2(from[1] - centre[1], from[0] - centre[0])) * 180 / Math.PI, ccw = ((turn % 360) + 360) % 360;
  return cw ? (360 - ccw) % 360 : ccw;
};

// The boxes a tool takes now, given the shape being drawn (`draft`), or null when nothing can be typed yet.
// Each box: { label, unit }. The first one opens on the first digit typed.
// `display` (the document's units, format.js): the hint in an empty box names that unit, the one a bare number is read in (audit X-002).
export function typedFields(tool, variants = {}, draft = null, display) {
  const fields = typedFieldsMm(tool, variants, draft), unit = displayUnit(display);
  return fields && unit !== MM ? fields.map(field => ({ ...field, unit: field.unit.replace(/^mm\b/, unit) })) : fields;
}
function typedFieldsMm(tool, variants, draft) {
  if ((tool === 'line' || tool === 'axis') && draft?.start) return [{ label: 'Length', unit: MM }, { label: 'Angle', unit: tool === 'line' && draft.start?.name ? 'degrees, optional; r30: from the last line' : 'degrees, optional' }];
  if (tool === 'rect' && draft?.corner) return [{ label: 'Width', unit: MM }, { label: 'Height', unit: 'mm, optional' }];
  if (tool === 'circle' && draft?.center) return [{ label: circleBy(variants) === 'diameter' ? 'Diameter' : 'Radius', unit: MM }];
  if (tool === 'polygon' && draft?.center) return [{ label: 'Radius', unit: 'mm, centre to corner' }];
  if (tool === 'slot' && draft?.first && !draft.second) return [{ label: 'Length', unit: 'mm, between the end centres' }];
  if (tool === 'slot' && draft?.second) return [{ label: 'Width', unit: 'mm, across the slot' }];
  if (tool === 'ellipse' && draft?.center && !draft.major) return [{ label: 'Major radius', unit: MM }];
  if (tool === 'ellipse' && draft?.major) return [{ label: 'Minor radius', unit: MM }];
  if (tool === 'arc' && variants.arc === 'centre' && draft?.centre && !draft.start) return [{ label: 'Radius', unit: 'mm, centre to start' }];
  if (tool === 'arc' && variants.arc === 'centre' && draft?.start) return [{ label: 'Sweep', unit: 'degrees, counter-clockwise from the start' }];
  if (tool === 'arc' && variants.arc !== 'centre' && variants.arc !== 'tangent' && draft?.a && !draft.b) return [{ label: 'Chord', unit: 'mm, between the two ends' }];
  if (tool === 'spline') return [{ label: 'X', unit: 'mm from the origin' }, { label: 'Y', unit: 'mm from the origin' }];      // a fit point, or a control point of a control-point spline
  if (tool === 'point' && !draft) return [{ label: 'X', unit: 'mm from the origin' }, { label: 'Y', unit: 'mm from the origin' }];
  return null;
}

// Tools that carry the typed size to the point the next click would have made: the same click then runs with that point, so the shape comes out as if it had been
// clicked there exactly. (Line, rectangle and circle add their dimension as well and keep their own path.) Returns the world point, or null for a tool of the older path.
// `sizes` are numbers in metres (the point: x and y), `cursor` is where the pointer is, which gives the direction and the side.
export function typedPoint(tool, draft, sizes, cursor, variants = {}) {
  if (!draft && tool === 'point') return Number.isFinite(sizes[0]) && Number.isFinite(sizes[1]) ? [sizes[0], sizes[1]] : null;
  const along = (from, length) => { const u = unitFrom(from, cursor); return [from[0] + u[0] * length, from[1] + u[1] * length]; };
  const across = (from, to, offset) => {      // `offset` square to the line from-to, on the side the pointer is on
    const u = unitFrom(from, to), n = [-u[1], u[0]], side = ((cursor[0] - from[0]) * n[0] + (cursor[1] - from[1]) * n[1]) >= 0 ? 1 : -1;
    return [(from[0] + to[0]) / 2 + n[0] * offset * side, (from[1] + to[1]) / 2 + n[1] * offset * side];
  };
  if (tool === 'spline') return Number.isFinite(sizes[0]) && Number.isFinite(sizes[1]) ? [sizes[0], sizes[1]] : null;
  if (tool === 'arc' && variants.arc === 'centre' && draft?.centre && !draft.start) return along(draft.centre.at, sizes[0]);
  if (tool === 'arc' && variants.arc === 'centre' && draft?.start) {      // `sizes[0]` is the sweep in degrees (not metres)
    const c = draft.centre.at, s = draft.start.at, r = Math.hypot(s[0] - c[0], s[1] - c[1]), from = Math.atan2(s[1] - c[1], s[0] - c[0]), turn = from + sizes[0] * Math.PI / 180;
    return Number.isFinite(turn) && r > 1e-12 ? [c[0] + r * Math.cos(turn), c[1] + r * Math.sin(turn)] : null;
  }
  if (tool === 'arc' && draft?.a && !draft.b) return along(draft.a.at, sizes[0]);
  if (tool === 'polygon' && draft?.center) return along(draft.center.at, sizes[0]);
  if (tool === 'slot' && draft?.first && !draft.second) return along(draft.first.at, sizes[0]);
  if (tool === 'slot' && draft?.second) return across(draft.first.at, draft.second.at, sizes[0] / 2);
  if (tool === 'ellipse' && draft?.center && !draft.major) return along(draft.center.at, sizes[0]);
  if (tool === 'ellipse' && draft?.major) {
    const c = draft.center.at, u = unitFrom(c, draft.major), n = [-u[1], u[0]], side = ((cursor[0] - c[0]) * n[0] + (cursor[1] - c[1]) * n[1]) >= 0 ? 1 : -1;
    return [c[0] + n[0] * sizes[0] * side, c[1] + n[1] * sizes[0] * side];
  }
  return null;
}

// The readout shows the document's units and decimals (audit SK-007); without them millimetres to 1 decimal, as before.
const READOUT = { units: MM, decimals: 1 };

// The live readout beside the pointer while a shape is drawn: what a typed value would set. Returns text or null.
export function liveReadout(tool, variants = {}, draft = null, world = null, display = READOUT) {
  if (!world) return null;
  const fmt = metres => lengthValue(metres, display), deg = degrees => angleShown(degrees, { decimals: Math.min(1, display?.decimals ?? 1) });
  if ((tool === 'line' || tool === 'axis') && draft?.start?.at && !draft.arcMode) {
    const [a] = [draft.start.at], dx = world[0] - a[0], dy = world[1] - a[1], length = Math.hypot(dx, dy);
    if (length < 1e-9) return null;
    if (draft.relativeTo) return `${fmt(length)}  ∠ ${deg(relativeDegrees(draft.relativeTo, [dx, dy]))} from the last line`;      // audit SK-068
    const shown = deg(turnOf(dx, dy));
    return `${fmt(length)}  ∠ ${shown === deg(360) ? deg(0) : shown}`;      // a hair below level reads 0, not 360 (GAP-024)
  }
  if (tool === 'rect' && draft?.corner) {
    const w = Math.abs(world[0] - draft.corner[0]), h = Math.abs(world[1] - draft.corner[1]), centred = variants.rect === 'centre';
    return w < 1e-9 && h < 1e-9 ? null : `${fmt(centred ? 2 * w : w)} × ${fmt(centred ? 2 * h : h)}`;
  }
  const arcText = (r, degrees) => `R ${fmt(r)}  ∠ ${deg(degrees)}`;
  if (tool === 'arc' && variants.arc !== 'centre' && draft?.a?.at && draft?.b?.at) {      // the three-point arc: its radius and how far it sweeps, while the third point moves
    const shape = arcThrough(draft.a.at, draft.b.at, world);
    return shape ? arcText(Math.hypot(draft.a.at[0] - shape.center[0], draft.a.at[1] - shape.center[1]), sweepOf(shape.center, draft.a.at, draft.b.at, shape.cw)) : null;
  }
  if (tool === 'arc' && variants.arc === 'centre' && draft?.centre?.at && draft?.start?.at) {
    const r = Math.hypot(draft.start.at[0] - draft.centre.at[0], draft.start.at[1] - draft.centre.at[1]);
    return r < 1e-9 ? null : arcText(r, sweepOf(draft.centre.at, draft.start.at, world));
  }
  if (tool === 'line' && draft?.arcMode && draft.startAt && draft.tangent) {       // the tangent arc of the line tool
    const shape = tangentArcFrom(draft.startAt, draft.tangent, world);
    return shape ? arcText(shape.radius, sweepOf(shape.centre, draft.startAt, world, shape.cw)) : null;
  }
  const radius = from => { const r = Math.hypot(world[0] - from[0], world[1] - from[1]); return r < 1e-9 ? null : r; };
  if (tool === 'circle' && draft?.center?.at && circleBy(variants) === 'diameter') { const r = radius(draft.center.at); return r && `Ø ${fmt(2 * r)}`; }
  if ((tool === 'circle' && draft?.center?.at) || (tool === 'polygon' && draft?.center?.at)) { const r = radius(draft.center.at); return r && `R ${fmt(r)}`; }
  if (tool === 'slot' && draft?.first?.at && !draft.second) { const l = radius(draft.first.at); return l && `L ${fmt(l)}`; }
  if (tool === 'slot' && draft?.second) {
    const a = draft.first.at, b = draft.second.at, u = unitFrom(a, b), half = Math.abs((world[0] - a[0]) * -u[1] + (world[1] - a[1]) * u[0]);
    return half < 1e-9 ? null : `W ${fmt(2 * half)}`;
  }
  if (tool === 'ellipse' && draft?.center?.at && !draft.major) { const r = radius(draft.center.at); return r && `a ${fmt(r)}`; }
  if (tool === 'ellipse' && draft?.major) {
    const c = draft.center.at, u = unitFrom(c, draft.major), b = Math.abs((world[0] - c[0]) * -u[1] + (world[1] - c[1]) * u[0]);
    return b < 1e-9 ? null : `b ${fmt(b)}`;
  }
  return null;
}

// A number in a box stepped up or down: "45 mm" to "46 mm", "30" to "31", "12.5 mm" down by 0.1 to "12.4 mm". Text that is not a plain number with an optional unit (a
// parameter name, an expression) is left as it is. `direction` is 1 or -1; `step` the amount in the box's own unit.
// A new parameter ("height = 120 mm") steps its value; an empty box steps from 0 (the step buttons on an empty X box give 1 or -1); ".5" reads as 0.5.
export function stepText(text, direction, step = 1) {
  const raw = String(text ?? '');
  if (!raw.trim()) return String(Number((direction * step).toFixed(6)));
  const found = /^(\s*[A-Za-z_][\w.]*\s*=\s*)?\s*(-?(?:\d+(?:\.\d*)?|\.\d+))\s*([A-Za-z°]*)\s*$/.exec(raw);
  if (!found) return text;
  const next = Number((Number(found[2]) + direction * step).toFixed(6));
  return (found[1] ? found[1].trimStart() : '') + (found[3] ? `${next} ${found[3]}` : String(next));
}
// The step for a key or a step button: `base` (1, or the Preferences step: design.stepSize, audit SK-023), ten times with Shift, a tenth with Alt.
export const stepFor = (event, base = 1) => Number(((event.shiftKey ? 10 : event.altKey ? 0.1 : 1) * (base > 0 ? base : 1)).toFixed(6));
// The wheel over a focused value field steps it, up is more (audit SK-023). A field not being typed in lets the wheel go on to the drawing
// (zoom), so moving the pointer across a box never changes a value by surprise. Returns the new text, or null when the wheel is not for the field.
export function wheelStep(event, text, base = 1, focused = true) {
  if (!focused || !event.deltaY) return null;
  return stepText(text, event.deltaY < 0 ? 1 : -1, stepFor(event, base));
}
// Whether a key pressed while drawing opens the typed boxes (`fields`, from typedFields): a digit or a point; a minus sign too when the first
// box is a coordinate (X of a point or a spline point can be below zero; a size cannot).
export const opensTyped = (key, fields) => Boolean(fields) && (/^[0-9.]$/.test(key) || (key === '-' && fields[0]?.label === 'X'));
