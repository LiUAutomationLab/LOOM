// Trim's flip arrow (tool guide TG-246, 2026-12-09): while a Trim by plane panel is open the 3D view draws a blue arrow on the cutting plane,
// pointing to the side that is kept, as SolidWorks' Trim/Split preview does; a click on the arrow keeps the other side.
// The side comes from keepAt (a click on the part: the side of the plane it lies on) when there is one, else from keep (above = the side the
// plane's normal points to). Flipping writes keep and clears keepAt, because keepAt wins over keep.
import { lastPick } from './moduleCommands.js';

export const trimFlipFor = className => /(^|\.)TrimByPlane$/.test(String(className || ''));

const unquoted = text => String(text ?? '').trim().replace(/^"(.*)"$/, '$1');
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

// plane: { origin: [x, y, z] (m), normal: [nx, ny, nz] }; bounds: the solid's [xmin, ymin, zmin, xmax, ymax, zmax] from the trace, if known.
// Returns { position, direction, sign } in model metres, or null without a plane. Without a click the arrow stands where the plane meets the
// middle of the part (the plane's own origin is often a corner of the model, behind the panel).
export function trimKeptSide(plane, values = {}, bounds = null) {
  const origin = plane?.origin, normal = plane?.normal;
  if (!Array.isArray(origin) || !Array.isArray(normal) || origin.length !== 3 || normal.length !== 3) return null;
  if (![...origin, ...normal].every(Number.isFinite)) return null;
  const size = Math.hypot(...normal);
  if (!size) return null;
  const n = normal.map(part => part / size);
  const at = lastPick(values.keepAt);
  let sign = unquoted(values.keep) === 'below' ? -1 : 1, position = origin;
  if (Array.isArray(bounds) && bounds.length === 6 && bounds.every(Number.isFinite)) {
    const middle = [0, 1, 2].map(index => (bounds[index] + bounds[index + 3]) / 2), off = dot(middle.map((part, index) => part - origin[index]), n);
    position = middle.map((part, index) => part - off * n[index]);
  }
  if (at) {
    const offset = dot(at.map((part, index) => part - origin[index]), n);
    if (offset) sign = Math.sign(offset);
    position = at.map((part, index) => part - offset * n[index]);   // the click dropped onto the plane: the arrow stands where the user clicked
  }
  return { position, direction: n.map(part => part * sign + 0), sign };   // + 0: no -0 in the direction
}

// The values a click on the arrow writes: the other side, as keep, with keepAt cleared.
export function trimFlipped(plane, values = {}) {
  const side = trimKeptSide(plane, values);   // the side only: where the arrow stands does not matter here
  const sign = side ? side.sign : (unquoted(values.keep) === 'below' ? -1 : 1);
  return { keep: sign > 0 ? '"below"' : '"above"', keepAt: '' };   // '' takes the keepAt line out (back to its default [])
}
