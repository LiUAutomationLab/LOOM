// The 3D sketch editor's part in the 3D view (SC289): it draws the sketch being edited (points, edges, the rubber band of the edge being
// drawn, the snap under the mouse, the locked axis and the work plane) and turns the mouse into model points. The editor panel
// (Sketch3DEditor.jsx) owns the sketch and sends what to draw; this module answers with picks. While a 3D sketch is open its clicks
// belong to the sketch: the view's own selection does not see them, and a left drag on a sketch point (Select tool) moves the point
// instead of turning the view.
//
// Events (window):
//   mt-sketch3d-state  detail: { on, points: [{ name, at, held }], lines: [[p...]], selected: [name], preview: [[p...]], tool, lock: 'x'|'y'|'z'|null,
//                               anchor: [x, y, z] | null, plane: 'XY'|'XZ'|'YZ'|'view', planeAt: [x, y, z],
//                               names: the edge each line is drawn for (null: not one), marks: sizes and relations (sketch3dMarks.js) }   (model metres)
//                               planes: [{ output, name, points: [p...] }]: the model's work planes, drawn while Select is on, to be clicked
// Only what can be seen is snapped to: a point, a corner or an edge with a part in front of it is not (sightLine.js).
//   mt-sketch3d-pick   detail: { type: 'hover'|'click'|'drag'|'drop'|'double', at, snap: { kind, label, objectId, way, origin: a joint origin's name }, point: name | null, datum: a work plane's output | null,
//                               edge: name | null, mark: its index | null, client: [x, y] }   sent by this module
import * as THREE from 'three';
import { AXES, WORK_PLANES, bestSnap, nearestOnAxis, rayOnPlane } from './sketch3dModel.js';
import { sketchMarks } from './sketch3dMarks.js';
import { sightLine, worldPerPixel } from '../sightLine.js';
import { originPlaces } from '../mateSnaps.js';

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const fromScene = ({ x, y, z }) => [x, -z, y];
const SNAP_COLOURS = { point: 0xe8710a, origin: 0x7c3aed, vertex: 0x16a34a, midpoint: 0x0d9488, edge: 0x0891b2, face: 0x2563eb, plane: 0x6b7280, axis: 0xdc2626 };
const AXIS_COLOURS = { x: 0xdc2626, y: 0x16a34a, z: 0x2563eb };
const SNAP_PX = 10, POINT_PX = 9;

export function attachSketch3D({ scene, getCamera, renderer, controls, container, wake = () => {}, meshes = () => [], keeps = () => true, active = () => true }) {
  let state = { on: false }, dragging = null, down = null, lastPick = null, overPlane = null;
  const group = new THREE.Group();
  group.userData.sketch3d = true;
  scene.add(group);
  const marks = sketchMarks({ getCamera, renderer, container });
  const raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
  const shown = () => meshes().filter(mesh => mesh.visible && mesh.userData?.objectId);
  const sight = sightLine({ getCamera, meshes: shown, keeps, height: () => renderer.domElement.clientHeight });
  // The sketch's points that a part hides, worked out when the points or the eye moved: they are drawn faint. Not while the view is being turned.
  let hiddenNow = new Set(), hiddenFor = '';
  const hiddenPoints = () => {
    if (down && !dragging) return hiddenNow;
    const camera = getCamera(), key = JSON.stringify([(state.points || []).map(row => row.at), [...camera.matrixWorld.elements], camera.zoom, shown().map(mesh => mesh.uuid + mesh.geometry.uuid)]);
    if (key !== hiddenFor) { hiddenFor = key; hiddenNow = new Set((state.points || []).slice(0, 200).filter(row => sight.hides(toScene(row.at))).map(row => row.name)); }
    return hiddenNow;
  };
  const joints = () => shown().flatMap(mesh => originPlaces(mesh.userData.preview?.ports).map(row => ({ ...row, mesh })));
  const clearGroup = () => { for (const child of [...group.children]) { group.remove(child); child.geometry?.dispose(); child.material?.dispose(); } };
  const noPick = object => { object.raycast = () => {}; return object; };
  const polyline = (points, colour, options = {}) => noPick(new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(toScene)),
    new THREE.LineBasicMaterial({ color: colour, transparent: options.opacity !== undefined, opacity: options.opacity ?? 1, depthTest: options.depthTest ?? true })));
  // Two looks of a point: a full round dot is held to the model, a ring is not (`ring`).
  const looks = {}, look = ring => {
    if (looks[ring]) return looks[ring];
    const canvas = document.createElement('canvas'), context = canvas.getContext('2d');
    canvas.width = canvas.height = 64;
    context.strokeStyle = context.fillStyle = '#ffffff'; context.lineWidth = 13;
    context.beginPath(); context.arc(32, 32, ring ? 24 : 30, 0, 2 * Math.PI); if (ring) context.stroke(); else context.fill();
    return looks[ring] = new THREE.CanvasTexture(canvas);
  };
  const dots = (points, colours, size, depthTest = false, ring = null, opacity = 1) => {
    const geometry = new THREE.BufferGeometry().setFromPoints(points.map(toScene));
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(colours.flatMap(colour => new THREE.Color(colour).toArray()), 3));
    const object = noPick(new THREE.Points(geometry, new THREE.PointsMaterial({ size, sizeAttenuation: false, vertexColors: true, depthTest, transparent: true, opacity, ...(ring === null ? {} : { map: look(ring), alphaTest: 0.2 }) })));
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
    const size = span(), chosen = new Set(state.selected || []);
    (state.lines || []).forEach((line, index) => {
      const on = chosen.has(state.names?.[index]), colour = on ? 0x2563eb : 0xe8710a;
      group.add(polyline(line, colour)); group.add(polyline(line, colour, { opacity: on ? 0.8 : 0.3, depthTest: false }));
    });
    for (const object of marks.objects(state.marks || [], size)) group.add(object);
    for (const line of state.preview || []) group.add(polyline(line, 0xf59e0b, { opacity: 0.85, depthTest: false }));
    const behind = hiddenPoints(), origins = joints();
    for (const ring of [true, false]) for (const faint of [true, false]) {
      const its = (state.points || []).filter(point => Boolean(point.held) !== ring && behind.has(point.name) === faint);
      if (its.length) group.add(dots(its.map(point => point.at), its.map(point => chosen.has(point.name) ? 0x2563eb : ring ? 0xe8710a : 0x16a34a), 12, false, ring, faint ? 0.45 : 1));
    }
    if (origins.length) group.add(dots(origins.map(row => row.at), origins.map(() => SNAP_COLOURS.origin), 7, true));
    if (state.tool === 'select') for (const plane of state.planes || []) {
      const on = overPlane === plane.output;
      group.add(polyline(plane.points, on ? 0x2563eb : 0x64748b)); group.add(polyline(plane.points, on ? 0x2563eb : 0x64748b, { opacity: 0.3, depthTest: false }));
    }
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
    const solids = shown();
    const hit = raycaster.intersectObjects(solids, false).find(row => row.face && keeps(row));
    for (const row of joints()) candidates.push({ kind: 'origin', at: row.at, px: pixels(row.at, view), label: `joint origin ${row.name}`, objectId: row.mesh.userData.objectId, origin: row.name, mesh: row.mesh });
    // Only what is in sight, and of several the one nearest the eye
    const sure = new Map(), inSight = row => { if (!sure.has(row)) sure.set(row, !(row.mesh ? sight.hidesOwn(toScene(row.at), row.mesh) : sight.hides(toScene(row.at)))); return sure.get(row); };
    const eye = row => sight.distance(toScene(row.at)), near = hit ? hit.distance : sight.distance(toScene(state.planeAt || [0, 0, 0]));
    const best = rows => bestSnap(rows, SNAP_PX, { seen: inSight, far: eye, step: SNAP_PX * worldPerPixel(view.camera, view.rect.height, near) });
    if (hit) {
      const objectId = hit.object.userData.objectId, way = fromScene(hit.face.normal.clone().transformDirection(hit.object.matrixWorld));
      candidates.push({ kind: 'face', at: fromScene(hit.point), px: 0, label: 'on face', objectId, way });
      const position = hit.object.geometry.getAttribute('position');
      for (const index of [hit.face.a, hit.face.b, hit.face.c]) {
        const at = fromScene(new THREE.Vector3().fromBufferAttribute(position, index).applyMatrix4(hit.object.matrixWorld));
        candidates.push({ kind: 'vertex', at, px: pixels(at, view), label: 'corner', objectId, way });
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
        const end = t === 0 || t === 1;      // past the end of the edge: its corner, also where the mouse is just off the part
        candidates.push({ kind: end ? 'vertex' : 'edge', at: fromScene(a.clone().lerp(b, t)), px, label: end ? 'corner' : 'on edge', objectId: mesh.userData.objectId });
        const middle = fromScene(a.clone().lerp(b, 0.5));
        candidates.push({ kind: 'midpoint', at: middle, px: pixels(middle, view), label: 'midpoint', objectId: mesh.userData.objectId });
      }
    }
    const planeAt = state.planeAt || [0, 0, 0];
    const normal = state.plane === 'view' ? fromScene(view.camera.getWorldDirection(new THREE.Vector3()).negate()) : WORK_PLANES[state.plane] || WORK_PLANES.XY;
    const onPlane = rayOnPlane(view.origin, view.direction, planeAt, normal);
    if (onPlane) candidates.push({ kind: 'plane', at: onPlane, px: 0, label: state.plane === 'view' ? 'in space (facing you)' : `on the ${state.plane} plane` });
    if (state.lock && (dragging?.from || state.anchor)) {   // a locked axis: along it from the anchor, nearest the mouse; a snap only sets how far
      const anchor = dragging?.from || state.anchor, axis = AXES[state.lock];
      const snapped = best(candidates.filter(row => row.kind !== 'face' && row.kind !== 'plane'));
      const along = snapped ? (() => { const d = [0, 1, 2].map(k => snapped.at[k] - anchor[k]), s = d[0] * axis[0] + d[1] * axis[1] + d[2] * axis[2]; return anchor.map((c, k) => c + axis[k] * s); })()
        : nearestOnAxis(anchor, axis, view.origin, view.direction);
      return { kind: 'axis', at: along, label: `along ${state.lock.toUpperCase()}${snapped ? `, level with the ${snapped.label}` : ''}`, point: null };
    }
    return best(candidates);
  };
  const send = (type, pick, more = {}) => window.dispatchEvent(new CustomEvent('mt-sketch3d-pick', { detail: { type, at: pick?.at || null, snap: pick ? { kind: pick.kind, label: pick.label, objectId: pick.objectId, way: pick.way, ...(pick.origin ? { origin: pick.origin } : {}) } : null,
    point: pick?.dragged || (pick?.kind === 'point' ? pick.point : null), ...more } }));
  // With Select: the mark under the mouse, or the edge of the sketch there ({ mark } or { edge }, or nothing).
  const sketchAt = event => {
    const view = ray(event), mark = marks.under(view.mouse, at => screenOf(at, view.camera, view.rect));
    if (mark >= 0) return { mark };
    let best = { px: 7, edge: null };
    (state.lines || []).forEach((line, index) => {
      if (!state.names?.[index]) return;
      const spots = line.map(at => screenOf(at, view.camera, view.rect));
      for (let i = 1; i < spots.length; i++) {
        const [a, b] = [spots[i - 1], spots[i]], d = [b[0] - a[0], b[1] - a[1]], length2 = d[0] * d[0] + d[1] * d[1];
        if (a[2] > 1 || b[2] > 1) continue;
        const t = length2 > 0 ? Math.min(1, Math.max(0, ((view.mouse[0] - a[0]) * d[0] + (view.mouse[1] - a[1]) * d[1]) / length2)) : 0;
        const px = Math.hypot(a[0] + t * d[0] - view.mouse[0], a[1] + t * d[1] - view.mouse[1]);
        if (px < best.px) best = { px, edge: state.names[index] };
      }
    });
    return best.edge ? { edge: best.edge } : {};
  };
  // With Select: the work plane whose outline is under the mouse or, with Shift, the one seen there. A part in front of it hides it.
  const planeAt = event => {
    const view = ray(event);
    let best = null;
    for (const { output, name, points } of state.tool === 'select' ? state.planes || [] : []) {
      const spots = points.map(at => screenOf(at, view.camera, view.rect));
      for (let i = 1; i < points.length; i++) {
        const [a, b] = [spots[i - 1], spots[i]], d = [b[0] - a[0], b[1] - a[1]], length2 = d[0] * d[0] + d[1] * d[1];
        if (a[2] > 1 || b[2] > 1) continue;
        const t = length2 > 0 ? Math.min(1, Math.max(0, ((view.mouse[0] - a[0]) * d[0] + (view.mouse[1] - a[1]) * d[1]) / length2)) : 0;
        const at = points[i - 1].map((value, axis) => value + (points[i][axis] - value) * t), px = pixels(at, view);
        if (px <= 7 && (!best || px < best.px) && !sight.hides(toScene(at))) best = { output, name, at, px };
      }
      if (!event.shiftKey || best) continue;
      const u = points[1].map((value, axis) => value - points[0][axis]), v = points[3].map((value, axis) => value - points[0][axis]);
      const square = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], at = rayOnPlane(view.origin, view.direction, points[0], square);
      const share = at && [u, v].map(side => side.reduce((sum, value, axis) => sum + value * (at[axis] - points[0][axis]), 0) / side.reduce((sum, value) => sum + value * value, 0));
      if (share?.every(value => value >= 0 && value <= 1) && !sight.hides(toScene(at))) best = { output, name, at, px: 8 };
    }
    return best;
  };
  const live = () => state.on && active();
  const onDown = event => {
    if (!live() || event.button !== 0) return;
    down = [event.clientX, event.clientY];
    if (state.tool === 'select') {
      // its points are drawn over the parts (faint when hidden): one in sight goes first, then the one nearest the eye
      const view = ray(event), behind = hiddenPoints(), under = (state.points || []).map(row => ({ row, kind: 'point', at: row.at, px: pixels(row.at, view) }));
      const point = (bestSnap(under, POINT_PX, { seen: ({ row }) => !behind.has(row.name), far: ({ at }) => sight.distance(toScene(at)), step: POINT_PX * worldPerPixel(view.camera, view.rect.height, sight.distance(toScene(state.planeAt || [0, 0, 0]))) }) || bestSnap(under, POINT_PX))?.row;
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
  const place = event => ({ client: [event.clientX, event.clientY] });
  const onMove = event => {
    if (!live()) return;
    if (dragging) { event.stopPropagation(); }
    window.cancelAnimationFrame(moveFrame);
    const copy = { clientX: event.clientX, clientY: event.clientY, shiftKey: event.shiftKey };
    moveFrame = window.requestAnimationFrame(() => {
      const plane = !dragging && !down && planeAt(copy), pick = plane ? { kind: 'plane', at: plane.at, label: `work plane ${plane.name}` } : snapAt(copy, dragging?.name || null);
      lastPick = pick; overPlane = plane?.output || null;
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
    const under = state.tool === 'select' ? sketchAt(event) : {}, plane = state.tool === 'select' && !under.edge && under.mark === undefined && planeAt(event);
    send('click', snapAt(event), { ...under, ...(plane ? { datum: plane.output } : {}), ...place(event) });
    releasing = true;
    try { renderer.domElement.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerId: event.pointerId, pointerType: event.pointerType, button: 0, clientX: event.clientX + 10000, clientY: event.clientY + 10000 })); } finally { releasing = false; }
  };
  const swallow = event => { if (live()) { event.stopPropagation(); if (event.type === 'dblclick') send('double', null, state.tool === 'select' ? { ...sketchAt(event), ...place(event) } : {}); } };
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
      clearGroup(); marks.dispose(); sight.dispose(); Object.values(looks).forEach(map => map.dispose()); scene.remove(group);
    },
  };
}
