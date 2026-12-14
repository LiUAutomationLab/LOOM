// Face makers in the 3D view (construction geometry part 3), kept apart from ThreeWireframe like the other attach* hooks.
// C: a Features row under the pointer (mt-tree-hover), or the rows selected in the Browser (mt-tree-focus), light only the faces their steps
//    made, over the body, instead of the whole body.
// D: View > Style > Colour by feature (graphics.featureColours) draws every face in its step's colour, with a legend (mt-feature-legend).
// Both draw copies of a body's triangles that share its vertex buffers, as face appearances do (sceneGeometry.syncFaceTints): the buffers are
// detached before a copy is thrown away, or disposing it would free them under the body.
import { facesMadeBy, knownMakers, makersOf } from './faceMakers.js';

const TREE_COLOUR = 0xffa41c;   // the hover colour of a Browser row's body, brighter: these are its own faces
const PALETTE = [0x6fb5ff, 0xff8f6b, 0xb18cff, 0x62d39a, 0xffd166, 0xff6fae, 0x4fd1d9, 0xc3e66e, 0xf2a65a, 0x9aa7ff, 0xe28fff, 0x7fe0b0];

export function attachFaceMakers({ THREE, meshes, wake, getValues }) {
  let hoverModules = [], focusModules = [];
  const treeMaterial = new THREE.MeshBasicMaterial({ color: TREE_COLOUR, transparent: true, opacity: 0.75, depthWrite: false, side: THREE.DoubleSide,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  const lit = new Map();          // mesh -> its tree overlay
  const coloured = new Map();     // mesh -> { key, overlays }
  const colourMaterials = new Map();

  const overlay = (mesh, faces, material) => {
    const ends = mesh.userData.preview?.face_ends || [], index = mesh.geometry.index;
    if (!index || !faces.length) return null;
    const parts = [];
    for (const face of faces) {
      const start = face === 0 ? 0 : ends[face - 1], end = ends[face];
      if (end > start) parts.push(index.array.subarray(start * 3, end * 3));
    }
    if (!parts.length) return null;
    const total = parts.reduce((sum, part) => sum + part.length, 0), joined = new Uint32Array(total);
    let at = 0;
    for (const part of parts) { joined.set(part, at); at += part.length; }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', mesh.geometry.attributes.position);
    if (mesh.geometry.attributes.normal) geometry.setAttribute('normal', mesh.geometry.attributes.normal);
    geometry.setIndex(new THREE.BufferAttribute(joined, 1));
    const object = new THREE.Mesh(geometry, material);
    object.raycast = () => {}; object.renderOrder = 27;
    mesh.add(object);
    return object;
  };
  const drop = object => {
    if (!object) return;
    object.removeFromParent();
    object.geometry.deleteAttribute('position'); object.geometry.deleteAttribute('normal'); object.geometry.dispose();
  };
  const solids = () => [...meshes().values()].filter(mesh => mesh.visible !== false && mesh.userData.preview?.face_ends?.length);

  // C: only the faces the lit rows made
  const lightTree = () => {
    for (const object of lit.values()) drop(object);
    lit.clear();
    const modules = hoverModules.length ? hoverModules : focusModules;
    if (!modules.length) return;
    for (const mesh of solids()) {
      const id = mesh.userData.objectId;
      if (knownMakers(id) === undefined) { makersOf(id); continue; }   // asked for: drawn when it is in (mt-face-makers)
      const object = overlay(mesh, facesMadeBy(id, modules), treeMaterial);
      if (object) lit.set(mesh, object);
    }
  };

  // D: every face in its step's colour
  const colourOf = (module, order) => {
    const colour = PALETTE[order.indexOf(module) % PALETTE.length];
    if (!colourMaterials.has(colour)) colourMaterials.set(colour, new THREE.MeshStandardMaterial({ color: colour, side: THREE.DoubleSide, roughness: 0.6,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
    return { colour, material: colourMaterials.get(colour) };
  };
  const clearColours = () => { for (const row of coloured.values()) row.overlays.forEach(drop); coloured.clear(); };
  const colourFaces = () => {
    if (!getValues()['graphics.featureColours']) {
      if (coloured.size) { clearColours(); window.dispatchEvent(new CustomEvent('mt-feature-legend', { detail: null })); }
      return;
    }
    const shown = solids(), modules = new Set();
    for (const mesh of shown) {
      const makers = knownMakers(mesh.userData.objectId);
      if (makers === undefined) makersOf(mesh.userData.objectId);
      else makers?.steps.forEach(step => modules.add(step.module));
    }
    const order = [...modules].sort();
    for (const [mesh, row] of coloured) if (!shown.includes(mesh)) { row.overlays.forEach(drop); coloured.delete(mesh); }
    for (const mesh of shown) {
      const makers = knownMakers(mesh.userData.objectId);
      if (!makers) continue;
      const key = `${mesh.userData.shapeVersion}|${order.join(',')}|${makers.faces.length}`;
      if (coloured.get(mesh)?.key === key) continue;
      coloured.get(mesh)?.overlays.forEach(drop);
      const overlays = makers.steps.map((step, index) => overlay(mesh, makers.faces.map((s, face) => s === index ? face : -1).filter(face => face >= 0),
        colourOf(step.module, order).material)).filter(Boolean);
      coloured.set(mesh, { key, overlays });
    }
    window.dispatchEvent(new CustomEvent('mt-feature-legend', { detail: { rows: order.map(module => ({ module, colour: colourOf(module, order).colour })) } }));
  };

  const refresh = () => { lightTree(); colourFaces(); wake(); };
  const onHover = event => { hoverModules = event.detail?.modules || []; lightTree(); wake(); };
  const onFocus = event => { focusModules = event.detail?.modules || []; lightTree(); wake(); };
  const onMakers = event => { if (event.detail?.reset) { clearColours(); } refresh(); };
  window.addEventListener('mt-tree-hover', onHover);
  window.addEventListener('mt-tree-focus', onFocus);
  window.addEventListener('mt-face-makers', onMakers);
  return {
    refresh,
    /** whether a body has faces lit for the Browser rows (the whole body is then not coloured for them) */
    lights: mesh => lit.has(mesh),
    lightsId: id => [...lit.keys()].some(mesh => mesh.userData.objectId === id),
    dispose() {
      window.removeEventListener('mt-tree-hover', onHover); window.removeEventListener('mt-tree-focus', onFocus); window.removeEventListener('mt-face-makers', onMakers);
      for (const object of lit.values()) drop(object);
      lit.clear(); clearColours();
      treeMaterial.dispose(); colourMaterials.forEach(material => material.dispose());
      window.dispatchEvent(new CustomEvent('mt-feature-legend', { detail: null }));
    }
  };
}
