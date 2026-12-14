// Planes the 3D view can look at or test against: a sketch's plane from the build's trace, whether a plane meets a box, and which side Normal To looks from.
// Pure, so they are tested without a browser (ui/test-plane-frames.mjs).

// The plane a sketch (or a plane module) of the build lies on: { origin, normal } from its trace entry (the kernel reports it with how far the sketch is defined).
export function sketchPlaneOf(trace, name) {
  const entry = (trace || []).find(row => String(row?.instance_path || '').split('.').pop() === name && row?.outputs?.plane?.normal);
  const plane = entry?.outputs?.plane;
  return plane && Array.isArray(plane.origin) && Array.isArray(plane.normal) ? { origin: plane.origin, normal: plane.normal } : null;
}
// Whether a plane cuts or touches a box [minX, minY, minZ, maxX, maxY, maxZ]: the box's corners are not all on one side of it.
export function planeMeetsBox(plane, box) {
  if (!plane || !Array.isArray(box) || box.length !== 6) return false;
  const [nx, ny, nz] = plane.normal, length = Math.hypot(nx, ny, nz) || 1, [ox, oy, oz] = plane.origin;
  const size = Math.hypot(box[3] - box[0], box[4] - box[1], box[5] - box[2]), hair = Math.max(1e-7, size * 1e-6);
  let low = Infinity, high = -Infinity;
  for (const x of [box[0], box[3]]) for (const y of [box[1], box[4]]) for (const z of [box[2], box[5]]) {
    const d = ((x - ox) * nx + (y - oy) * ny + (z - oz) * nz) / length;
    low = Math.min(low, d); high = Math.max(high, d);
  }
  return low <= hair && high >= -hair;
}

// Normal To (Ctrl+8, Audit PF-019, 2026-12-08): which side of the plane the camera goes, +1 along the normal or -1 behind it. `view` is the unit direction
// from the target to the camera now. A face (front) is looked at from the side its normal points to and a sketch plane from the side the camera is on; when
// the view already looks straight along the normal, it turns to the other side, as pressing Normal To again does in SolidWorks.
export function normalToSide(view, normal, front = false) {
  const length = Math.hypot(...normal) || 1, along = (view[0] * normal[0] + view[1] * normal[1] + view[2] * normal[2]) / length;
  if (Math.abs(along) > 0.9998) return along > 0 ? -1 : 1;
  return front ? 1 : (Math.sign(along) || 1);
}
