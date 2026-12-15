import { turnsWithFlip } from './featureGuide.js';
// The Direction row's dropdown (2026-11-24): a tool whose direction is three numbers (dx, dy, dz or nx, ny, nz) was hard to read: the
// numbers looked like on/off switches. The row now offers the direction by name: +X ... -Z, Custom (the numbers, under More), and for a
// tool that can take it from geometry (directionFrom: Extrude surface), Normal to sketch (the sketch of the curve picked), Normal to a plane,
// and Along a line or edge (a click on a straight edge or a round face, as the axis tools take it). The file still holds dx, dy, dz.

const AXES = [['+x', [1, 0, 0]], ['-x', [-1, 0, 0]], ['+y', [0, 1, 0]], ['-y', [0, -1, 0]], ['+z', [0, 0, 1]], ['-z', [0, 0, -1]]];
const LABEL = { sketch: 'Normal to sketch', plane: 'Normal to a plane', line: 'Along an edge or line', '+x': '+X', '-x': '−X', '+y': '+Y', '-y': '−Y', '+z': '+Z', '-z': '−Z' };
const FROM = { plane: 'plane normal', line: 'line or edge', xyz: 'xyz' };
const unquote = text => String(text ?? '').trim().replace(/^"|"$/g, '');
const isTrue = text => /^\s*true\s*$/.test(String(text ?? ''));

// What the tool has: the three number fields, and the geometry ones when it takes a direction from geometry. null: no direction row.
export function directionSpec(rows = [], className = '') {
  const by = Object.fromEntries(rows.map(row => [row.name, row]));
  const triple = [['dx', 'dy', 'dz'], ['nx', 'ny', 'nz']].find(names => names.every(name => by[name]?.type === 'Real'));
  if (!triple) return null;
  // numbers that default to 0, 0, 0 are an optional override (Thicken: 0 means along the surface normal), not a direction to choose: no row
  if (triple.every(name => Number(by[name]?.default ?? 0) === 0)) return null;
  // a tool that already chooses its direction by name (Cylinder at: Z, X, Y, vector, face; Explode: radial, x, y, z, vector; Ruled surface: mode
  // direction) uses the numbers only for its "vector" choice: a second list would fight its own, so it keeps its own
  if (rows.some(row => row.type === 'String' && row.name !== 'directionFrom' && (row.domain?.options || []).some(option => option === 'vector' || option === 'direction'))) return null;
  const from = (by.directionFrom?.domain?.options || []).length > 1 ? 'directionFrom' : null;
  // Mirror: a plane given wins over the numbers (they are only its normal when no plane is), so a list naming the numbers would mislead
  if (!from && by.plane?.type === 'Plane') return null;
  return {
    fields: triple, from, reverse: turnsWithFlip(by.flip, className) ? 'flip' : null,
    plane: from && by.plane ? 'plane' : null, axis: from && by.axis ? 'axis' : null, axisAt: from && by.axisAt ? 'axisAt' : null, axisSolid: from && by.axisSolid ? 'axisSolid' : null,
    defaults: triple.map(name => Number(by[name]?.default ?? 0)),
  };
}

// The sketch a curve value comes from (`sketch1.path`, `sketch1.paths[0]`): its plane is the one "Normal to sketch" means.
export const sketchOfCurve = text => /^\s*([A-Za-z_]\w*)\.(path|paths\b.*|profile|included\b.*)\s*$/.exec(String(text ?? ''))?.[1] || null;

export function directionChoices(spec, values = {}) {
  if (!spec) return [];
  const keys = [];
  if (spec.from) {
    if (sketchOfCurve(values.curve)) keys.push('sketch');
    if (spec.plane) keys.push('plane');
    if (spec.axisAt || spec.axis) keys.push('line');
  }
  keys.push(...AXES.map(([key]) => key), 'custom');
  return keys.map(key => ({ key, label: key === 'custom' ? `Custom (${spec.fields.join(', ')})` : LABEL[key] }));
}

// The vector the three fields hold (an empty field takes its default), or null when one is not a plain number.
export function directionVector(spec, values = {}) {
  const parts = spec.fields.map((name, index) => {
    const text = String(values[name] ?? '').trim();
    return text === '' ? spec.defaults[index] : Number(text);
  });
  return parts.every(Number.isFinite) ? parts : null;
}

// Which choice the values are: a geometry mode, an axis (after Reverse, so +Y reversed reads −Y), or custom.
export function currentDirection(spec, values = {}) {
  if (!spec) return null;
  const mode = spec.from ? unquote(values[spec.from]) || 'xyz' : 'xyz';
  if (mode === FROM.plane) {
    const sketch = sketchOfCurve(values.curve);
    return sketch && String(values[spec.plane] ?? '').trim() === `${sketch}.plane` ? 'sketch' : 'plane';
  }
  if (mode === FROM.line) return 'line';
  const vector = directionVector(spec, values);
  if (!vector) return 'custom';
  const sign = spec.reverse && isTrue(values[spec.reverse]) ? -1 : 1;
  const size = Math.hypot(...vector);
  if (!(size > 0)) return 'custom';
  const unit = vector.map(part => (sign * part) / size);
  return AXES.find(([, axis]) => axis.every((part, index) => Math.abs(part - unit[index]) < 1e-9))?.[0] || 'custom';
}

// The field changes that choosing `key` makes. Custom changes nothing: the numbers stay, and their rows come up to type in.
export function applyDirection(spec, key, values = {}) {
  const patch = {};
  if (!spec || key === 'custom') {
    if (spec?.from) patch[spec.from] = `"${FROM.xyz}"`;
    return patch;
  }
  if (key === 'sketch' || key === 'plane') {
    patch[spec.from] = `"${FROM.plane}"`;
    const sketch = sketchOfCurve(values.curve);
    if (key === 'sketch' && sketch) patch[spec.plane] = `${sketch}.plane`;
    else if (key === 'plane' && sketch && String(values[spec.plane] ?? '').trim() === `${sketch}.plane`) patch[spec.plane] = '';   // pick another plane
    return patch;
  }
  if (key === 'line') {
    patch[spec.from] = `"${FROM.line}"`;
    return patch;
  }
  const axis = AXES.find(([name]) => name === key)?.[1];
  if (!axis) return patch;
  if (spec.from) patch[spec.from] = `"${FROM.xyz}"`;
  if (spec.reverse) patch[spec.reverse] = 'false';   // the choice names the way itself; Reverse turns it after
  spec.fields.forEach((name, index) => { patch[name] = String(axis[index]); });
  return patch;
}

// Where each of the tool's direction inputs goes for the current choice: 'step' (a row to fill now), 'more' (under More), 'hidden' (the dropdown
// sets it), or null (not a direction input).
export function directionRowRole(spec, key, name) {
  if (!spec) return null;
  if (name === spec.from) return 'hidden';
  if (spec.fields.includes(name)) return key === 'custom' ? 'step' : 'more';
  if (name === spec.plane) return key === 'plane' ? 'step' : 'more';
  if (name === spec.axisAt) return key === 'line' ? 'step' : 'more';
  if (name === spec.axis || name === spec.axisSolid) return 'more';
  return null;
}
