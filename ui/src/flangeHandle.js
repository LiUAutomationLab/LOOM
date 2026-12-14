// A flange's length handle as an arrow along the flange, dragged in 3D (design tools audit SM-003, round 3, 2026-12-09). Round 1 gave Edge flange,
// Miter flange, Hem and Jog a ring at the last edge clicked, dragged across the screen. SolidWorks draws the length as an arrow at the flange's tip,
// pulled along the flange. The build's trace has what is needed: the bends this feature added to the sheet (its output's sheet record less its
// input's), each with where its bend starts, its edge, its outward and normal directions, angle, radius and flat length (geometry_sheet bend records).
// The arrow runs along the flange from where its flat starts, so its tip is the flange's tip; ModuleForm sends it as a value handle with a direction
// (the 'normal' handle of ThreeWireframe, as Press pull's), and a drag sets the length.

const add = (a, b) => a.map((value, i) => value + b[i]);
const scale = (k, a) => a.map(value => k * value);
const short = cls => String(cls || '').split('.').pop();

/** The bend record's flange direction and the middle of where its flat starts (geometry_sheet._bend_points: inside end of the bend). */
export function flangeStart(bend) {
  const { start, d, o, n, radius: r, angle: a, width } = bend;
  const centre = add(start, scale(r, n));
  const direction = add(scale(Math.cos(a), o), scale(Math.sin(a), n));
  const inner = add(centre, scale(r, add(scale(Math.sin(a), o), scale(-Math.cos(a), n))));
  return { point: add(inner, scale(width / 2, d)), direction };
}

const usable = bend => bend && ['start', 'd', 'o', 'n'].every(key => Array.isArray(bend[key]) && bend[key].length === 3)
  && ['radius', 'angle', 'width', 'length'].every(key => Number.isFinite(bend[key]));

/** { anchor, direction } (metres, model axes) for the handle of `field` of the flange module `own` (its name; '' while inserting: the last row of its
 *  class); null when the trace does not have the flange built (the ring at the last edge clicked stays then). */
export function flangeHandleFrom(trace, own, cls, field) {
  const rows = Array.isArray(trace) ? trace : [];
  const kind = short(cls);
  const mine = row => String(row?.instance_path || '').split('.').pop() === own;
  const row = own ? rows.find(mine) : [...rows].reverse().find(item => short(item?.class) === kind && item?.outputs?.solid?.sheet);
  const after = row?.outputs?.solid?.sheet?.bends;
  if (!Array.isArray(after)) return null;
  const before = Array.isArray(row?.inputs?.sheet?.sheet?.bends) ? row.inputs.sheet.sheet.bends.length : 0;
  const fresh = after.slice(before);
  // a jog adds two bends per edge: its height is the flat between them (the first's flange), its length the flat after (the second's)
  const bend = kind === 'Jog' && field === 'height' ? fresh[fresh.length - 2] : fresh[fresh.length - 1];
  if (!usable(bend)) return null;
  // the arrow starts where the flange's flat starts and is drawn the value long: with the length measured from the end of the bend (the default)
  // its end is the flange's tip. It does not move with the value, so a drag along it is steady while the preview catches up
  const { point, direction } = flangeStart(bend);
  return { anchor: point, direction };
}
