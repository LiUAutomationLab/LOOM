// Orbs for a feature pattern (docs/FEATURE_IMPROVEMENT_LIST.md F-m): while a pattern's panel is open, the 3D view shows a small orb at every instance;
// clicking one toggles that instance in the pattern's skip list. Pure helpers, no DOM: where the instances are (from the values typed in the panel),
// and how a click rewrites the skip text. ThreeWireframe draws the orbs, ModuleForm sends the points and takes the clicks.
import { lengthMetres } from './moduleCommands.js';

// class -> the kind of layout, and the field that holds the skipped instance numbers.
const PATTERN_ORBS = {
  LinearFeaturePattern: { kind: 'linear', skip: 'skip', feature: 'feature' },
  CircularFeaturePattern: { kind: 'circular', skip: 'skip', feature: 'feature' },
  RectangularPattern: { kind: 'rectangular', skip: 'skipInstances', feature: 'solid', oldSkip: 'skip' },
};
export const patternOrbsFor = className => PATTERN_ORBS[String(className || '').split('.').pop()] || null;

// "[1, 3]" -> [1, 3]; "" or "[]" -> []; anything else (an expression) -> null: the orbs then only show.
export function skipList(text) {
  const value = String(text ?? '').trim();
  if (!value || value === '[]') return [];
  const match = /^\[\s*(-?\d+(?:\s*,\s*-?\d+)*)\s*\]$/.exec(value);
  return match ? match[1].split(',').map(part => parseInt(part, 10)) : null;
}
// The skip list as the field's text: sorted, no duplicates; empty when nothing is left.
export const skipText = list => {
  const items = [...new Set(list)].sort((a, b) => a - b);
  return items.length ? `[${items.join(', ')}]` : '';
};
// The field text after instance `index` is clicked; null when it cannot change (the original, 0, stays; an expression cannot be edited by a click).
export function toggleInstance(text, index) {
  if (!Number.isInteger(index) || index < 1) return null;
  const list = skipList(text);
  if (!list) return null;
  return skipText(list.includes(index) ? list.filter(item => item !== index) : [...list, index]);
}
// The old "column,row" strings of RectangularPattern's `skip` (from 1; the original is "1,1"): ["2,2", "3,1"] -> the instance numbers of a grid countA wide (row x countA + column, from 0).
export function oldSkipInstances(text, countA, countB) {
  const out = [];
  for (const found of String(text ?? '').matchAll(/(\d+)\s*,\s*(\d+)/g)) {
    const column = parseInt(found[1], 10) - 1, row = parseInt(found[2], 10) - 1;
    if (column >= 0 && row >= 0 && column < countA && row < countB) out.push(row * countA + column);
  }
  return out;
}
// The field text of the old `skip` list without the entry for instance `index`.
export function dropOldSkip(text, index, countA) {
  const column = (index % countA) + 1, row = Math.floor(index / countA) + 1;
  const kept = [...String(text ?? '').matchAll(/"(\d+)\s*,\s*(\d+)"/g)].filter(found => !(parseInt(found[1], 10) === column && parseInt(found[2], 10) === row)).map(found => `"${found[1]},${found[2]}"`);
  return kept.length ? `[${kept.join(', ')}]` : '';
}

const unit = vector => { const size = Math.hypot(...vector); return size > 0 ? vector.map(part => part / size) : null; };
const add = (a, b, scale = 1) => [a[0] + b[0] * scale, a[1] + b[1] * scale, a[2] + b[2] * scale];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
// `point` turned by `radians` about the line through `origin` along the unit vector `axis` (Rodrigues).
export function turnAbout(point, origin, axis, radians) {
  const v = [point[0] - origin[0], point[1] - origin[1], point[2] - origin[2]], c = Math.cos(radians), s = Math.sin(radians), k = cross(axis, v), d = dot(axis, v) * (1 - c);
  return [origin[0] + v[0] * c + k[0] * s + axis[0] * d, origin[1] + v[1] * c + k[1] * s + axis[1] * d, origin[2] + v[2] * c + k[2] * s + axis[2] * d];
}

// Where the instances are: [{ index, at: [x, y, z] (metres), seed }], from the seed's position and the pattern's values. `p` holds numbers in metres, radians for the angle:
//   linear:      count, spacing, n [x, y, z], count2, spacing2, n2, seedOnly     (a grid is numbered row by row: row x count + column)
//   circular:    count, angle, axisPoint, axisDirection                           (the copies are spread over `angle`; a full turn leaves no copy on the first)
//   rectangular: countA, countB, a [x, y, z] step, b [x, y, z] step, alignment, reverse
// An instance with a missing or unusable value gives an empty list.
export function instancePoints(kind, seed, p) {
  if (!seed || seed.some(part => !Number.isFinite(part))) return [];
  const out = [];
  if (kind === 'linear') {
    const first = unit(p.n || []), second = unit(p.n2 || []), count = Math.round(p.count), count2 = Math.max(1, Math.round(p.count2 || 1));
    if (!first || !(count >= 1) || !Number.isFinite(p.spacing) || count * count2 > 4096) return [];
    if (count2 > 1 && (!second || !Number.isFinite(p.spacing2))) return [];
    for (let row = 0; row < count2; row += 1) for (let column = 0; column < count; column += 1) {
      if (p.seedOnly && count2 > 1 && row > 0 && column > 0) continue;   // seed only: a row and a column, not a grid
      out.push({ index: row * count + column, at: add(add(seed, first, column * p.spacing), second || [0, 0, 0], row * (p.spacing2 || 0)), seed: row === 0 && column === 0 });
    }
  } else if (kind === 'circular') {
    const axis = unit(p.axisDirection || []), count = Math.round(p.count);
    if (!axis || !p.axisPoint || !(count >= 1) || count > 4096 || !Number.isFinite(p.angle)) return [];
    const full = Math.abs(p.angle) >= 2 * Math.PI - 1e-9, step = count < 2 ? 0 : full ? p.angle / count : p.angle / (count - 1);
    for (let k = 0; k < count; k += 1) out.push({ index: k, at: turnAbout(seed, p.axisPoint, axis, k * step), seed: k === 0 });
  } else if (kind === 'rectangular') {
    const countA = Math.round(p.countA), countB = Math.round(p.countB);
    if (!(countA >= 1) || !(countB >= 1) || countA * countB > 4096 || !p.a || !p.b || [...p.a, ...p.b].some(part => !Number.isFinite(part))) return [];
    const flip = p.reverse ? -1 : 1, shift = count => (p.alignment === 'centre' ? (count - 1) / 2 : p.alignment === 'right' ? count - 1 : 0);
    for (let row = 0; row < countB; row += 1) for (let column = 0; column < countA; column += 1)
      out.push({ index: row * countA + column, at: add(add(seed, p.a, flip * (column - shift(countA))), p.b, flip * (row - shift(countB))), seed: row === 0 && column === 0 });
  }
  return out;
}

// The instances the panel draws: the points, each with whether it is skipped (by the number list or by the old column,row list).
export const orbsFor = (points, skipped) => points.map(point => ({ index: point.index, at: point.at, seed: point.seed, skipped: !point.seed && skipped.includes(point.index) }));

// The position of the feature the pattern repeats, read from the model's text: the point its `at` is set from ("hole_wizard2.at = pick_2.point;" with pick_2.x/y/z set in
// lengths); null when the feature has no such point (the 3D view then puts the seed on top of the model). `featureText` is what the field holds ("hole_wizard2.solid").
export function featureAnchor(source, featureText) {
  const name = /^\s*(?:inputs\.)?([A-Za-z_]\w*)(?:\.\w+)?\s*$/.exec(String(featureText ?? ''))?.[1];
  if (!name || !source) return null;
  const at = new RegExp(String.raw`\b${name}\.at\s*=\s*([A-Za-z_]\w*)\.point\b`).exec(source)?.[1];
  if (!at) return null;
  const coordinate = axis => { const found = new RegExp(String.raw`\b${at}\.${axis}\s*=\s*([^;]+);`).exec(source); return found ? lengthMetres(found[1], [], 'm') : null; };
  const point = ['x', 'y', 'z'].map(coordinate);
  return point.every(Number.isFinite) ? point : null;
}

// The axis a Circular pattern turns about, read from the model text when the trace has none yet (the pattern is new): the field holds `name.line` of a module whose startPoint and endPoint are
// set from point modules with x, y, z in lengths ("ax.startPoint = a0.point;" ... "a0.x = 50 mm;"), or the Origin axes (`Origin.X/Y/Z`, `x_axis.line` ...). { point, direction } or null.
export function axisFromText(source, axisText) {
  const name = /^\s*(?:inputs\.)?([A-Za-z_]\w*)\.line\s*$/.exec(String(axisText ?? ''))?.[1];
  const origin = /^\s*Origin\.([XYZxyz])\s*$/.exec(String(axisText ?? ''))?.[1] || /^([xyz])_axis$/.exec(name || '')?.[1];
  if (origin) return { point: [0, 0, 0], direction: { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] }[origin.toLowerCase()] };
  if (!name || !source) return null;
  const end = which => {
    const at = new RegExp(String.raw`\b${name}\.${which}\s*=\s*([A-Za-z_]\w*)\.point\b`).exec(source)?.[1];
    if (!at) return null;
    const point = ['x', 'y', 'z'].map(axis => { const found = new RegExp(String.raw`\b${at}\.${axis}\s*=\s*([^;]+);`).exec(source); return found ? lengthMetres(found[1], [], 'm') : null; });
    return point.every(Number.isFinite) ? point : null;
  };
  const from = end('startPoint'), to = end('endPoint');
  const direction = from && to ? unit(to.map((value, index) => value - from[index])) : null;
  return direction ? { point: from, direction } : null;
}

// ---- what the kernel built: the evaluator's call trace holds the pattern module's row ({ instance_path, class, inputs: { feature: { build }, skip, ... }, outputs: { solid: { build } } }).
// The result's build is the feature's solid with one transformed copy of the feature's tool taken away (or added) per instance, in order, skipped instances left out; so the trace gives
// the seed (the centre of that tool), the circular axis (read from the turns, whatever way it was named: a Line, a click on a face or edge) and each instance's own move.
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const finite3 = point => Array.isArray(point) && point.length === 3 && point.every(Number.isFinite) ? point : null;
// The centre of a build spec's shape in model coordinates (metres); null when the kind of shape is not one this reads.
export function specCentre(spec) {
  if (!spec || typeof spec !== 'object') return null;
  const mid = (a, b) => finite3(a) && finite3(b) ? a.map((value, axis) => (value + b[axis]) / 2) : null;
  switch (spec.op) {
    case 'box': return finite3(spec.corner) ? finite3([spec.corner[0] + spec.dx / 2, spec.corner[1] + spec.dy / 2, spec.corner[2] + spec.dz / 2]) : null;
    case 'cylinder': case 'cone': return mid(spec.start, spec.end);
    case 'sphere': return finite3(spec.center);
    case 'boolean': return specCentre(spec.b) || specCentre(spec.a);
    case 'transform': {
      const base = specCentre(spec.base);
      if (!base) return null;
      if (spec.kind === 'translate' && finite3(spec.vector)) return add(base, spec.vector);
      if (spec.kind === 'rotate' && finite3(spec.axis_start) && finite3(spec.axis_end) && Number.isFinite(spec.angle)) {
        const axis = unit(spec.axis_end.map((value, index) => value - spec.axis_start[index]));
        return axis ? turnAbout(base, spec.axis_start, axis, spec.angle) : null;
      }
      return null;
    }
    default: return null;
  }
}
// { seed, axisPoint, axisDirection, steps: [{ kind: 'rotate', angle, axisStart, axisEnd } | { kind: 'translate', vector }], skip } for the pattern module `moduleName`; null when the trace has no
// such row. seed, axisPoint and axisDirection are null when the trace does not show them.
export function patternFromTrace(trace, moduleName) {
  const row = (Array.isArray(trace) ? trace : []).find(item => String(item?.instance_path || '').split('.').pop() === moduleName && /Pattern$/.test(item?.class || '') && item?.outputs?.solid?.build);
  if (!row) return null;
  const feature = row.inputs?.feature?.build;
  const tool = feature?.op === 'boolean' ? feature.b : null;
  const steps = [];
  for (let node = row.outputs.solid.build; node && node.op === 'boolean'; node = node.a) {
    const copy = node.b;
    if (tool && copy?.op === 'transform' && same(copy.base, tool)) steps.unshift(copy.kind === 'rotate' ? { kind: 'rotate', angle: copy.angle, axisStart: copy.axis_start, axisEnd: copy.axis_end } : { kind: 'translate', vector: copy.vector });
  }
  const turn = steps.find(step => step.kind === 'rotate' && finite3(step.axisStart) && finite3(step.axisEnd));
  const direction = turn ? unit(turn.axisEnd.map((value, index) => value - turn.axisStart[index])) : null;
  return { seed: specCentre(tool), axisPoint: turn && direction ? turn.axisStart : null, axisDirection: direction, steps, skip: Array.isArray(row.inputs?.skip) ? row.inputs.skip : [] };
}
// The points as the kernel placed them: the instances that were built (not the seed, not a skipped one), in order, take the position of their own step; unchanged when the number of
// steps does not match the built instances (then the typed values are all there is).
export function placeFromSteps(points, info) {
  if (!info || !info.seed || !info.steps.length) return points;
  const built = points.filter(point => !point.seed && !info.skip.includes(point.index)).sort((a, b) => a.index - b.index);
  if (built.length !== info.steps.length) return points;
  const placed = new Map(built.map((point, order) => {
    const step = info.steps[order];
    const at = step.kind === 'rotate' ? turnAbout(info.seed, step.axisStart, unit(step.axisEnd.map((value, index) => value - step.axisStart[index])), step.angle) : finite3(step.vector) ? add(info.seed, step.vector) : point.at;
    return [point.index, at];
  }));
  return points.map(point => placed.has(point.index) ? { ...point, at: placed.get(point.index) } : point);
}
