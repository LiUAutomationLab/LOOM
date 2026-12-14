// F10: drag a flat face along its normal and the model changes. The drag never touches geometry: on release it writes one line of MT, a Press pull
// (Geometry.Operations.PressPullFaces: solid, at = [Pick(point, normal)], distance), or, when the newest feature is already a Press pull of this very face,
// edits that feature's distance (so dragging the same face again is one feature, not a pile of them). Pure functions, tested in test-face-drag.mjs.
// Since Instant3D (audit PF-015) this is the fallback: a face whose maker has a size that moves it (an Extrude's distance) has that size edited
// instead (instant3d.js featureDragEdit, wired in useInstant3D.js).
import { parseDirectedPicks, pickToken, lengthMetres, lengthText } from './moduleCommands.js';

export const FACE_DRAG_CLASS = 'Geometry.Operations.PressPullFaces';
const PLANE_TOLERANCE = 2e-5;   // metres: a pick lies on the face's plane to within this (the view's mesh is single precision)
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = v => { const n = Math.hypot(...v); return n > 0 ? v.map(x => x / n) : null; };

// The newest feature, when it is a Press pull that moved exactly this face: one pick, the same normal, and the pick's plane carried by its own distance lies where the
// face is now. `solid` is what a new feature on this body reads (`moved.solid`); it must be the newest module's output, so the face seen is the one that module made.
export function lastFaceMove(modules, solid, point, direction, units = 'm') {
  const live = (modules || []).filter(row => row && !row.suppressed);
  const last = live[live.length - 1], normal = unit(direction || []);
  if (!last || !normal || String(last.class || '').split('.').pop() !== 'PressPullFaces' || solid !== `${last.name}.solid`) return null;
  const bindings = last.bindings || {};
  if (String(bindings.selector ?? '').trim().replace(/^""$/, '') || String(bindings.edgeAt ?? '').replace(/[\s[\]]/g, '')) return null;   // other faces or edges also move: not a single-face move
  const picks = parseDirectedPicks(bindings.at);
  if (!picks || picks.length !== 1) return null;
  const before = unit(picks[0].direction), moved = lengthMetres(bindings.distance ?? '5 mm', [], units);
  if (!before || moved === null || dot(before, normal) < 0.9999) return null;
  const plane = dot(before, picks[0].point) + moved;   // where that face stands now, along its normal
  return Math.abs(dot(before, point) - plane) <= PLANE_TOLERANCE ? { module: last, distance: moved } : null;
}

// The command that records a face drag. `drag`: { solid, point, direction (metres, model axes), metres (signed, along the outward normal) }.
// Returns { command, params } or null when there is nothing to write (a zero drag, no solid to move).
export function faceDragCommand(modules, drag, { units = 'm', decimals = 2 } = {}) {
  const { solid, point, direction, metres } = drag || {};
  const normal = unit(direction || []);
  if (!solid || !point || !normal || !Number.isFinite(metres) || Math.abs(metres) < 1e-9) return null;
  const again = lastFaceMove(modules, solid, point, normal, units);
  if (again) return { command: 'module.edit', params: { name: again.module.name, bindings: { distance: lengthText(again.distance + metres, units, decimals) } } };
  return { command: 'module.insert', params: { class: FACE_DRAG_CLASS, expose: true,
    bindings: { solid, at: `[${pickToken(point, normal)}]`, distance: lengthText(metres, units, decimals), selector: '""' } } };
}

// A dragged distance steps in whole `step` metres unless Alt frees it; another face of the model within `reach` wins over the step.
export function snapFaceDistance(metres, { stops = [], reach = 0, step = 0.0005, free = false } = {}) {
  if (!Number.isFinite(metres) || free) return metres;
  let best = null;
  for (const stop of stops) if (Math.abs(stop - metres) <= reach && (best === null || Math.abs(stop - metres) < Math.abs(best - metres))) best = stop;
  if (best !== null) return best;
  return step > 0 ? Math.round(metres / step) * step : metres;
}

// Instant3D's ruler (audit PF-015, 2026-12-08): ticks along a face's arrow while it is dragged, from the face (0) to the dragged distance, so the
// distance can be read off as in SolidWorks. `from`: the arrow's foot in pixels; `perMetre`: pixels moved along the screen per metre along the arrow
// ([dx, dy]); `metres`: the signed distance dragged. The tick step is the smallest of 0.5, 1, 2, 5 mm ... that leaves `minGap` pixels between ticks;
// every fifth tick is longer, every tenth longer still. Returns the SVG path ('' when there is nothing to draw).
const RULER_STEPS = [0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10];
export function rulerPath(from, perMetre, metres, { minGap = 6, maxTicks = 400 } = {}) {
  const scale = Math.hypot(perMetre?.[0] || 0, perMetre?.[1] || 0);
  if (!Array.isArray(from) || !(scale > 0) || !Number.isFinite(metres) || Math.abs(metres) < 1e-9) return '';
  const step = RULER_STEPS.find(size => size * scale >= minGap) ?? RULER_STEPS[RULER_STEPS.length - 1];
  const count = Math.min(maxTicks, Math.floor(Math.abs(metres) / step + 1e-6)), sign = Math.sign(metres);
  const ux = perMetre[0] / scale, uy = perMetre[1] / scale, px = -uy, py = ux;
  const parts = [];
  for (let i = 0; i <= count; i++) {
    const along = i * step * sign * scale, x = from[0] + ux * along, y = from[1] + uy * along, size = i % 10 === 0 ? 8 : i % 5 === 0 ? 5.5 : 3;
    parts.push(`M${(x - px * size).toFixed(1)} ${(y - py * size).toFixed(1)}L${(x + px * size).toFixed(1)} ${(y + py * size).toFixed(1)}`);
  }
  return parts.join('');
}
