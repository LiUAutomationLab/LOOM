// The sizes of the model drawn on it as dimension lines (audit DM-102, DM-103): each feature's own sizes between the places they measure, and the lengths of its sketch.
// The places come from the build's trace (every step's inputs as they were worked out), so a size a parameter drives is drawn where it really is. Pure functions:
// useModelDimensions.js feeds them to viewDimensions.js.
import { dressed } from './toleranceText.js';
import { formatValue } from './analysisPanelModel.js';
import { lengthShown } from './format.js';
import { keptReading } from './keepMeasurement.js';

const add = (a, b, times = 1) => a.map((c, i) => c + b[i] * times);
const sub = (a, b) => add(a, b, -1);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = v => { const n = Math.hypot(...(v || [])); return n > 1e-12 ? v.map(c => c / n) : null; };
const at = value => (Array.isArray(value?.coordinates) ? value.coordinates : null);
const finite = value => typeof value === 'number' && Number.isFinite(value);
const across = axis => unit(cross(axis, Math.abs(axis[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0]));
const AXES = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];

const EXTRUDES = new Set(['Extrude', 'ExtrudeClosedProfile', 'ExtrudeCut', 'ExtrudeSymmetric', 'ExtrudeTwoSides', 'ExtrudeThin', 'ExtrudeDrafted']);

/** Each top-level step's inputs from the build's trace: { module: { class, inputs } }. */
export function stepInputs(trace = []) {
  const out = {};
  for (const entry of trace || []) {
    const path = String(entry?.instance_path || '').split('.');
    if (path.length === 2 && !(path[1] in out)) out[path[1]] = { class: String(entry.class || '').split('.').pop(), inputs: entry.inputs || {}, outputs: entry.outputs || {} };
  }
  return out;
}

/** The size lines of one step: [{ field, from, to, value (metres), sign: '' | 'Ø' | 'R' }] in model metres. [] for a step whose sizes have no place to be drawn. */
export function sizeLines(cls, inputs = {}, outputs = null) {
  const i = inputs, rows = [];
  const line = (field, from, to, sign = '', value = null) => { const length = Math.hypot(...sub(to, from)); if (length > 1e-9) rows.push({ field, from, to, value: value ?? length, sign }); };
  if (cls === 'Box' && at(i.corner)) {
    const size = [i.sizeX, i.sizeY, i.sizeZ];
    if (!size.every(finite)) return rows;
    const low = i.anchor === 'centre' ? sub(at(i.corner), size.map(c => c / 2)) : at(i.corner);
    ['sizeX', 'sizeY', 'sizeZ'].forEach((field, k) => line(field, low, add(low, AXES[k], size[k])));
  } else if (cls === 'Sphere' && at(i.center)) {
    const diameter = i.diameter > 0, r = diameter ? i.diameter / 2 : i.radius;
    if (finite(r)) diameter ? line('diameter', add(at(i.center), [-r, 0, 0]), add(at(i.center), [r, 0, 0]), 'Ø') : line('radius', at(i.center), add(at(i.center), [r, 0, 0]), 'R');
  } else if (cls === 'CylinderAt' || cls === 'Cylinder') {
    const from = cls === 'Cylinder' ? at(i.axis?.startPoint) : at(i.base), end = cls === 'Cylinder' && at(i.axis?.endPoint);
    const way = end ? unit(sub(end, from || [0, 0, 0])) : { X: AXES[0], Y: AXES[1], Z: AXES[2], vector: unit([i.dx, i.dy, i.dz].map(Number)) }[i.direction];
    if (!from || !way) return rows;
    const height = finite(i.height) && i.height !== 0 ? i.height : end ? Math.hypot(...sub(end, from)) : 0, side = across(way);
    const diameter = i.diameter > 0, r = diameter ? i.diameter / 2 : i.radius;
    if (height) line('height', from, add(from, way, height), '', Math.abs(height));
    if (finite(r)) diameter ? line('diameter', add(from, side, -r), add(from, side, r), 'Ø') : line('radius', from, add(from, side, r), 'R');
  } else if (cls === 'Torus' && at(i.center) && finite(i.majorRadius) && i.directionFrom === 'xyz') {
    const way = unit([i.nx, i.ny, i.nz].map(Number)), side = way && across(way);
    if (side) { const ring = add(at(i.center), side, i.majorRadius); line('majorRadius', at(i.center), ring, 'R'); line('minorRadius', ring, add(ring, side, i.minorRadius), 'R'); }
  } else if (EXTRUDES.has(cls)) {
    const first = at(i.profile?.points?.[0]), normal = unit(i.plane?.normal || i.profile?.normal);
    if (!first || !normal || !finite(i.distance)) return rows;
    const way = i.flip === true ? normal.map(c => -c) : normal, start = add(first, normal, cls === 'ExtrudeClosedProfile' ? Number(i.startOffset) || 0 : i.from === 'offset' ? Number(i.fromOffset) || 0 : 0);
    const end = i.end ?? (cls === 'ExtrudeSymmetric' ? 'mid plane' : 'blind');
    if (i.from === 'plane' || i.from === 'vertex' || i.from === 'surface') return rows;
    if (end === 'mid plane') line('distance', add(start, way, -i.distance / 2), add(start, way, i.distance / 2));
    else if (end === 'blind') line('distance', start, add(start, way, i.distance), '', Math.abs(i.distance));
    if (finite(i.distance2) && (i.end2 === 'blind' || cls === 'ExtrudeTwoSides')) line('distance2', start, add(start, way, -i.distance2));
  } else if (outputs?.solid?.build?.kind === 'mate') {      // a mate's or joint's offset and angle (DM-130), from where the build put the part: the same in the parent's own frame
    const { to_origin: from, to_axis: way, offset } = outputs.solid.build, field = 'distance' in i ? 'distance' : 'offset';
    if (!Array.isArray(from) || !Array.isArray(way)) return rows;
    if (field in i && Math.abs(offset) > 1e-9) line(field, from, add(from, way, offset));
    const low = finite(i.offsetMin) && i.offsetMin > -999 ? i.offsetMin : null, high = finite(i.offsetMax) && i.offsetMax < 999 ? i.offsetMax : null;      // DM-129: how far it may slide; 1000 m means no limit
    if (low !== null || high !== null) rows.push({ field: high === null ? 'offsetMin' : 'offsetMax', from: add(from, way, low ?? Math.min(offset || 0, high)), to: add(from, way, high ?? Math.max(offset || 0, low)), value: 0, sign: '', range: [low, high] });
    if (finite(i.angle) && Math.abs(i.angle) > 1e-9) rows.push({ field: 'angle', from, to: from, value: i.angle, sign: '', angle: true });
  } else if (cls === 'Constrain') {      // a Mate's distance, from the parent's face to the part's, where the part ended up; its angle at the face it was given to
    const kind = String(i.kind || ''), held = outputs?.solid?.mated?.at(-1);
    if (['distance', 'flush'].includes(kind) && finite(i.distance) && Math.abs(i.distance) > 1e-9 && Array.isArray(held?.at) && Array.isArray(held.target_axis)) {
      const way = (kind === 'flush') !== (i.flip === true) ? held.target_axis : held.target_axis.map(c => -c);      // the way the parent's face looks
      line('distance', add(held.at, way, -i.distance), held.at, '', Math.abs(i.distance));
    } else if (kind === 'angle' && finite(i.angle) && i.toFrame !== 'parent' && at(i.toPoint)) rows.push({ field: 'angle', from: at(i.toPoint), to: at(i.toPoint), value: i.angle, sign: '', angle: true });
  } else if (cls === 'HoleAtPoints') {
    for (const pick of (i.at || []).slice(0, 1)) {      // one diameter is the size of them all
      const point = at(pick), way = unit(pick?.direction || pick?.normal) || AXES[2];
      if (!point || !finite(i.diameter)) continue;
      const side = across(way);
      line('diameter', add(point, side, -i.diameter / 2), add(point, side, i.diameter / 2), 'Ø');
      if (i.depth > 0) line('depth', point, add(point, way, -i.depth));
    }
  } else if (cls === 'RevolveProfile' || cls === 'RevolveCut') {      // the angle, as an arc through the point of the profile farthest from the axis
    const foot = at(i.axis?.startPoint), way = unit(sub(at(i.axis?.endPoint) || [0, 0, 0], foot || [0, 0, 0]));
    if (!foot || !way || !finite(i.angle) || Math.abs(i.angle) > 2 * Math.PI - 1e-6) return rows;
    const arms = (i.profile?.points || []).map(at).filter(Boolean).map(p => { const t = dot(sub(p, foot), way), centre = add(foot, way, t); return { centre, arm: sub(p, centre) }; });
    const far = arms.reduce((best, row) => (best && Math.hypot(...best.arm) >= Math.hypot(...row.arm) ? best : row), null);
    if (!far || Math.hypot(...far.arm) < 1e-9) return rows;
    const side = cross(way, far.arm), path = Array.from({ length: 25 }, (_, k) => { const turn = i.angle * k / 24; return add(add(far.centre, far.arm, Math.cos(turn)), side, Math.sin(turn)); });
    rows.push({ field: 'angle', from: path[0], to: path[24], path, value: i.angle, sign: '', angle: true });
  } else if (cls === 'ShellSolid') {      // the wall, at the first face clicked open
    const point = at((i.at || [])[0]);
    if (point && finite(i.thickness)) rows.push({ field: 'thickness', from: point, to: point, value: i.thickness, sign: 'wall ' });
  } else if (cls === 'FilletEdges' || cls === 'ChamferEdges') {
    const point = at((i.at || [])[0]), field = cls === 'FilletEdges' ? 'radius' : 'distance';
    if (point && finite(i[field])) rows.push({ field, from: point, to: point, value: i[field], sign: field === 'radius' ? 'R' : '' });
  }
  return rows;
}

/** The middle of the body a step made, from the build: a plain length is drawn off the side of the body away from it. */
export function bodyCentre(outputs) {
  const box = Object.values(outputs || {}).map(value => value?.bounds).find(bounds => Array.isArray(bounds) && bounds.length === 6 && bounds.every(finite));
  return box ? [0, 1, 2].map(k => (box[k] + box[k + 3]) / 2) : null;
}

// A mate's record as the last step that carries it has it: a later mate of the same part moves it.
function whereNow(steps, outputs) {
  const held = outputs?.solid?.mated?.at(-1);
  if (!held?.id) return outputs;
  const last = Object.values(steps).map(step => (step.outputs?.solid?.mated || []).find(row => row.id === held.id)).filter(Boolean).at(-1);
  return last && last !== held ? { ...outputs, solid: { ...outputs.solid, mated: [last] } } : outputs;
}

/** The label of one size: "depth = 20 mm" when a parameter gives it, with its tolerance when the parameter has one. */
export function sizeLabel(row, module, parameters = [], display) {
  if (row.range) return row.range[0] === null ? `at most ${lengthShown(row.range[1], display)}` : row.range[1] === null ? `at least ${lengthShown(row.range[0], display)}` : `${lengthShown(row.range[0], display)} to ${lengthShown(row.range[1], display)}`;
  const shown = row.angle ? `${Number((row.value * 180 / Math.PI).toFixed(display?.decimals ?? 2))}°` : `${row.sign || ''}${lengthShown(row.value, display)}`, name = /^inputs\.(\w+)$/.exec(String(module?.bindings?.[row.field] ?? '').trim())?.[1];
  const held = name && parameters.find(item => item.name === name);
  return `${name ? `${name} = ` : ''}${dressed(shown, held?.tolerance ? { tol: held.tolerance } : null)}`;
}

/** The lines of the steps to show. `mode`: 'all', 'feature' (the step or steps `selected` and the sketch it is made from) or 'none'. */
export function modelDimensionItems({ modules = [], trace = [], parameters = [], display, mode = 'none', selected = '' }) {
  const steps = stepInputs(trace), items = [];
  for (const module of modules) {      // a kept measurement (DM-121, DM-131) is drawn in every mode: that is what keeping it is for. In brackets, as a size that only reads.
    const { class: cls, outputs } = steps[module.name] || {};
    if (cls !== 'MeasuredValue' || module.suppressed || !at(outputs.start)) continue;
    const text = keptReading(outputs, (value, unit) => unit === 'm' ? lengthShown(value, display) : formatValue(value, unit, display?.units || 'mm', display?.decimals ?? 2));
    if (text) items.push({ from: at(outputs.start), to: at(outputs.end) || at(outputs.start), module: module.name, field: 'distance', label: `(${text})` });
  }
  if (mode === 'none') return items;
  for (const module of modules) {
    if (module.suppressed || !steps[module.name] || (mode === 'feature' && ![].concat(selected).includes(module.name))) continue;
    const outputs = whereNow(steps, steps[module.name].outputs), centre = bodyCentre(outputs);
    for (const row of sizeLines(steps[module.name].class, steps[module.name].inputs, outputs)) items.push({ from: row.from, to: row.to, ...(row.path ? { path: row.path } : {}), module: module.name, field: row.field, key: `f:${row.field}`,
      ...(centre && !row.sign && !row.angle && !row.range ? { centre } : {}), label: sizeLabel(row, module, parameters, display) });
  }
  return items;
}

/** The words of a size the drawing engine asks for (DM-146): its own text, which is in millimetres, or the length in the units on screen when it has no tolerance. */
export const schemeLabel = (row, display) => (/^[\d.]+$/.test(row.label) ? lengthShown(Math.hypot(...row.to.map((value, axis) => value - row.from[axis])), display) : `${row.label} mm`);

/** The notes on the model: the callout of each hole (DM-145), the datums and tolerance frames (DM-142, DM-143) and the surface finishes (DM-144), each a leader
 * from its face. Holes of one callout on one part are written once, with how many there are. */
export function modelNoteItems(meshes = [], shown = {}) {
  const items = [];
  for (const mesh of meshes || []) {
    const spread = mesh?.vertices?.length ? reachOf(mesh.vertices) : 0.05, away = Math.max(spread * 0.12, 0.004);
    const leader = (point, facing, label, turn = 0) => {
      const lean = Math.abs(facing[2]) > 0.7 ? [0.6, 0.35, 0] : [0, 0, 0.6];
      items.push({ from: point, to: point.map((c, i) => c + away * (1 + turn * 0.6) * (facing[i] + lean[i])), label, note: true });
    };
    if (shown.tolerances || shown.finishes) (mesh?.face_marks || []).forEach((mark, index) => {
      if (mark.kind === 'finish' ? shown.finishes : shown.tolerances) leader(mark.point, mark.facing || [0, 0, 1], mark.kind === 'finish' ? `\u221a ${mark.text}${mark.process ? ` ${mark.process}` : ''}` : mark.kind === 'datum' ? `[${mark.text}]` : `[ ${mark.text} ]`, index % 3);
    });
    if (shown.holes) {
      const groups = new Map();
      for (const hole of mesh?.holes || []) if (hole.callout && hole.position) groups.set(hole.callout, [...(groups.get(hole.callout) || []), hole]);
      for (const [text, holes] of groups) leader(holes[0].position, (holes[0].direction || [0, 0, -1]).map(c => -c), `${holes.length > 1 ? `${holes.length}x ` : ''}${text}`);
    }
  }
  return items;
}

/** The size of a mesh: the diagonal of its box, from a flat list of numbers or a list of points. */
function reachOf(vertices) {
  const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity], flat = typeof vertices[0] === 'number';
  for (let i = 0; i < vertices.length; i += flat ? 3 : 1) for (let k = 0; k < 3; k += 1) { const c = flat ? vertices[i + k] : vertices[i][k]; if (c < low[k]) low[k] = c; if (c > high[k]) high[k] = c; }
  const d = Math.hypot(...high.map((c, k) => c - low[k]));
  return Number.isFinite(d) ? d : 0.05;
}

/** The sketches whose lengths are drawn too: all that are built, or the selected one, or the one the selected feature is made from. */
export function sketchesShown(modules = [], mode = 'none', selected = '') {
  const sketches = modules.filter(module => !module.suppressed && /Sketches\.Sketch$/.test(module.class || ''));
  if (mode !== 'feature') return mode === 'all' ? sketches : [];
  const names = [].concat(selected), texts = modules.filter(module => names.includes(module.name)).flatMap(module => Object.values(module.bindings || {}).map(String));
  return sketches.filter(sketch => names.includes(sketch.name) || texts.some(text => new RegExp(`(?<![\\w.])${sketch.name}\\.(?:profile|profiles|region|path)\\b`).test(text)));
}
