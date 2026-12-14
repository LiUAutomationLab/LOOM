// The 3D sketch editor's part in the 3D view (SC289): it draws the sketch being edited (points, edges, the rubber band of the edge being
// drawn, the snap under the mouse, the locked axis and the work plane) and turns the mouse into model points. The editor panel
// (Sketch3DEditor.jsx) owns the sketch and sends what to draw; this module answers with picks. While a 3D sketch is open its clicks
// belong to the sketch: the view's own selection does not see them, and a left drag on a sketch point (Select tool) moves the point
// instead of turning the view.
//
// Events (window):
//   mt-sketch3d-state  detail: { on, points: [{ name, at }], lines: [[p...]], selected: [name], preview: [[p...]], tool, lock: 'x'|'y'|'z'|null,
//                               anchor: [x, y, z] | null, plane: 'XY'|'XZ'|'YZ'|'view', planeAt: [x, y, z] }   (model metres)
//   mt-sketch3d-pick   detail: { type: 'hover'|'click'|'drag'|'drop'|'double', at, snap: { kind, label }, point: name | null }   sent by this module
import * as THREE from 'three';
import { AXES, WORK_PLANES, bestSnap, nearestOnAxis, rayOnPlane } from './sketch3dModel.js';

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const fromScene = ({ x, y, z }) => [x, -z, y];
const SNAP_COLOURS = { point: 0xe8710a, vertex: 0x16a34a, midpoint: 0x0d9488, edge: 0x0891b2, face: 0x2563eb, plane: 0x6b7280, axis: 0xdc2626 };
const AXIS_COLOURS = { x: 0xdc2626, y: 0x16a34a, z: 0x2563eb };
const SNAP_PX = 10, POINT_PX = 9;

export function attachSketch3D({ scene, getCamera, renderer, controls, container, wake = () => {}, meshes = () => [], active = () => true }) {
  let state = { on: false }, dragging = null, down = null, lastPick = null;
  const group = new THREE.Group();
  group.userData.sketch3d = true;
  scene.add(group);
  const raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
  const clearGroup = () => { for (const child of [...group.children]) { group.remove(child); child.geometry?.dispose(); child.material?.dispose(); } };
  const noPick = object => { object.raycast = () => {}; return object; };
  const polyline = (points, colour, options = {}) => noPick(new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(toScene)),
    new THREE.LineBasicMaterial({ color: colour, transparent: options.opacity !== undefined, opacity: options.opacity ?? 1, depthTest: options.depthTest ?? true })));
  const dots = (points, colours, size, depthTest = false) => {
    const geometry = new THREE.BufferGeometry().setFromPoints(points.map(toScene));
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(colours.flatMap(colour => new THREE.Color(colour).toArray()), 3));
    const object = noPick(new THREE.Points(geometry, new THREE.PointsMaterial({ size, sizeAttenuation: false, vertexColors: true, depthTest, transparent: true })));
    object.renderOrder = 30;
    return object;
  };
  const span = () => {   // how big the model is: the work plane grid and the axis line are drawn in proportion
    const box = new THREE.Box3();
    meshes().forEach(mesh => { if (mesh.visible) box.expandByObject(mesh); });
    (state.points || []).forEach(point => box.expandByPoint(toScene(point.at)));
    return box.isEmpty() ? 0.2 : Math.max(box.getSize(new THREE.Vector3()).length(), 0.02);
  };
  const redraw = () => {
    clearGroup();
    if (!state.on) { wake(); return; }
    const size = span();
    for (const line of state.lines || []) { group.add(polyline(line, 0xe8710a)); group.add(polyline(line, 0xe8710a, { opacity: 0.3, depthTest: false })); }
    for (const line of state.preview || []) group.add(polyline(line, 0xf59e0b, { opacity: 0.85, depthTest: false }));
    const selected = new Set(state.selected || []);
    if (state.points?.length) group.add(dots(state.points.map(point => point.at), state.points.map(point => selected.has(point.name) ? 0x2563eb : 0xe8710a), selected.size ? 10 : 9));
    if (state.lock && state.anchor) {
      const axis = AXES[state.lock], far = size * 3, a = state.anchor;
      group.add(polyline([[a[0] - axis[0] * far, a[1] - axis[1] * far, a[2] - axis[2] * far], [a[0] + axis[0] * far, a[1] + axis[1] * far, a[2] + axis[2] * far]], AXIS_COLOURS[state.lock], { opacity: 0.8, depthTest: false }));
    }
    if (state.tool && state.tool !== 'select' && state.plane !== 'view') {   // the work plane points land on away from any body
      const grid = noPick(new THREE.GridHelper(size * 1.5, 10, 0x94a3b8, 0xcbd5e1));
      grid.material.transparent = true; grid.material.opacity = 0.35; grid.material.depthWrite = false;
      const at = toScene(state.planeAt || [0, 0, 0]);
      grid.position.copy(at);
      if (state.plane === 'XZ') grid.rotation.x = Math.PI / 2;        // the scene's y is the model's z: a grid helper lies in the model's XY
      if (state.plane === 'YZ') grid.rotation.z = Math.PI / 2;
      group.add(grid);
    }
    if (lastPick?.at) group.add(dots([lastPick.at], [SNAP_COLOURS[lastPick.snap?.kind] || 0x6b7280], 13));
    wake();
  };
  // ---- the mouse to a model point
  const ray = event => {
    const rect = renderer.domElement.getBoundingClientRect(), camera = getCamera();
    pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    return { rect, camera, origin: fromScene(raycaster.ray.origin), direction: fromScene(raycaster.ray.direction), mouse: [event.clientX - rect.left, event.clientY - rect.top] };
  };
  const screenOf = (at, camera, rect) => { const p = toScene(at).project(camera); return [(p.x + 1) / 2 * rect.width, (1 - p.y) / 2 * rect.height, p.z]; };
  const pixels = (at, view) => { const [x, y, z] = screenOf(at, view.camera, view.rect); return z > 1 ? Infinity : Math.hypot(x - view.mouse[0], y - view.mouse[1]); };
  const snapAt = (event, skip = null) => {
    const view = ray(event), candidates = [];
    for (const point of state.points || []) if (point.name !== skip) candidates.push({ kind: 'point', at: point.at, px: pixels(point.at, view), label: point.name, point: point.name });
    const solids = meshes().filter(mesh => mesh.visible && mesh.userData?.objectId);
    const hit = raycaster.intersectObjects(solids, false).find(row => row.face);
    if (hit) {
      candidates.push({ kind: 'face', at: fromScene(hit.point), px: 0, label: 'on face' });
      const position = hit.object.geometry.getAttribute('position');
      for (const index of [hit.face.a, hit.face.b, hit.face.c]) {
        const at = fromScene(new THREE.Vector3().fromBufferAttribute(position, index).applyMatrix4(hit.object.matrixWorld));
        candidates.push({ kind: 'vertex', at, px: pixels(at, view), label: 'corner' });
      }
    }
    let budget = 40000;   // body edges (the drawn feature edges): the nearest point on one, and its middle
    for (const mesh of solids) {
      const edges = mesh.userData.edges, position = edges?.geometry?.getAttribute('position');
      if (!position) continue;
      for (let i = 0; i + 1 < position.count && budget > 0; i += 2, budget--) {
        const a = new THREE.Vector3().fromBufferAttribute(position, i).applyMatrix4(mesh.matrixWorld), b = new THREE.Vector3().fromBufferAttribute(position, i + 1).applyMatrix4(mesh.matrixWorld);
        const [ax, ay, az] = screenOf(fromScene(a), view.camera, view.rect), [bx, by, bz] = screenOf(fromScene(b), view.camera, view.rect);
        if (az > 1 || bz > 1) continue;
        const dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
        const t = length2 > 0 ? Math.min(1, Math.max(0, ((view.mouse[0] - ax) * dx + (view.mouse[1] - ay) * dy) / length2)) : 0;
        const px = Math.hypot(ax + t * dx - view.mouse[0], ay + t * dy - view.mouse[1]);
        if (px > SNAP_PX) continue;
        candidates.push({ kind: 'edge', at: fromScene(a.clone().lerp(b, t)), px, label: 'on edge' });
        const middle = fromScene(a.clone().lerp(b, 0.5));
        candidates.push({ kind: 'midpoint', at: middle, px: pixels(middle, view), label: 'midpoint' });
      }
    }
    const planeAt = state.planeAt || [0, 0, 0];
    const normal = state.plane === 'view' ? fromScene(view.camera.getWorldDirection(new THREE.Vector3()).negate()) : WORK_PLANES[state.plane] || WORK_PLANES.XY;
    const onPlane = rayOnPlane(view.origin, view.direction, planeAt, normal);
    if (onPlane) candidates.push({ kind: 'plane', at: onPlane, px: 0, label: state.plane === 'view' ? 'in space (facing you)' : `on the ${state.plane} plane` });
    if (state.lock && (dragging?.from || state.anchor)) {   // a locked axis: along it from the anchor, nearest the mouse; a snap only sets how far
      const anchor = dragging?.from || state.anchor, axis = AXES[state.lock];
      const snapped = bestSnap(candidates.filter(row => row.kind !== 'face' && row.kind !== 'plane'), SNAP_PX);
      const along = snapped ? (() => { const d = [0, 1, 2].map(k => snapped.at[k] - anchor[k]), s = d[0] * axis[0] + d[1] * axis[1] + d[2] * axis[2]; return anchor.map((c, k) => c + axis[k] * s); })()
        : nearestOnAxis(anchor, axis, view.origin, view.direction);
      return { kind: 'axis', at: along, label: `along ${state.lock.toUpperCase()}${snapped ? `, level with the ${snapped.label}` : ''}`, point: null };
    }
    return bestSnap(candidates, SNAP_PX);
  };
  const send = (type, pick) => window.dispatchEvent(new CustomEvent('mt-sketch3d-pick', { detail: { type, at: pick?.at || null, snap: pick ? { kind: pick.kind, label: pick.label } : null, point: pick?.dragged || (pick?.kind === 'point' ? pick.point : null) } }));
  const live = () => state.on && active();
  const onDown = event => {
    if (!live() || event.button !== 0) return;
    down = [event.clientX, event.clientY];
    if (state.tool === 'select') {
      const view = ray(event), point = (state.points || []).map(row => ({ row, px: pixels(row.at, view) })).filter(row => row.px <= POINT_PX).sort((a, b) => a.px - b.px)[0]?.row;
      const pick = point ? { kind: 'point', at: point.at, point: point.name, label: point.name } : null;
      if (pick) {   // a sketch point (whatever the axis lock says): drag it, the view does not turn
        dragging = { name: point.name, from: point.at };
        controls.enabled = false;
        event.stopPropagation(); event.preventDefault();
        send('click', pick);
      }
    }
  };
  let moveFrame = 0;
  const onMove = event => {
    if (!live()) return;
    if (dragging) { event.stopPropagation(); }
    window.cancelAnimationFrame(moveFrame);
    const copy = { clientX: event.clientX, clientY: event.clientY };
    moveFrame = window.requestAnimationFrame(() => {
      const pick = snapAt(copy, dragging?.name || null);
      lastPick = pick;
      const far = down ? Math.hypot(copy.clientX - down[0], copy.clientY - down[1]) > 3 : true;
      if (dragging && pick && far) send('drag', { ...pick, dragged: dragging.name });
      else if (dragging) return;
      else send('hover', pick);
      redraw();
    });
  };
  let releasing = false;
  const onUp = event => {
    if (releasing || !live() || event.button !== 0) return;
    const moved = down ? Math.hypot(event.clientX - down[0], event.clientY - down[1]) : 99;
    down = null;
    if (dragging) {
      const pick = moved > 3 ? snapAt(event, dragging.name) : null;   // a click on a point only selects it: it stays where it is
      if (pick) send('drop', { ...pick, dragged: dragging.name });
      dragging = null; controls.enabled = true;
      event.stopPropagation();
      return;
    }
    if (moved > 5) return;   // the view was turned: not a click
    // The view's own selection must not see a click that places a sketch point, but the orbit controls saw the press and wait for the
    // release: they get one far from the press, which the view reads as a drag (no selection) and the controls as the end of it.
    event.stopPropagation();
    send('click', snapAt(event));
    releasing = true;
    try { renderer.domElement.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerId: event.pointerId, pointerType: event.pointerType, button: 0, clientX: event.clientX + 10000, clientY: event.clientY + 10000 })); } finally { releasing = false; }
  };
  const swallow = event => { if (live()) { event.stopPropagation(); if (event.type === 'dblclick') send('double', null); } };
  container.addEventListener('pointerdown', onDown, true);
  container.addEventListener('pointermove', onMove, true);
  container.addEventListener('pointerup', onUp, true);
  container.addEventListener('dblclick', swallow, true);
  container.addEventListener('click', swallow, true);
  const onState = event => {
    if (!active()) return;
    state = { ...(event.detail || { on: false }) };
    if (!state.on) { lastPick = null; if (dragging) { dragging = null; controls.enabled = true; } }
    renderer.domElement.style.cursor = state.on ? (state.tool === 'select' ? '' : 'crosshair') : '';
    redraw();
  };
  window.addEventListener('mt-sketch3d-state', onState);
  return {
    dispose() {
      window.cancelAnimationFrame(moveFrame);
      window.removeEventListener('mt-sketch3d-state', onState);
      container.removeEventListener('pointerdown', onDown, true);
      container.removeEventListener('pointermove', onMove, true);
      container.removeEventListener('pointerup', onUp, true);
      container.removeEventListener('dblclick', swallow, true);
      container.removeEventListener('click', swallow, true);
      clearGroup(); scene.remove(group);
    },
  };
}
