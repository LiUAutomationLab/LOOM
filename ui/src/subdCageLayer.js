// The SubD cage drawn in the 3D view and moved by hand (surfacing gap 10). SubDCagePanel sends the cage with 'mt-subd-cage' (null: none);
// a click picks a point, an edge or a face ('mt-subd-cage-pick'); a drag moves it (or the picked row it is in) in the plane facing the
// screen, along one axis with Shift, or along the surface's normal (a control-point patch, along 'normal'), and the move is sent with 'mt-subd-cage-moved' when the mouse is let go. The panel writes it into the step and the model rebuilds.
import * as THREE from 'three';
import { cageEdges, mirrorTwin, movePoints } from './subdCage.js';

const scene3 = ([x, y, z]) => new THREE.Vector3(x, z, -y);       // model Z up, the view's Y up (as toScene in analysisOverlays.js)
const model3 = v => [v.x, -v.z, v.y];
const COLOURS = { edge: 0x2f7fbf, crease: 0xd9453b, twin: 0x7f8c99, picked: 0xf2a33a, point: 0xf4f7fa };

export function attachSubDCage({ scene, getCamera, renderer, container, wake = () => {} }) {
  let cage = null, picked = null, group = null, drag = null, swallowClick = false, along = 'screen', normals = null;
  const lineMaterial = colour => new THREE.LineBasicMaterial({ color: colour, depthTest: false, transparent: true, opacity: 0.95 });
  const clear = () => { if (group) { scene.remove(group); group.traverse(item => { item.geometry?.dispose(); item.material?.dispose(); }); group = null; } };
  const segments = (pairs, points, colour, order = 6) => {
    const geometry = new THREE.BufferGeometry().setFromPoints(pairs.flatMap(([a, b]) => [scene3(points[a]), scene3(points[b])]));
    const lines = new THREE.LineSegments(geometry, lineMaterial(colour)); lines.renderOrder = order; lines.raycast = () => {};
    return lines;
  };
  const draw = (shown = cage) => {
    clear();
    if (!shown) { wake(); return; }
    group = new THREE.Group(); group.userData.subdCage = true;
    const edges = cageEdges(shown), twin = mirrorTwin(shown);
    if (twin) group.add(segments(cageEdges({ ...shown, points: twin.points }).map(([a, b]) => [a, b]), twin.points, COLOURS.twin, 5));
    group.add(segments(edges.filter(e => !e[2]).map(([a, b]) => [a, b]), shown.points, COLOURS.edge));
    const creased = edges.filter(e => e[2]);
    if (creased.length) group.add(segments(creased.map(([a, b]) => [a, b]), shown.points, COLOURS.crease, 7));
    if (picked?.kind === 'row' || picked?.kind === 'column') group.add(segments(picked.indices.slice(1).map((v, i) => [picked.indices[i], v]), shown.points, COLOURS.picked, 8));
    if (picked?.kind === 'edge' || picked?.kind === 'face') {
      const ring = picked.indices.map((v, i, all) => [v, all[(i + 1) % all.length]]).slice(0, picked.kind === 'edge' ? 1 : 4);
      group.add(segments(ring, shown.points, COLOURS.picked, 8));
    }
    const dots = new THREE.BufferGeometry().setFromPoints(shown.points.map(scene3));
    const chosen = new Set(picked?.indices || []);
    dots.setAttribute('color', new THREE.Float32BufferAttribute(shown.points.flatMap((_, i) => new THREE.Color(chosen.has(i) ? COLOURS.picked : COLOURS.point).toArray()), 3));
    const marks = new THREE.Points(dots, new THREE.PointsMaterial({ size: 10, sizeAttenuation: false, vertexColors: true, depthTest: false }));
    marks.renderOrder = 9; marks.raycast = () => {};
    group.add(marks);
    scene.add(group); wake();
  };
  const pixels = point => {   // a model point on the screen, in pixels from the view's corner
    const rect = renderer.domElement.getBoundingClientRect(), v = scene3(point).project(getCamera());
    return [(v.x + 1) / 2 * rect.width + rect.left, (1 - v.y) / 2 * rect.height + rect.top, v.z];
  };
  const toSegment = ([x, y], [ax, ay], [bx, by]) => {
    const dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / Math.max(dx * dx + dy * dy, 1e-9)));
    return Math.hypot(x - ax - t * dx, y - ay - t * dy);
  };
  const inside = ([x, y], corners) => {   // inside the quad as drawn
    let sign = 0;
    for (let i = 0; i < corners.length; i += 1) {
      const [ax, ay] = corners[i], [bx, by] = corners[(i + 1) % corners.length], cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax);
      if (Math.abs(cross) < 1e-9) continue;
      if (sign && Math.sign(cross) !== sign) return false;
      sign = Math.sign(cross);
    }
    return true;
  };
  const hit = event => {   // the point, then the edge, then the nearest face under the pointer
    if (!cage) return null;
    const at = [event.clientX, event.clientY], screen = cage.points.map(pixels);
    let best = null;
    screen.forEach((p, i) => { const d = Math.hypot(p[0] - at[0], p[1] - at[1]); if (d < 12 && (!best || d < best.d)) best = { d, kind: 'point', indices: [i] }; });
    if (best) return best;
    for (const [a, b] of cageEdges(cage)) { const d = toSegment(at, screen[a], screen[b]); if (d < 5 && (!best || d < best.d)) best = { d, kind: 'edge', indices: [a, b] }; }
    if (best) return best;
    cage.quads.forEach(q => { const corners = q.map(v => screen[v]); if (inside(at, corners)) { const depth = corners.reduce((sum, c) => sum + c[2], 0) / 4; if (!best || depth < best.d) best = { d: depth, kind: 'face', indices: [...q] }; } });
    return best;
  };
  const onPlane = (event, anchor) => {   // where the pointer's ray meets the plane through the anchor facing the screen
    const rect = renderer.domElement.getBoundingClientRect(), camera = getCamera(), ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((event.clientX - rect.left) / rect.width * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1), camera);
    const normal = camera.getWorldDirection(new THREE.Vector3()), plane = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, anchor);
    return ray.ray.intersectPlane(plane, new THREE.Vector3());
  };
  const onNormal = (event, indices) => {   // along the surface's normal: the point of that line nearest the pointer's ray
    const n = indices.reduce((sum, i) => sum.add(scene3(normals[i]).sub(scene3([0, 0, 0]))), new THREE.Vector3()).normalize();
    const rect = renderer.domElement.getBoundingClientRect(), ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((event.clientX - rect.left) / rect.width * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1), getCamera());
    const d = ray.ray.direction, w = drag.anchor.clone().sub(ray.ray.origin), b = n.dot(d), denominator = 1 - b * b;
    if (denominator < 1e-6) return [0, 0, 0];      // looking straight down the normal: nothing to read
    const t = (b * w.dot(d) - w.dot(n)) / denominator;
    return model3(n.multiplyScalar(t));
  };
  const shift = event => {
    if (along === 'normal' && normals) return onNormal(event, drag.indices);
    const start = onPlane(event, drag.anchor);
    if (!start) return [0, 0, 0];
    let delta = model3(start.sub(drag.anchor));
    if (event.shiftKey) { const axis = delta.map(Math.abs).indexOf(Math.max(...delta.map(Math.abs))); delta = delta.map((c, i) => (i === axis ? c : 0)); }   // one axis only
    return delta;
  };
  const down = event => {
    if (!cage?.editable || event.button !== 0) return;
    const found = hit(event);
    if (!found) return;
    event.stopPropagation(); event.preventDefault();
    const indices = found.kind === 'point' && picked?.indices?.length > 1 && picked.indices.includes(found.indices[0]) ? picked.indices : found.indices;   // a point of a picked row moves the row
    const centre = indices.reduce((sum, v) => sum.add(scene3(cage.points[v])), new THREE.Vector3()).divideScalar(indices.length);
    drag = { found, indices, anchor: centre, x: event.clientX, y: event.clientY, moved: false, pointerId: event.pointerId };
    renderer.domElement.setPointerCapture?.(event.pointerId);
  };
  const move = event => {
    if (!drag) { if (cage) renderer.domElement.style.cursor = hit(event) ? 'move' : ''; return; }
    event.stopPropagation();
    if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;   // a click is not a drag
    drag.moved = true; drag.delta = shift(event);
    draw(movePoints(cage, drag.indices, drag.delta));
  };
  const up = event => {
    if (!drag) return;
    event.stopPropagation(); swallowClick = true;
    const done = drag; drag = null;
    renderer.domElement.releasePointerCapture?.(done.pointerId);
    if (!(done.moved && done.indices !== done.found.indices)) {   // a row dragged by one of its points stays picked as the row
      picked = { kind: done.found.kind, indices: done.found.indices };
      window.dispatchEvent(new CustomEvent('mt-subd-cage-pick', { detail: picked }));
    }
    if (done.moved && done.delta?.some(c => Math.abs(c) > 1e-9)) window.dispatchEvent(new CustomEvent('mt-subd-cage-moved', { detail: { indices: done.indices, delta: done.delta } }));
    else draw();
  };
  const click = event => { if (swallowClick) { swallowClick = false; event.stopPropagation(); } };
  const onCage = event => {
    cage = event.detail?.cage || null; picked = event.detail?.picked || null;   // the panel says what is picked: none after a loop or a mirror
    along = event.detail?.along || 'screen'; normals = event.detail?.normals || null;
    renderer.domElement.style.cursor = '';
    draw();
  };
  container.addEventListener('pointerdown', down, true); container.addEventListener('pointermove', move, true);
  container.addEventListener('pointerup', up, true); container.addEventListener('click', click, true);
  window.addEventListener('mt-subd-cage', onCage);
  return () => {
    container.removeEventListener('pointerdown', down, true); container.removeEventListener('pointermove', move, true);
    container.removeEventListener('pointerup', up, true); container.removeEventListener('click', click, true);
    window.removeEventListener('mt-subd-cage', onCage); clear();
  };
}
