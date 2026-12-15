// Section view: cut the model on screen with a plane and fill the cut, so walls and hollows read as they would on a drawing.
// Display only: nothing here changes the model. Each closed solid gets two invisible copies that count, in the stencil buffer, where the cut plane
// is inside it, and a quad on the plane in the solid's colour drawn only there. The stencil is cleared between solids so each keeps its own colour.
import * as THREE from 'three';

// The model's X, Y and Z in the scene's axes (see scenePoint).
const SCENE_AXIS = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 0, -1), z: new THREE.Vector3(0, 1, 0) };

export const SECTION_OFF = { active: false, axis: 'y', position: 0.5, flip: false, plane: null };

// A cut on any plane (`custom`: { origin, normal } in scene axes; the side the normal points to is kept): the slider position moves it along its
// normal, 0.5 being the plane itself and 0 and 1 half the model's size either way.
export function customSectionPlane(custom, position, box) {
  const normal = new THREE.Vector3(...custom.normal).normalize(), origin = new THREE.Vector3(...custom.origin);
  const size = box && !box.isEmpty() ? box.getSize(new THREE.Vector3()).length() : 1;
  origin.addScaledVector(normal, ((position ?? 0.5) - 0.5) * size);
  return new THREE.Plane().setFromNormalAndCoplanarPoint(normal, origin);
}

export function sectionPlane(axis, position, flip, box) {
  const direction = SCENE_AXIS[axis];
  const ends = [box.min.dot(direction), box.max.dot(direction)];
  const at = Math.min(...ends) + (Math.max(...ends) - Math.min(...ends)) * position;
  const normal = direction.clone().multiplyScalar(flip ? 1 : -1);      // the plane keeps the side its normal points to
  return new THREE.Plane(normal, flip ? -at : at);
}

// A new cut removes the half toward the viewer, so the cut face is what you see.
export const flipToFace = (axis, cameraPosition, target) => SCENE_AXIS[axis].dot(cameraPosition) < SCENE_AXIS[axis].dot(target);

const stencilMaterial = (side, op, plane) => new THREE.MeshBasicMaterial({ side, colorWrite: false, depthWrite: false, depthTest: false, clippingPlanes: [plane],
  stencilWrite: true, stencilFunc: THREE.AlwaysStencilFunc, stencilFail: op, stencilZFail: op, stencilZPass: op });


// ---- more planes, typed offsets and saved views (audit PF-060, 2026-12-08)
// Up to two more cuts across the model's axes (`extra`: [{ axis, position, flip }]), as SolidWorks' Section 2 and Section 3. Each plane
// cuts its own side away, so with two planes a quarter of the model stays; each cut face is filled where the other planes keep it.
export const MAX_EXTRA_SECTIONS = 2;

// Where an axis cut sits, as a model coordinate along that axis (metres), and back: the typed offset of the Section panel.
function axisEnds(axis, box) {
  const direction = SCENE_AXIS[axis], ends = [box.min.dot(direction), box.max.dot(direction)];
  return [Math.min(...ends), Math.max(...ends)];
}
export function sectionAt(axis, position, box) {
  if (!box || box.isEmpty()) return 0;
  const [low, high] = axisEnds(axis, box);
  return low + (high - low) * position;
}
export function positionAt(axis, at, box) {
  if (!box || box.isEmpty()) return 0.5;
  const [low, high] = axisEnds(axis, box);
  return high - low > 1e-12 ? Math.min(1, Math.max(0, (at - low) / (high - low))) : 0.5;
}
// A cut through a picked face: how far it is moved off that face (metres along its normal), and back.
const modelSize = box => (box && !box.isEmpty() ? box.getSize(new THREE.Vector3()).length() : 1);
export const customOffset = (position, box) => ((position ?? 0.5) - 0.5) * modelSize(box);
export const positionForOffset = (offset, box) => Math.min(1, Math.max(0, 0.5 + offset / modelSize(box)));

// The next free axis for another cut, or null when there are three already.
export function nextExtra(state) {
  const extra = state.extra || [];
  if (extra.length >= MAX_EXTRA_SECTIONS) return null;
  const used = new Set([state.plane ? null : state.axis, ...extra.map(row => row.axis)]);
  const axis = ['x', 'y', 'z'].find(name => !used.has(name)) || 'x';
  return { axis, position: 0.5, flip: false };
}

// What a saved view keeps of the section (null: no cut), and the section state it gives back. Plain numbers, so it fits a file row.
export function sectionForView(state) {
  if (!state?.active) return null;
  const row = ({ axis, position, flip }) => ({ axis, position: Number(position.toFixed(4)), flip: Boolean(flip) });
  return state.plane ? { plane: { origin: [...state.plane.origin], normal: [...state.plane.normal] }, position: Number((state.position ?? 0.5).toFixed(4)), extra: (state.extra || []).map(row) }
    : { ...row(state), extra: (state.extra || []).map(row) };
}
const AXES = ['x', 'y', 'z'];
const fraction = value => (Number.isFinite(Number(value)) ? Math.min(1, Math.max(0, Number(value))) : 0.5);
export function sectionFromView(saved) {
  if (!saved) return { active: false, plane: null, extra: [] };
  const extra = (Array.isArray(saved.extra) ? saved.extra : []).filter(row => AXES.includes(row?.axis)).slice(0, MAX_EXTRA_SECTIONS)
    .map(row => ({ axis: row.axis, position: fraction(row.position), flip: Boolean(row.flip) }));
  const vector = v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite);
  if (saved.plane && vector(saved.plane.origin) && vector(saved.plane.normal)) return { active: true, plane: { origin: [...saved.plane.origin], normal: [...saved.plane.normal] }, position: fraction(saved.position), extra };
  return { active: true, plane: null, axis: AXES.includes(saved.axis) ? saved.axis : 'y', position: fraction(saved.position), flip: Boolean(saved.flip), extra };
}

// `uncut(mesh)`: whether the cut leaves this body whole (fasteners, and the Do not cut list: uncutParts.js, AS-144).
export function createSectionView({ renderer, meshes, lineMaterials, box, uncut = () => false }) {
  let state = { ...SECTION_OFF, extra: [] };
  const planes = [new THREE.Plane(), new THREE.Plane(), new THREE.Plane()], caps = new Map();
  let live = [];   // the planes in use: the main cut first
  renderer.localClippingEnabled = true;

  // the lines of a body that is not cut: the same line material without the cut, in the same colour
  const whole = new Map();
  function dress(line, keep) {
    if (!line) return;
    if (keep && !whole.has(line.material) && lineMaterials.includes(line.material)) {
      const twin = line.material.clone();
      twin.color = line.material.color; twin.clippingPlanes = null;
      whole.set(line.material, twin);
    }
    const base = [...whole].find(([, twin]) => twin === line.material)?.[0] || line.material;
    line.material = keep ? whole.get(base) || base : base;
  }

  function remove(mesh, rows) {
    for (const row of rows) for (const item of [row.back, row.front, row.cap]) { mesh.remove(item); item.material.dispose(); if (item === row.cap) item.geometry.dispose(); }
    caps.delete(mesh);
  }

  // One cut face of one solid: two invisible copies count, in the stencil buffer, where the plane is inside the solid; the quad on the plane
  // in the solid's colour is drawn only there, and only where the other planes keep it.
  function makeRow(mesh, plane) {
    const back = new THREE.Mesh(mesh.geometry, stencilMaterial(THREE.BackSide, THREE.IncrementWrapStencilOp, plane));
    const front = new THREE.Mesh(mesh.geometry, stencilMaterial(THREE.FrontSide, THREE.DecrementWrapStencilOp, plane));
    const cap = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 0.8,
      stencilWrite: true, stencilRef: 0, stencilFunc: THREE.NotEqualStencilFunc, stencilFail: THREE.ReplaceStencilOp, stencilZFail: THREE.ReplaceStencilOp, stencilZPass: THREE.ReplaceStencilOp }));
    cap.onAfterRender = current => current.clearStencil();
    for (const item of [back, front, cap]) { item.raycast = () => {}; mesh.add(item); }
    return { back, front, cap, plane };
  }

  function cover(mesh, index, size) {
    let rows = caps.get(mesh);
    if (rows && (rows.geometry !== mesh.geometry || rows.length !== live.length)) { remove(mesh, rows); rows = null; }
    if (!rows) {
      rows = live.map(plane => makeRow(mesh, plane));
      rows.geometry = mesh.geometry;
      caps.set(mesh, rows);
    }
    rows.forEach((row, i) => {
      const order = index * live.length + i;
      row.back.renderOrder = row.front.renderOrder = order + 1;
      row.cap.renderOrder = order + 1.5;
      row.cap.material.color.setHex(mesh.userData.baseColor ?? 0x60a99c);
      const others = live.filter(plane => plane !== row.plane);
      if (row.cap.material.clippingPlanes?.length !== others.length) { row.cap.material.clippingPlanes = others.length ? others : null; row.cap.material.needsUpdate = true; }
      const point = row.plane.coplanarPoint(new THREE.Vector3());
      row.cap.position.copy(point);
      row.cap.lookAt(point.clone().sub(row.plane.normal));
      row.cap.scale.setScalar(size);
    });
  }

  function apply() {
    const list = meshes();
    const extra = state.active ? (state.extra || []).slice(0, MAX_EXTRA_SECTIONS) : [];
    const count = state.active ? 1 + extra.length : 0;
    if (count !== live.length) {   // a new array only when the count changes: the same one keeps the materials from recompiling on every slider move
      for (const [mesh, rows] of caps) remove(mesh, rows);
      live = planes.slice(0, count);
    }
    for (const [mesh, rows] of caps) if (!list.includes(mesh)) remove(mesh, rows);
    if (state.active) {
      planes[0].copy(state.plane ? customSectionPlane(state.plane, state.position, box()) : sectionPlane(state.axis, state.position, state.flip, box()));
      extra.forEach((row, i) => planes[i + 1].copy(sectionPlane(row.axis, row.position, row.flip, box())));
    }
    const clip = state.active ? live : null;
    const size = box().getSize(new THREE.Vector3()).length() * 2 || 1;
    const same = (material, planes = clip) => (planes ? material.clippingPlanes === planes : !material.clippingPlanes);
    list.forEach((mesh, index) => {
      const keep = Boolean(clip) && uncut(mesh);
      mesh.userData.uncut = keep;
      const planes = keep ? null : clip;
      if (!same(mesh.material, planes)) { mesh.material.clippingPlanes = planes; mesh.material.needsUpdate = true; }
      dress(mesh.userData.edges, keep); dress(mesh.userData.edges?.userData.hiddenLines, keep);
      const open = keep || Boolean(mesh.userData.preview?.ghost);      // a faded body (or a part for reference only) is cut but not filled: its cut face would hide what is behind
      if (open && caps.has(mesh)) remove(mesh, caps.get(mesh));
      if (state.active && mesh.userData.isNativeSolid && !open) cover(mesh, index, size);
    });
    for (const material of lineMaterials) if (!same(material)) { material.clippingPlanes = clip; material.needsUpdate = true; }
  }

  return {
    set(next) { state = { ...state, ...next }; if (!state.active) state = { ...state, extra: [] }; apply(); },
    refresh: apply,
    get: () => state,
    box: () => box(),
    keeps: (point, object) => !state.active || object?.userData?.uncut || live.every(plane => plane.distanceToPoint(point) >= 0),   // picking skips what the cuts have removed
  };
}
