// The rotate handle of Place and Place many (tool guide TG-109, 2026-12-09): the angle is dragged round an arc about the hinge axis, as a CAD
// rotate ring is, instead of being typed (typing still works). The kernel says where the hinge is (geometry_appearance_options.place_wrap puts
// placeHinge, [start, end] in metres, on the placed solid when it turns about a line or a click), the panel sends a value handle with that axis
// (ModuleForm.jsx, unit deg), and the 3D view (ThreeWireframe.jsx) draws the arc and turns a drag round it into degrees, in steps of 5 (Alt frees it).
// Pure, so node tests read it.

export const ARC_SNAP_DEGREES = 5;

// The hinge of a part placed by its own bindings (placeAngle, audit AS-014: mtstudio/language/mt_place.py): always the vertical (world Z)
// axis through the origin, so the build has nothing to say about it and the panel's handle names it (`hinge: 'origin'`, moduleCommands.js).
export const ORIGIN_HINGE = [[0, 0, 0], [0, 0, 1]];
/** The hinge a value handle fixes itself (placeAngle's), or null when it is read from the build or the clicks (PlaceSolid's angle). */
export const fixedHinge = handle => (handle?.hinge === 'origin' ? ORIGIN_HINGE.map(end => [...end]) : null);

const short = cls => String(cls || '').split('.').pop();
const sub = (a, b) => a.map((value, i) => value - b[i]);
const dot = (a, b) => a.reduce((sum, value, i) => sum + value * b[i], 0);
const usable = hinge => Array.isArray(hinge) && hinge.length === 2 && hinge.every(end => Array.isArray(end) && end.length === 3 && end.every(Number.isFinite))
  && Math.hypot(...sub(hinge[1], hinge[0])) > 1e-12;

/** The hinge [start, end] (metres, model axes) a Place or Place many turns about, read from the build's trace: the row of module `own` (its
 *  name; '' while inserting: the last Place row with a hinge), on its placed solid or the first of its placed list. null when not built. */
export function hingeFrom(trace, own) {
  const rows = Array.isArray(trace) ? trace : [];
  const hingeOf = row => {
    const outputs = row?.outputs || {};
    const solid = outputs.solid || (Array.isArray(outputs.placed) ? outputs.placed[0] : null);
    return usable(solid?.placeHinge) ? solid.placeHinge : null;
  };
  const place = row => /^PlaceSolids?$/.test(short(row?.class));
  const mine = row => String(row?.instance_path || '').split('.').pop() === own;
  const row = own ? rows.find(item => mine(item) && hingeOf(item)) || rows.find(item => String(item?.instance_path || '').split('.').slice(-2, -1)[0] === own && hingeOf(item))
    : [...rows].reverse().find(item => place(item) && hingeOf(item));
  return row ? hingeOf(row) : null;
}

/** The point of the hinge line nearest `near` (the click that named the hinge, or the model's middle): where the arc is centred. */
export function arcCentre(hinge, near) {
  const [start, end] = hinge, axis = sub(end, start), length = dot(axis, axis);
  if (!Array.isArray(near) || !(length > 0)) return [...start];
  const t = dot(sub(near, start), axis) / length;
  return start.map((value, i) => value + axis[i] * t);
}

/** The unit axis of a hinge. */
export function hingeAxis(hinge) {
  const axis = sub(hinge[1], hinge[0]), size = Math.hypot(...axis);
  return axis.map(value => value / size);
}

/** How far a drag has gone round the centre, in degrees, right-handed about the hinge axis. Screen points are pixels (y down); `facing` is +1
 *  when the axis points out of the screen toward the viewer, -1 when away (a turn the eye sees anticlockwise is then clockwise about it). */
export function arcDegrees(centre, from, to, facing = 1) {
  const a = Math.atan2(-(from[1] - centre[1]), from[0] - centre[0]), b = Math.atan2(-(to[1] - centre[1]), to[0] - centre[0]);
  let turn = (b - a) * 180 / Math.PI;
  while (turn > 180) turn -= 360;
  while (turn <= -180) turn += 360;
  return turn * (facing < 0 ? -1 : 1);
}

/** An angle in steps of `step` degrees (5); `free` (Alt held) leaves it as dragged, to a tenth of a degree. */
export const snapDegrees = (degrees, step = ARC_SNAP_DEGREES, free = false) => (free ? Math.round(degrees * 10) / 10 : Math.round(degrees / step) * step) + 0;
