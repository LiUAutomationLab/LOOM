// The live window mirror (docs/harness/24): while "Follow agent" is on, the 3D view follows what an agent looks at with the view tools
// (view_look, view_move): its camera, the bodies it highlights, hides or shows alone, its section, its paths (P1, P2 ...) and marked points
// (M1, M2 ...). And it shares this window's camera, model and selection, so view_from_window can show the agent what the person sees.
// Only views: nothing here changes a model. The person's own drag always wins; the next agent move takes the view again.
//
// The server keeps the newest agent views (mtstudio/studio/view_mirror.py); the window asks for what is new twice a second.

import { freeSpan, viewCovers } from './viewFreeArea.js';

const POLL_MS = 600;
const REPORT_MS = 5000;              // the window's view is re-sent this often while following, so the agent's copy stays fresh
const PATH_COLOURS = [0xd62728, 0x1f77b4, 0x2ca02c, 0xff7f0e, 0x9467bd, 0x17becf, 0xe377c2];
const HIGHLIGHT = 0xffaa00, MARK = 0xc80078;
const ROOM = 1.15;                  // a little further back than the agent's picture, which fills its frame to the edge
const TRANSPORT = { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' };

// model (Z up, mm) <-> scene (Y up, metres): scene (x, y, z) = model (x, z, -y)
export const modelToScene = ([x, y, z], scale = 0.001) => [x * scale, z * scale, -y * scale];
export const sceneToModel = ([x, y, z], scale = 1000) => [x * scale, -z * scale, y * scale];

// The scene camera (position and target, metres) for an agent's view: target, direction from the target towards the eye, and the height of
// the model that fits top to bottom. The distance is the one at which a perspective camera of `fov` degrees shows that height.
export function cameraPose(view, fov) {
  const target = modelToScene(view.target_mm);
  let direction = modelToScene(view.direction, 1);
  const up = modelToScene(view.up || [0, 0, 1], 1);
  const length = Math.hypot(...direction) || 1;
  direction = direction.map(v => v / length);
  if (Math.abs(direction[1]) > 0.999) direction = direction.map((v, i) => v - up[i] * 1e-3 * Math.sign(direction[1]));   // straight down or up: orbit controls need a hair of tilt, towards the view's up
  const distance = ROOM * (view.height_mm / 1000) / (2 * Math.tan((fov * Math.PI / 180) / 2));
  return { target, position: target.map((v, i) => v + direction[i] * distance) };
}

// The window's camera for the agent: target (mm), direction (from target to eye), up and the height shown, in model coordinates.
export function windowCamera(position, target, heightM, projection) {
  const d = position.map((v, i) => v - target[i]), length = Math.hypot(...d) || 1;
  return { target_mm: sceneToModel(target), direction: sceneToModel(d.map(v => v / length), 1), up: [0, 0, 1], height_mm: heightM * 1000, projection };
}

export function attachAgentMirror({ THREE, scene, getCamera, controls, perspective, animateTo, section, onSection, wake, meshes, viewHeight, isActive, sourcePath, selected, onStatus, onLight, fetcher = window.fetch.bind(window) }) {
  const layer = new THREE.Group();
  layer.renderOrder = 45;
  scene.add(layer);
  let placed = null, afterFollow = 0;
  // the person's last picks (a face, edge or corner clicked in pick mode: the Chat's pointer, a question card, the live build card), sent with
  // the window's view so view_person_selection gives them to the agent as Pick(...) (harness/select_tools.py)
  let picks = [];
  const onPicked = event => {
    const detail = event.detail || {};
    if (!['face', 'edge', 'vertex'].includes(detail.kind) || !Array.isArray(detail.point)) return;
    picks = [...picks, { kind: detail.kind === 'vertex' ? 'point' : detail.kind, at_mm: detail.point.map(v => Math.round(v * 1e6) / 1000),
      ...(Array.isArray(detail.direction) ? { normal: detail.direction } : {}), ...(detail.objectId ? { body: String(detail.objectId) } : {}) }].slice(-6);
    if (following) report();
  };
  window.addEventListener('mt-point-picked', onPicked);
  let following = false, seq = 0, timer = 0, reportTimer = 0, lastReport = 0, busy = false, applied = null, changedVisibility = new Map(), mirroredSection = false, userMoved = false;

  const clearLayer = () => {
    for (const child of [...layer.children]) { layer.remove(child); child.geometry?.dispose?.(); child.material?.dispose?.(); }
  };
  const restoreVisibility = () => { for (const [mesh, visible] of changedVisibility) mesh.visible = visible; changedVisibility = new Map(); };
  const setVisible = (mesh, visible) => { if (!changedVisibility.has(mesh)) changedVisibility.set(mesh, mesh.visible); mesh.visible = visible; };

  const drawOverlays = view => {
    clearLayer();
    restoreVisibility();
    const all = meshes();
    const only = new Set(view.only || []), hidden = new Set(view.hidden || []), lit = new Set(view.highlight || []);
    for (const [id, mesh] of all) {
      if ((only.size && !only.has(id)) || hidden.has(id)) setVisible(mesh, false);
      if (lit.has(id) && mesh.geometry) {
        const glow = new THREE.Mesh(mesh.geometry, new THREE.MeshBasicMaterial({ color: HIGHLIGHT, transparent: true, opacity: 0.55, depthTest: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
        mesh.updateMatrixWorld(true);
        glow.matrixAutoUpdate = false; glow.matrix.copy(mesh.matrixWorld); glow.raycast = () => {};
        glow.onBeforeRender = () => { const clip = mesh.material?.clippingPlanes || null; if (glow.material.clippingPlanes !== clip) { glow.material.clippingPlanes = clip; glow.material.needsUpdate = true; } };   // a section cuts the glow as it cuts the body
        layer.add(glow);
      }
    }
    const size = Math.max(view.camera?.height_mm || 100, 1) / 1000;
    (view.paths || []).forEach((path, index) => {
      const points = (path.points_mm || []).map(p => new THREE.Vector3(...modelToScene(p)));
      if (points.length < 2) return;
      const colour = PATH_COLOURS[index % PATH_COLOURS.length];
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color: colour, depthTest: false, transparent: true }));
      line.renderOrder = 46; line.raycast = () => {};
      layer.add(line);
      const start = new THREE.Mesh(new THREE.SphereGeometry(size * 0.005, 12, 8), new THREE.MeshBasicMaterial({ color: colour, depthTest: false }));
      start.position.copy(points[0]); start.renderOrder = 47; start.raycast = () => {};
      layer.add(start);
    });
    for (const mark of view.marks_mm || []) {
      const dot = new THREE.Mesh(new THREE.SphereGeometry(size * 0.006, 14, 10), new THREE.MeshBasicMaterial({ color: MARK, depthTest: false }));
      dot.position.fromArray(modelToScene(mark)); dot.renderOrder = 47; dot.raycast = () => {};
      layer.add(dot);
    }
    if (view.section) {
      const point = modelToScene(view.section.point_mm), normal = modelToScene(view.section.normal, 1);
      section.set({ active: true, position: 0.5, plane: { origin: point, normal: normal.map(v => -v) } });   // the agent takes away the normal's side; the view's plane keeps it
      mirroredSection = true; onSection?.();
    } else if (mirroredSection) {
      section.set({ active: false, plane: null }); mirroredSection = false; onSection?.();
    }
  };

  const apply = view => {
    applied = view;
    const here = !view.source_path || !sourcePath() || view.source_path === sourcePath();
    onStatus?.({ following, note: view.note, who: view.who, elsewhere: here ? '' : view.source_path });
    if (!here) return;          // the agent looks at another model: say so, move nothing
    if ('light' in view) onLight?.(view.light);   // view_light: the window takes the agent's lighting.* values (null: back to Studio)
    userMoved = false;
    const pose = cameraPose(view.camera, perspective.fov);
    const fitted = besidePanels(pose);
    animateTo(fitted.position, fitted.target);
    placed = { ...fitted, camera: view.camera };
    window.clearTimeout(afterFollow); afterFollow = window.setTimeout(report, 900);   // once the camera has arrived: the agent's copy of the window's view is this one
    drawOverlays(view);
    wake();
  };

  // The panels floating over the view (the Browser tree at the left, a command panel at the right or left) cover part of it: the agent's view is
  // made to fit the part that is left and centred there, as Fit view does (viewFreeArea.js; it read only a panel at the left, hands-on HA-16).
  const coveredSides = () => {
    const canvas = controls.domElement, box = canvas.getBoundingClientRect(), span = freeSpan(box, viewCovers(canvas.closest('.three-viewport')));
    return { box, covered: box.width - span.width, shift: span.shift };
  };
  const besidePanels = pose => {
    const { box, covered, shift: offset } = coveredSides();
    if (!covered) return pose;
    const free = box.width - covered, grow = box.width / free;
    const target = new THREE.Vector3().fromArray(pose.target), position = new THREE.Vector3().fromArray(pose.position);
    const toward = target.clone().sub(position);
    position.copy(target).sub(toward.multiplyScalar(grow));
    const right = new THREE.Vector3().crossVectors(target.clone().sub(position), new THREE.Vector3(0, 1, 0)).normalize();
    const perPixel = 2 * position.distanceTo(target) * Math.tan((perspective.fov * Math.PI / 180) / 2) / Math.max(box.height, 1);
    const shift = right.multiplyScalar(-offset * perPixel);
    return { position: position.add(shift).toArray(), target: target.add(shift).toArray() };
  };

  const poll = async () => {
    if (!following || busy || document.hidden || !isActive()) return;
    busy = true;
    try {
      const reply = await fetcher(`/api/view-mirror?after=${seq}`).then(r => r.json());
      if (reply?.events?.length) { seq = reply.seq; apply(reply.events[reply.events.length - 1]); }
      else if (typeof reply?.seq === 'number') seq = Math.max(seq, reply.seq);
    } catch { /* the Studio restarting: the next poll tries again */ }
    finally { busy = false; }
  };

  const report = async () => {
    if (!following || !isActive()) return;
    lastReport = Date.now();
    const camera = getCamera();
    const { box, covered, shift } = coveredSides();
    const still = placed && camera.position.distanceTo(new THREE.Vector3().fromArray(placed.position)) < 1e-6 && controls.target.distanceTo(new THREE.Vector3().fromArray(placed.target)) < 1e-6;
    let target = controls.target.clone(), height = viewHeight();
    if (covered) {          // what the person sees is the part beside the panel: report that, centred, as the agent's own view of it
      const right = new THREE.Vector3().crossVectors(controls.target.clone().sub(camera.position), new THREE.Vector3(0, 1, 0)).normalize();
      target.add(right.multiplyScalar(shift * height / Math.max(box.height, 1)));
      height /= box.width / (box.width - covered);
    }
    height /= ROOM;
    const position = target.clone().add(camera.position.clone().sub(controls.target));
    const body = { source_path: sourcePath() || '', selected: selected() || [], picks, size_px: [Math.round(box.width - covered) || 800, Math.round(box.height) || 600],
      camera: still ? { ...placed.camera, projection: camera.isOrthographicCamera ? 'orthographic' : 'perspective' }       // where the agent put it, exactly
        : windowCamera(position.toArray(), target.toArray(), height, camera.isOrthographicCamera ? 'orthographic' : 'perspective') };
    try { await fetcher('/api/view-mirror/window', { method: 'POST', headers: TRANSPORT, body: JSON.stringify(body) }); } catch { /* next time */ }
  };
  let settle = 0;
  const onUserEnd = () => { window.clearTimeout(settle); settle = window.setTimeout(report, 400); };
  const onUserStart = () => { userMoved = true; };
  controls.addEventListener('start', onUserStart);
  controls.addEventListener('end', onUserEnd);

  const setFollow = on => {
    following = Boolean(on);
    window.clearInterval(timer); window.clearInterval(reportTimer);
    if (following) {
      seq = 0;                                     // the newest view first: the window shows where the agent is now
      timer = window.setInterval(poll, POLL_MS);
      reportTimer = window.setInterval(() => { if (Date.now() - lastReport > REPORT_MS - 100) report(); }, REPORT_MS);
      poll(); report();
      onStatus?.({ following: true, note: applied?.note || '', who: applied?.who || '', elsewhere: '' });
    } else {
      clearLayer(); restoreVisibility();
      if (mirroredSection) { section.set({ active: false, plane: null }); mirroredSection = false; onSection?.(); }
      applied = null;
      onStatus?.({ following: false });
      wake();
    }
  };

  const here = () => applied && (!applied.source_path || !sourcePath() || applied.source_path === sourcePath());
  return {
    setFollow,
    redraw: () => { if (following && here()) { drawOverlays(applied); wake(); } },   // the model was drawn again: its bodies are new meshes
    selectionChanged: () => { if (following) report(); },
    moved: () => userMoved,
    dispose: () => {
      window.clearInterval(timer); window.clearInterval(reportTimer); window.clearTimeout(settle); window.clearTimeout(afterFollow);
      controls.removeEventListener('start', onUserStart); controls.removeEventListener('end', onUserEnd); window.removeEventListener('mt-point-picked', onPicked);
      clearLayer(); restoreVisibility(); scene.remove(layer);
    },
  };
}
