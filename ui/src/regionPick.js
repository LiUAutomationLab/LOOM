// Selected contours clicked in the 3D view (Audit PF-022, round 3): a region of the sketch that has nothing under it yet (no face to land on)
// is still a click target. While the Extrude's Regions row is open, a click is taken on the sketch's own plane, where the cursor's ray meets
// it, so clicking inside an empty region fills Selected contours with a point in that region, as SolidWorks' Selected Contours box does.
import { sketchPlaneOf } from './planeFrames.js';

const ROWS = { Extrude: ['contours'], RevolveProfile: ['contours'], Sweep: ['contours'], LoftSketches: ['contours'], LoftOptions: ['contours'], GuidedLoft: ['contours'] };    // the rows that take a point on the sketch plane
const short = cls => String(cls || '').split('.').pop();
const lastOf = text => ownerOf(String(text ?? '').replace(/^\s*\[|\]\s*$/g, '').split(',').filter(part => part.trim()).pop());      // a loft: the section added last
const ownerOf = text => /^([A-Za-z_]\w*)\.\w+$/.exec(String(text ?? '').trim())?.[1] || null;

// The plane a row's clicks land on ({ origin, normal } in model metres), or null: the plane of the sketch the profile comes from, else the
// module the Plane row names. `trace` is the build's trace (window.mtGuideTrace).
export function regionPlaneFor(cls, row, values = {}, trace = null) {
  if (!(ROWS[short(cls)] || []).includes(row)) return null;
  for (const name of [ownerOf(values.profile), lastOf(values.profiles), ownerOf(values.plane)]) {
    const plane = name && sketchPlaneOf(trace, name);
    if (plane) return plane;
  }
  return null;
}

// Where a ray (model axes: origin, direction) meets a plane, or null when it runs along it or the plane lies behind the eye.
export function rayOnPlane(origin, direction, plane) {
  if (!plane) return null;
  const n = plane.normal, along = direction[0] * n[0] + direction[1] * n[1] + direction[2] * n[2];
  if (Math.abs(along) < 1e-9) return null;
  const t = ((plane.origin[0] - origin[0]) * n[0] + (plane.origin[1] - origin[1]) * n[1] + (plane.origin[2] - origin[2]) * n[2]) / along;
  return t < 0 ? null : origin.map((c, i) => c + t * direction[i]);
}

// Tool guide TG-254 (2026-12-09): the rows of measured or through points (Fit curve and the curves and surfaces made through clicked points) take a
// click that misses the model too, as SolidWorks' 3D sketch puts a point in space on its active plane. The plane chosen here is the one facing the
// view through the row's last point (the model origin while the row is empty): the point lands under the cursor at the depth of the one before,
// and seen square on (Front, Top, Right) that plane is the standard plane through the last point. A click on the model still lands on it, and a
// click near a corner still snaps to the corner.
const SPACE_ROWS = { FitCurve: ['points'], ControlCurve: ['points'], InterpolatedCurve: ['points'], Polyline: ['points'], PolylineSegments: ['points'], RoundedPolyline: ['points'],
  ClosedPolygonProfile: ['points'], PointCloudSurface: ['points'] };
export const pickInSpaceFor = (cls, row) => (SPACE_ROWS[short(cls)] || []).includes(row);
// The plane a click in empty space lands on ({ origin, normal }, model metres): through `at` (null: the origin), square to `look`, the way the camera looks.
export function spacePlane(at, look) {
  const length = Math.hypot(look[0], look[1], look[2]) || 1;
  return { origin: Array.isArray(at) && at.length === 3 && at.every(Number.isFinite) ? [...at] : [0, 0, 0], normal: look.map(c => c / length) };
}
