// Audit SK-019 (2026-12-08): the sketch is drawn in the 2D editor, but the real 3D view behind it shows the part shaded, looking normal to the sketch
// plane with the same scale and pan as the drawing, and the view can be turned (orbit) to see the sketch on its plane in the model. This file is the
// plain arithmetic of that: where the 3D camera stands so the plane under the editor lines up with the drawing to the pixel. No three.js and no
// DOM, so it is tested with node (ui/test-sketch-in-view.mjs). Points are model metres (x, y, z, z up); the editor's (u, v) are planeAxes'.
import { planeAxes } from './sketchUnderlay.js';

const unit = n => { const l = Math.hypot(n[0], n[1], n[2]) || 1; return [n[0] / l, n[1] / l, n[2] / l]; };
const along = (p, d, k) => [p[0] + d[0] * k, p[1] + d[1] * k, p[2] + d[2] * k];

// The plane's frame as the editor draws it: u to the right, v up, n toward the viewer (u x v = n).
export function sketchFrame(plane) {
  const n = unit(plane.normal), { u, v } = planeAxes({ normal: n, xDirection: plane.xDirection });
  return { origin: plane.origin || [0, 0, 0], u, v: unit(v), n };
}

// The camera for a sketch view. `view` is the editor's { scale (px per metre), ox, oy (screen px of the plane origin) }, `editor` and `canvas` the
// screen rectangles of the editor and of the 3D canvas (they normally coincide; the 3D canvas's centre is what the camera looks at), and `distance`
// how far back the camera stands (it only has to clear the model: the projection is orthographic, so the scale does not depend on it).
// Returns the target (the plane point under the canvas centre), the camera position, and `half`, half the canvas height in metres.
// The 3D view keeps its up direction at model +z, so a plane seen straight down or up (normal along z) is seen a hair off the normal, toward the side
// that makes v point up the screen; any other plane already has v up (v is z made square to the normal).
export function sketchCamera({ plane, view, editor = { left: 0, top: 0 }, canvas, distance = 1 }) {
  const { origin, u, v, n } = sketchFrame(plane);
  const cx = canvas.left + canvas.width / 2 - editor.left, cy = canvas.top + canvas.height / 2 - editor.top;
  const a = (cx - view.ox) / view.scale, b = (view.oy - cy) / view.scale;
  const target = along(along(origin, u, a), v, b);
  let position = along(target, n, distance);
  if (Math.abs(n[2]) > 0.999) position = along(position, v, -Math.sign(n[2]) * distance * 1e-4);
  return { target, position, half: canvas.height / (2 * view.scale), normal: n };
}

// Has the camera been turned away from the sketch's normal (the view cube, a standard view, a drag)? `look` is the direction the camera looks from
// (position minus target), `normal` the sketch's. Within half a degree counts as still normal to the sketch.
export function turnedAway(look, normal, degrees = 0.5) {
  const l = unit(look), n = unit(normal);
  return l[0] * n[0] + l[1] * n[1] + l[2] * n[2] < Math.cos(degrees * Math.PI / 180);
}

// The sketch on its plane in the model: each edge's outline (a list of (u, v) points) as pairs of model points, for line segments in the 3D view.
export function sketchSegments(plane, polylines) {
  const { origin, u, v } = sketchFrame(plane), out = [];
  const at = ([a, b]) => along(along(origin, u, a), v, b);
  for (const line of polylines || []) for (let i = 1; i < line.length; i++) out.push(at(line[i - 1]), at(line[i]));
  return out;
}

// Audit SK-019 (round 3): drawing and dragging while orbited. Where a ray (a pointer in the turned 3D view: `from` and `direction` in model metres)
// meets the sketch plane, as the editor's (u, v); null when it runs along the plane or the plane is behind it.
export function planeHit(plane, from, direction) {
  const { origin, u, v, n } = sketchFrame(plane), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const facing = dot(direction, n);
  if (Math.abs(facing) < 1e-9) return null;
  const k = dot([origin[0] - from[0], origin[1] - from[1], origin[2] - from[2]], n) / facing;
  if (!(k >= 0)) return null;
  const hit = along(from, direction, k), rel = [hit[0] - origin[0], hit[1] - origin[1], hit[2] - origin[2]];
  return [dot(rel, u), dot(rel, v)];
}
// A plane point (u, v) in the model (x, y, z).
export function planePoint(plane, [a, b]) {
  const { origin, u, v } = sketchFrame(plane);
  return along(along(origin, u, a), v, b);
}

// Where Orbit first turns the view to: from the normal, tipped 35 degrees down and a little to the side, so the plane is seen at a slant and the
// part behind it reads as 3D (the user turns it on from there).
export function orbitLook(plane) {
  const { u, v, n } = sketchFrame(plane), t = 35 * Math.PI / 180, side = unit(along(along([0, 0, 0], u, 0.45), v, -0.9));
  return unit(along(along([0, 0, 0], n, Math.cos(t)), side, Math.sin(t)));
}
