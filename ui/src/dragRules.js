// More faces whose drag changes the size that made them (audit DM-108): a fillet's round face (its radius), the end face of a part-turn revolve (its angle) and the
// inner wall of a shell (its thickness). Where the face stands against the feature comes from the build's trace (modelDimensions.js stepInputs). And the link a drag
// may keep when it ends on a face (audit DM-111). Pure functions; instant3d.js and useInstant3D.js use them, tested in test-model-dimensions.mjs.
import { pickToken } from './moduleCommands.js';

const add = (a, b, t = 1) => a.map((c, i) => c + b[i] * t), sub = (a, b) => add(a, b, -1), dot = (a, b) => a.reduce((sum, c, i) => sum + c * b[i], 0);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = v => { const n = Math.hypot(...(v || [])); return n > 1e-12 ? v.map(c => c / n) : null; };
const at = value => (Array.isArray(value?.coordinates) ? value.coordinates : null);
const SQUARE = 0.9999, short = cls => String(cls || '').split('.').pop();

/** The classes with a rule here. */
export const BUILT_RULES = new Set(['FilletEdges', 'RevolveProfile', 'RevolveCut', 'ShellSolid']);

/**
 * What a drag changes: { field, value (metres or radians, the new one), angle }, { field, refused } in words, or null when the face is not set by one size.
 * `inputs`: the step's inputs as built; drag: { point, direction, metres }.
 */
export function builtDrag(cls, inputs, drag) {
  const n = unit(drag?.direction), p = drag?.point, d = drag?.metres;
  if (!inputs || !n || !Array.isArray(p) || !Number.isFinite(d)) return null;
  if (cls === 'FilletEdges') {
    const r = inputs.radius;
    if (!(r > 0)) return null;
    // The face is a circle of radius r that touches both sides of the corner; the corner lies D from its middle. Pulled toward the corner the circle gets smaller, and
    // the way from the face to the corner, D - r, changes in step with r. The corner is the picked edge; on a corner filled in (concave) the middle is in the air.
    let best = null;
    for (const pick of inputs.at || []) {
      const edge = at(pick), along = unit(pick?.direction);
      if (!edge || !along || Math.abs(dot(along, n)) > 0.02) continue;
      for (const side of [1, -1]) {      // 1: a corner of the part (the middle is inside), -1: an inner corner
        const arm = sub(edge, add(p, n, -side * r)), reach = Math.hypot(...sub(arm, along.map(c => c * dot(arm, along)))) - r;
        if (reach > 0.05 * r && reach < 4 * r && dot(arm, n) * side > 0 && (!best || reach < best.reach)) best = { reach, side };
      }
    }
    if (!best) return null;
    const left = best.reach - best.side * d;
    return left <= 1e-9 ? { field: 'radius', refused: 'that would make radius zero or less' } : { field: 'radius', value: r * left / best.reach };
  }
  if (cls === 'RevolveProfile' || cls === 'RevolveCut') {
    const foot = at(inputs.axis?.startPoint), end = at(inputs.axis?.endPoint), way = foot && end && unit(sub(end, foot));
    const full = 2 * Math.PI, back = inputs.angle2 || 0, both = inputs.symmetric === true;
    if (!way || !(inputs.angle > 0) || inputs.angle + (both ? 0 : back) > full - 1e-6) return null;
    if (['upTo', 'upToPlane', 'upToFaceAt'].some(name => (inputs[name] || []).length) || inputs.upToSolid) return null;      // it ends on something else
    const arm = sub(sub(p, foot), way.map(c => c * dot(sub(p, foot), way))), reach = Math.hypot(...arm), ahead = reach > 1e-9 && unit(cross(way, arm));
    const sign = cls === 'RevolveCut' ? -1 : 1;      // the end face of a cut looks back into it
    const facing = ahead ? dot(n, ahead) * sign : 0, turn = sign * Math.atan2(d, reach);
    if (Math.abs(facing) < SQUARE || (facing < 0 && cls === 'RevolveCut')) return null;      // the other faces come from the profile; a cut has no second angle
    if (facing < 0 && !both) {      // the start face: the angle the other way round
      const value = back + turn;
      return value < -1e-4 ? { field: 'angle2', refused: 'the start face cannot go past its sketch. Drag the other end to make it shorter' } : { field: 'angle2', value: Math.min(Math.max(value, 0), full - inputs.angle), angle: true };
    }
    const value = inputs.angle + turn * (both ? 2 : 1);      // half each way: both ends move
    return value <= 1e-4 ? { field: 'angle', refused: 'that would make angle zero or less' } : { field: 'angle', value: Math.min(value, both ? full : full - back), angle: true };
  }
  if (cls === 'ShellSolid') {
    const wall = inputs.thickness, box = inputs.solid?.bounds;
    if (!(wall > 0) || inputs.side === 'both' || (inputs.thicknessAt || []).length) return null;
    const onOpening = (inputs.at || []).some(pick => { const face = unit(pick?.direction), q = at(pick); return face && q && dot(face, n) > SQUARE && Math.abs(dot(sub(p, q), n)) < 2e-5; });
    if (onOpening) return null;      // the rim: its place is the open face, not the wall
    if (inputs.side !== 'outside' && Array.isArray(box)) {      // a rim on the outside of the part
      const k = n.findIndex(c => Math.abs(c) > SQUARE);
      if (k >= 0 && Math.abs(p[k] - box[n[k] > 0 ? k + 3 : k]) < 2e-5) return null;
    }
    return wall + d <= 1e-9 ? { field: 'thickness', refused: 'that would make thickness zero or less' } : { field: 'thickness', value: wall + d };
  }
  return null;
}

/**
 * The flat face a drag stopped on: { mesh (its index in `meshes`), triangle, point } or null. meshes: lists of triangles, nine numbers each, in the frame of `origin`
 * and `axis` (unit); metres: how far along the axis the drag ended. The biggest triangle in that plane gives the point.
 */
export function faceAtStop(meshes, origin, axis, metres, reach = 5e-5) {
  let best = null;
  meshes.forEach((list, mesh) => {
    for (let i = 0; i + 8 < (list?.length || 0); i += 9) {
      const corner = k => [list[i + 3 * k], list[i + 3 * k + 1], list[i + 3 * k + 2]];
      const [a, b, c] = [corner(0), corner(1), corner(2)];
      if ([a, b, c].some(q => Math.abs(dot(sub(q, origin), axis) - metres) > reach)) continue;
      const size = Math.hypot(...cross(sub(b, a), sub(c, a)));
      if (size > 1e-14 && (!best || size > best.size)) best = { size, mesh, triangle: i / 9, point: a.map((_, k) => (a[k] + b[k] + c[k]) / 3) };
    }
  });
  return best && { mesh: best.mesh, triangle: best.triangle, point: best.point };
}

/** Every step a step reads from, however far back. */
function feeds(modules, name) {
  const all = new Map(modules.map(row => [row.name, row])), seen = new Set(), todo = [name];
  while (todo.length) for (const text of Object.values(all.get(todo.pop())?.bindings || {})) for (const match of String(text).matchAll(/(?<![\w."])([A-Za-z_]\w*)\.\w+/g)) if (all.has(match[1]) && !seen.has(match[1])) { seen.add(match[1]); todo.push(match[1]); }
  return seen;
}

/**
 * The bindings that make an Extrude end on the face its drag stopped at, in place of a length (DM-111). `field`: the size the drag wrote; `maker`: the step that made
 * that face; `solid`: whether that step gives a solid. null when the face comes later than the extrude, or from it.
 */
export function keepOnFace(module, field, maker, face, modules) {
  if (short(module?.class) !== 'Extrude' || !['distance', 'distance2'].includes(field) || !maker || !face) return null;
  const index = name => modules.findIndex(row => row.name === name && !row.suppressed);
  if (index(maker) < 0 || index(maker) >= index(module.name) || feeds(modules, maker).has(module.name)) return null;
  const pick = `[${pickToken(face.point, face.direction)}]`;
  return { upTo: `[${maker}.solid]`, ...(field === 'distance' ? { end: '"up to face"', at: pick, offset: '0 mm' } : { end2: '"up to face"', at2: pick, offset2: '0 mm' }) };
}
