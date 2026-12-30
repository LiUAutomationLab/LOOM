// Assemble > Motion in the 3D view (work package P4 follow-ups): contact markers, scrubbing a motion study, the trace of a point, the reach target, and
// dragging a jointed part to drive its joint. The server measures everything (mtstudio/motion/viewport.py, assembly_study.py); this module turns it into
// poses and overlay objects. Nothing here changes the model: a drag only sends the joint value it ends on, and the Drag parts tab writes it.
//
// Events (window), all in model metres and model axes (the scene's axes are (x, z, -y) of the model's):
//   mt-motion-overlay  detail: { contacts?, trace?, target? } | null   draw or replace those layers (a key set to null clears that layer; null clears all)
//                      contacts: contact rows ({a, b, state, at}); trace: [[x, y, z]...]; target: [x, y, z]; trails: [[[x, y, z]...]...] (exploded views)
//   mt-joint-drag      detail: { handles } | null                       turn dragging on for these joint handles (motion.handles), or off
//   mt-joint-dragging  detail: { parameter, value, unit, text }         sent by this module while a part is dragged
//   mt-try-dragging    detail: as mt-joint-dragging                      sent instead of it (and of a pose) for handles with `live` (ui/src/tryit)
//   mt-joint-dragged   detail: { parameter, value, unit, text }         sent when the drag ends: the value to write
//   mt-body-pose       (existing) sent by this module: the poses of the dragged parts, null when the drag is done
import * as THREE from 'three';

export const toScene = ([x, y, z]) => [x, z, -y];
export const fromScene = ([x, y, z]) => [x, -z, y];

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = a => Math.hypot(a[0], a[1], a[2]);

/** A joint value as the MT file writes it: "30 deg", "12.5 mm" (ten significant digits, like the server's _value_text). */
export function valueText(value, unit) {
  const text = String(Number(Number(value).toPrecision(10)));
  return unit ? `${text} ${unit}` : text;
}

/** A rigid move [[r11, r12, r13, tx], [..], [..]] (x -> R x + t) as the 3D view's pose: turn by `angle` about `axis` through the origin, then `move`. */
export function poseFromMatrix(m) {
  const R = m.map(row => row.slice(0, 3)), move = m.map(row => row[3]);
  const skew = [R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]], s = norm(skew);
  const angle = Math.atan2(s / 2, (R[0][0] + R[1][1] + R[2][2] - 1) / 2);
  let axis = s > 1e-12 ? mul(skew, 1 / s) : [0, 0, 1];
  if (s <= 1e-12 && angle > 1) {   // a half turn: the axis is the column of R + I that is not zero
    const k = [0, 1, 2].reduce((best, i) => (R[i][i] > R[best][best] ? i : best), 0), col = [0, 1, 2].map(i => R[i][k] + (i === k ? 1 : 0));
    axis = mul(col, 1 / (norm(col) || 1));
  }
  return { pivot: [0, 0, 0], axis, angle, move };
}

/** {mesh id: pose} for one frame of a motion study (frame.poses from motion.study), or null when nothing moves in it. */
export function framePoses(frame) {
  const entries = Object.entries(frame?.poses || {});
  return entries.length ? Object.fromEntries(entries.map(([id, m]) => [id, poseFromMatrix(m)])) : null;
}

/** Markers for contact rows: red where parts run into each other, amber where they touch; rows without a place are left out. */
export function contactMarkers(contacts) {
  return (contacts || []).filter(row => Array.isArray(row?.at) && row.at.length === 3).map(row => ({
    at: row.at, state: row.state, color: row.state === 'overlap' ? '#e5484d' : '#f5a623',
    label: `${row.a} ${row.state === 'overlap' ? 'runs into' : 'touches'} ${row.b}`,
  }));
}

/** The study frame at slider position `index` (clamped), with what the view shows for it: poses, contact markers and a label. */
export function scrubFrame(study, index) {
  const frames = study?.frames || [];
  if (!frames.length) return null;
  const at = Math.max(0, Math.min(frames.length - 1, Math.round(Number(index) || 0))), frame = frames[at];
  const hits = (frame.contacts || []).filter(row => row.state === 'overlap').length;
  return { index: at, frame, poses: frame.ok ? framePoses(frame) : null, contacts: frame.ok ? contactMarkers(frame.contacts) : [],
    label: `${frame.values ? '' : `${study.parameter} = `}${frame.text}${frame.ok ? (hits ? `: ${hits} pair${hits > 1 ? 's' : ''} run into each other` : '') : `: does not build (${frame.error || 'stopped'})`}` };
}

/** The traced path (motion.trace result) as points for the view: [[x, y, z], ...] in metres. */
export const tracePath = result => (result?.path || []).map(row => row.point).filter(p => Array.isArray(p) && p.length === 3);

/** A point picked in the 3D view (mt-point-picked detail) as the Reach point form's target fields, in millimetres. */
export function reachTarget(detail) {
  const p = detail?.point;
  if (!Array.isArray(p) || p.length !== 3 || !p.every(Number.isFinite)) return null;
  const [x, y, z] = p.map(v => String(Number((v * 1000).toPrecision(9)) + 0));
  return { x, y, z };
}

/** The handle that drives a mesh: the first handle (joint) that moves it. */
export const handleFor = (handles, meshId) => (handles || []).find(handle => (handle.meshes || []).includes(meshId)) || null;

/** Where a ray (origin, unit direction) meets the plane through `point` square to `normal`, or null when it runs along the plane. */
export function rayPlane(origin, direction, point, normal) {
  const along = dot(direction, normal);
  if (Math.abs(along) < 1e-9) return null;
  return add(origin, mul(direction, dot(sub(point, origin), normal) / along));
}

/** How far along the line (point, unit direction) its nearest point to a ray lies, or null when they run parallel. */
export function lineParameter(point, direction, origin, ray) {
  const w = sub(point, origin), b = dot(direction, ray), d = dot(direction, w), e = dot(ray, w), denominator = 1 - b * b;
  if (denominator < 1e-9) return null;
  return (b * e - d) / denominator;
}

/** The signed angle (rad, right hand about `axis`) from vector a to vector b, both seen square to the axis. */
export function angleAbout(axis, a, b) {
  const pa = sub(a, mul(axis, dot(a, axis))), pb = sub(b, mul(axis, dot(b, axis)));
  return Math.atan2(dot(axis, cross(pa, pb)), dot(pa, pb));
}

/** Keep a turn continuous past half a turn: the angle nearest to `previous` that is `next` plus whole turns. */
export const unwrap = (previous, next) => next + 2 * Math.PI * Math.round((previous - next) / (2 * Math.PI));

const clamp = (value, handle) => Math.min(handle.max ?? Infinity, Math.max(handle.min ?? -Infinity, value));

/** Start a drag on `handle` at the model point `hit`: the state dragTo moves on. */
export const startDrag = (handle, hit) => ({ handle, hit, start: handle.value, turned: 0, value: handle.value });

/** The joint value a drag reaches with the pointer's ray (origin, unit direction; model coordinates): a revolute joint turns by the pointer's angle about
 * its axis in the plane through the grabbed point, a slider moves by the pointer's travel along its axis; within the joint's stops. Returns the new state. */
export function dragTo(state, origin, direction) {
  const { handle, hit, start } = state, axis = handle.axis;
  if (handle.kind === 'revolute') {
    const at = rayPlane(origin, direction, hit, axis);
    if (!at) return state;
    const turned = unwrap(state.turned, angleAbout(axis, sub(hit, handle.point), sub(at, handle.point)));
    return { ...state, turned, value: clamp(start + turned / handle.rate, handle) };
  }
  const travel = lineParameter(hit, axis, origin, direction);
  if (travel === null) return state;
  return { ...state, value: clamp(start + travel / handle.rate, handle) };
}

/** {mesh id: pose} for the parts a handle moves when its joint goes from `start` to `value` (the move is rigid with the joint). */
export function dragPoses(handle, start, value) {
  const amount = (value - start) * handle.rate;
  const pose = handle.kind === 'revolute' ? { pivot: handle.point, axis: handle.axis, angle: amount, move: [0, 0, 0] } : { pivot: [0, 0, 0], axis: [0, 0, 1], angle: 0, move: mul(handle.axis, amount) };
  return Object.fromEntries((handle.meshes || []).map(id => [id, pose]));
}

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

/** The overlay and the drag in a live scene. ctx: { scene, getCamera, renderer, controls, wake, meshes: () => Map(id -> THREE.Mesh) }. Returns { dispose }. */
export function attachMotionViewport({ scene, getCamera, renderer, controls, wake = () => {}, meshes }) {
  const group = new THREE.Group();
  group.name = 'motion-overlay';
  scene.add(group);
  const layers = { contacts: null, trace: null, target: null, trails: null };
  const disposeObject = object => object.traverse(child => { child.geometry?.dispose(); child.material?.dispose(); });
  const size = () => {
    const box = new THREE.Box3();
    for (const mesh of meshes().values()) if (mesh.visible) box.expandByObject(mesh);
    return box.isEmpty() ? 0.1 : box.getSize(new THREE.Vector3()).length();
  };
  const onTop = object => { object.renderOrder = 40; if (object.material) { object.material.depthTest = false; object.material.transparent = true; } object.raycast = () => {}; return object; };
  const dot3 = (at, color, radius) => { const ball = onTop(new THREE.Mesh(new THREE.SphereGeometry(radius, 16, 12), new THREE.MeshBasicMaterial({ color }))); ball.position.fromArray(toScene(at)); return ball; };
  const build = (key, value) => {
    const r = size() * 0.008;
    const layer = new THREE.Group();
    if (key === 'contacts') contactMarkers(value).forEach(marker => { const ball = dot3(marker.at, marker.color, r * 0.7); ball.userData.label = marker.label; layer.add(ball); });
    if (key === 'trace' && value?.length) {
      const line = onTop(new THREE.Line(new THREE.BufferGeometry().setFromPoints(value.map(p => new THREE.Vector3(...toScene(p)))), new THREE.LineBasicMaterial({ color: 0xe8710a })));
      layer.add(line, dot3(value[0], 0x2e9e5b, r * 0.55), dot3(value[value.length - 1], 0xe8710a, r * 0.55));
    }
    if (key === 'trails') for (const points of value) {      // the way each part of an exploded view went: a dashed line behind the parts in front of it
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(p => new THREE.Vector3(...toScene(p)))), new THREE.LineDashedMaterial({ color: 0x6b7a88, dashSize: r * 1.2, gapSize: r * 0.8 }));
      line.computeLineDistances(); line.raycast = () => {};
      layer.add(line);
    }
    if (key === 'target' && value) {
      layer.add(dot3(value, 0x3d86dc, r * 0.6));
      const s = r * 2.5, c = new THREE.Vector3(...toScene(value));
      const cross3 = [[s, 0, 0], [0, s, 0], [0, 0, s]].flatMap(([x, y, z]) => [c.clone().add(new THREE.Vector3(x, y, z)), c.clone().sub(new THREE.Vector3(x, y, z))]);
      layer.add(onTop(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(cross3), new THREE.LineBasicMaterial({ color: 0x3d86dc }))));
    }
    return layer;
  };
  const setLayer = (key, value) => {
    if (layers[key]) { group.remove(layers[key]); disposeObject(layers[key]); layers[key] = null; }
    if (value && (!Array.isArray(value) || value.length)) { layers[key] = build(key, value); group.add(layers[key]); }
  };
  const onOverlay = event => {
    const detail = event.detail;
    if (!detail) Object.keys(layers).forEach(key => setLayer(key, null));
    else Object.keys(layers).forEach(key => { if (key in detail) setLayer(key, detail[key]); });
    wake();
  };
  window.addEventListener('mt-motion-overlay', onOverlay);

  // dragging jointed parts
  let handles = null, drag = null;
  const raycaster = new THREE.Raycaster();
  const rayAt = event => {
    const rect = renderer.domElement.getBoundingClientRect();
    raycaster.setFromCamera(new THREE.Vector2(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1), getCamera());
    return raycaster;
  };
  const modelRay = ray => [fromScene(ray.ray.origin.toArray()), fromScene(ray.ray.direction.toArray())];
  const send = (name, state) => fire(name, { parameter: state.handle.parameter, value: state.value, unit: state.handle.unit, text: valueText(state.value, state.handle.unit) });
  const host = renderer.domElement.parentElement || renderer.domElement;
  const down = event => {
    if (!handles?.length || event.button !== 0) return;
    const ray = rayAt(event), pool = [...meshes().entries()].filter(([id, mesh]) => mesh.visible && handleFor(handles, id));
    const hit = ray.intersectObjects(pool.map(([, mesh]) => mesh), false)[0];
    if (!hit) return;
    const handle = handleFor(handles, hit.object.userData.objectId);
    if (!handle) return;
    drag = startDrag(handle, fromScene(hit.point.toArray()));
    if (controls) controls.enabled = false;
    renderer.domElement.style.cursor = 'grabbing';
    event.stopPropagation(); event.preventDefault();
  };
  const move = event => {
    if (!drag) return;
    const [origin, direction] = modelRay(rayAt(event));
    drag = dragTo(drag, origin, direction);
    if (drag.handle.live) send('mt-try-dragging', drag);   // Simulation > Motion > By hand poses the whole model itself, and writes nothing
    else { fire('mt-body-pose', { poses: dragPoses(drag.handle, drag.start, drag.value) }); send('mt-joint-dragging', drag); }
    wake();
    event.stopPropagation();
  };
  const up = event => {
    if (!drag) return;
    const done = drag;
    drag = null;
    if (controls) controls.enabled = true;
    renderer.domElement.style.cursor = '';
    event.stopPropagation();
    if (done.handle.live) return;
    if (done.value !== done.start) send('mt-joint-dragged', done);
    else fire('mt-body-pose', { poses: null });
  };
  host.addEventListener('pointerdown', down, true); host.addEventListener('pointermove', move, true); host.addEventListener('pointerup', up, true);
  const onDragMode = event => { handles = event.detail?.handles || null; if (!handles && drag) { drag = null; if (controls) controls.enabled = true; } };
  window.addEventListener('mt-joint-drag', onDragMode);

  return {
    dispose() {
      window.removeEventListener('mt-motion-overlay', onOverlay); window.removeEventListener('mt-joint-drag', onDragMode);
      host.removeEventListener('pointerdown', down, true); host.removeEventListener('pointermove', move, true); host.removeEventListener('pointerup', up, true);
      Object.keys(layers).forEach(key => setLayer(key, null));
      scene.remove(group);
    },
  };
}
