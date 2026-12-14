// The orientation gizmo in the corner of the 3D view: where each model axis points on screen for the current camera.
// Model coordinates are Z-up; the scene is Y-up, so a model direction (x, y, z) is the scene direction (x, z, -y).
// Pure maths, so the rules are tested without a browser.

// The six ends of the three axes. `id` is the named view that looks from that end, so a click can snap to it.
export const GIZMO_ENDS = [
  { id: 'right', axis: 'X', positive: true, model: [1, 0, 0] },
  { id: 'left', axis: 'X', positive: false, model: [-1, 0, 0] },
  { id: 'back', axis: 'Y', positive: true, model: [0, 1, 0] },
  { id: 'front', axis: 'Y', positive: false, model: [0, -1, 0] },
  { id: 'top', axis: 'Z', positive: true, model: [0, 0, 1] },
  { id: 'bottom', axis: 'Z', positive: false, model: [0, 0, -1] },
];

// Audit PF-059 (2026-12-08): the 12 edge and 8 corner views of a view cube, as small dots between the axis ends: 26 views in all with the
// six ends. `id` is `dir:x,y,z` (the direction from the model to the camera, Z up), which namedViews.presetPose turns into a camera.
const WORDS = { 1: ['right', 'back', 'top'], '-1': ['left', 'front', 'bottom'] };
const nameOf = model => model.map((value, axis) => (value ? WORDS[value][axis] : '')).filter(Boolean).reverse().join(' ');
export const GIZMO_DIAGONALS = (() => {
  const out = [];
  for (const x of [-1, 0, 1]) for (const y of [-1, 0, 1]) for (const z of [-1, 0, 1]) {
    const count = Math.abs(x) + Math.abs(y) + Math.abs(z);
    if (count < 2) continue;
    const model = [x, y, z], length = Math.sqrt(count);
    out.push({ id: `dir:${x},${y},${z}`, kind: count === 2 ? 'edge' : 'corner', label: nameOf(model), model: model.map(value => value / length) });
  }
  return out;
})();

const toScene = ([x, y, z]) => [x, z, -y];

// A scene vector as the camera sees it: x to the right, y up, z toward the viewer. `q` is the camera's quaternion
// [x, y, z, w]; the camera's view is turned back by the inverse (conjugate) rotation.
export function intoCamera(q, vector) {
  const [qx, qy, qz, w] = [-q[0], -q[1], -q[2], q[3]], [x, y, z] = vector;
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  return [x + w * tx + (qy * tz - qz * ty), y + w * ty + (qz * tx - qx * tz), z + w * tz + (qx * ty - qy * tx)];
}

// Each axis end placed in a square of `radius` around the centre (screen y grows downward), with its depth:
// 1 points at the viewer, -1 points away. Farthest first, so drawing in this order puts near ends on top.
export function gizmoEnds(quaternion, radius = 1, ends = GIZMO_ENDS) {
  return ends.map(end => {
    const [x, y, depth] = intoCamera(quaternion, toScene(end.model));
    return { ...end, x: x * radius, y: -y * radius, depth };
  }).sort((a, b) => a.depth - b.depth);
}
