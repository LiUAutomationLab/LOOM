// A small DOF triad in 3D on the selected part of an assembly (Audit AS-013 round 3, 2026-12-09), as Onshape draws one: a double arrow for
// each way the part may still slide and a ring for each axis it may still turn about, at the part's middle; a grey dot when nothing is left.
// The Browser already says it in words ("1 DOF left: turns about Z", mateFreedom.js); this is the same reading drawn where the part is.
// What moves the part comes from the Browser's assembly reading (BrowserTree sends `mt-assembly-motions`): the mate that made the body (a
// module of its call chain), or the part's state (fixed, free) when no mate did.
import * as THREE from 'three';
import { bodyModules } from './sceneContext.js';

const word = text => String(text ?? '').trim().replace(/^"|"$/g, '');
const unit = v => { const n = Math.hypot(...v); return n > 1e-12 ? v.map(c => c / n) : [0, 0, 1]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
// two directions square to n and to each other (the plane a part slides over)
export function across(n) {
  const a = unit(n), seed = Math.abs(a[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], u = unit(cross(seed, a));
  return [u, unit(cross(a, u))];
}

// The mate's axis in the model's coordinates: toNx/toNy/toNz when typed as numbers, else the way the target pick pointed (Pick(x, y, z, nx, ny, nz)), else Z.
export function mateAxis(bindings = {}) {
  const typed = ['toNx', 'toNy', 'toNz'].map(port => String(bindings[port] ?? '').trim());
  if (typed.every(text => /^-?\d+(\.\d+)?(e-?\d+)?$/i.test(text)) && typed.some(text => Number(text))) return unit(typed.map(Number));
  const pick = /Pick\(\s*[^,]+,[^,]+,[^,]+,\s*(-?[\d.e-]+)\s*,\s*(-?[\d.e-]+)\s*,\s*(-?[\d.e-]+)\s*\)/i.exec(String(bindings.toPoint ?? ''));
  if (pick) { const v = pick.slice(1).map(Number); if (v.every(Number.isFinite) && v.some(Boolean)) return unit(v); }
  return [0, 0, 1];
}

const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const FREE = { slides: [X, Y, Z], turns: [X, Y, Z] }, LOCKED = { slides: [], turns: [] };
const planar = n => ({ slides: across(n), turns: [n] });
const cylinder = n => ({ slides: [n], turns: [n] });

// { slides: [direction ...], turns: [axis ...] } (model coordinates) a mate module ({ class, bindings }) leaves its part, or null when its class
// works its own out (MateSet, Motion link ...). The same kinds as mateFreedom.js.
export function mateMotions(module) {
  const short = String(module?.class || '').split('.').pop(), bindings = module?.bindings || {}, n = mateAxis(bindings);
  switch (short) {
    case 'RigidJoint': case 'Ground': case 'GroundSolid': return LOCKED;
    case 'RevoluteJoint': case 'GearCoupling': return { slides: [], turns: [n] };
    case 'SliderJoint': case 'RackPinion': case 'CamFollower': return { slides: [n], turns: [] };
    case 'ScrewJoint': case 'CylindricalJoint': case 'MateSolid': case 'MateSolids': return cylinder(n);
    case 'PinSlotJoint': return { slides: [across(n)[0]], turns: [n] };
    case 'UniversalJoint': return { slides: [], turns: across(n) };       // two crossed axes square to the frame's axis (AS-009)
    case 'PathMate': return { slides: [X], turns: [] };                   // along its path (the way is the path's, not drawn here)
    case 'BallJoint': return { slides: [], turns: [X, Y, Z] };
    case 'PlanarJoint': case 'MateFaces': return planar(n);
    case 'Constrain': {
      const kind = word(bindings.kind) || 'coincident';
      if (kind === 'concentric') return cylinder(n);
      if (kind === 'insert') return { slides: [], turns: [n] };
      if (kind === 'profileCentre') return { slides: [], turns: [n] };
      if (['angle', 'parallel', 'perpendicular', 'limitAngle'].includes(kind)) return { slides: [X, Y, Z], turns: [n] };
      return planar(n);       // coincident, distance, tangent: on the face
    }
    case 'AsBuiltJoint': return word(bindings.kind) === 'slider' ? { slides: [n], turns: [] } : { slides: [], turns: [n] };
    case 'OriginJoint': {
      const kind = word(bindings.kind) || 'rigid';
      return { rigid: LOCKED, revolute: { slides: [], turns: [n] }, slider: { slides: [n], turns: [] }, cylindrical: cylinder(n), ball: { slides: [], turns: [X, Y, Z] },
        planar: planar(n), pinSlot: { slides: [across(n)[0]], turns: [n] } }[kind] || null;
    }
    default: return null;
  }
}

// What the triad shows for a body: `modules` the modules of this file it came through (its call chain), `motions` the Browser's reading
// ({ mates: [{ name, class, bindings }], parts: { name: state } }). The mate written last among its modules wins; with none, a fixed part is
// locked and a free or placed part is free. null: not a part of the assembly (nothing drawn).
export function bodyMotions(modules = [], motions = {}) {
  const mates = (motions.mates || []).filter(row => modules.includes(row.name));
  for (const row of mates.slice().reverse()) {
    const found = mateMotions(row);
    if (found) return { ...found, by: row.name };
  }
  const part = modules.find(name => motions.parts && name in motions.parts);
  if (!part) return null;
  const state = motions.parts[part];
  if (state === 'fixed') return { ...LOCKED, by: part };
  if (state === 'free' || state === 'placed') return { ...FREE, by: part };
  return null;
}

const toScene = v => new THREE.Vector3(v[0], v[2], -v[1]);   // the scene's (x, y, z) are the model's (x, z, -y)
const COLOURS = [0xe0533d, 0x3aa05a, 0x2f7fbf];
const colourOf = v => COLOURS[[0, 1, 2].reduce((best, i) => Math.abs(v[i]) > Math.abs(v[best]) ? i : best, 0)];

/** The glyph: arrows and rings of `size` (scene units) about the origin of the group. */
export function dofGlyph(found, size) {
  const group = new THREE.Group();
  group.name = 'dof-triad';
  const material = colour => new THREE.MeshBasicMaterial({ color: colour, depthTest: false, transparent: true, opacity: 0.9 });
  for (const v of found.slides || []) {
    const way = toScene(v).normalize();
    for (const sign of [1, -1]) {
      const arrow = new THREE.ArrowHelper(way.clone().multiplyScalar(sign), new THREE.Vector3(), size, colourOf(v), size * 0.28, size * 0.16);
      arrow.traverse(part => { if (part.material) { part.material.depthTest = false; part.material.transparent = true; } part.renderOrder = 999; });
      group.add(arrow);
    }
  }
  for (const v of found.turns || []) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(size * 0.7, size * 0.035, 8, 48), material(colourOf(v)));
    ring.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), toScene(v).normalize());   // a torus lies in its xy plane: its axis is z
    ring.renderOrder = 999;
    group.add(ring);
  }
  if (!(found.slides || []).length && !(found.turns || []).length) {
    const dot = new THREE.Mesh(new THREE.SphereGeometry(size * 0.12, 16, 12), material(0x8a8f98));
    dot.renderOrder = 999;
    group.add(dot);
  }
  return group;
}

/** The triad in a live scene: ctx { scene, meshes: () => Map(id -> mesh), chainOf: id -> call chain, viewKey: () => path, wake }. */
export function attachDofTriad({ scene, meshes, chainOf, viewKey, wake = () => {} }) {
  let glyph = null, motions = { path: null, mates: [], parts: {} }, ids = [];
  const clear = () => { if (!glyph) return; scene.remove(glyph); glyph.traverse(part => { part.geometry?.dispose?.(); part.material?.dispose?.(); }); glyph = null; };
  const draw = () => {
    clear();
    if (ids.length !== 1 || motions.path !== (viewKey() || '')) { wake(); return; }
    const mesh = meshes().get(ids[0]);
    const found = mesh && bodyMotions(bodyModules(chainOf(ids[0]) || [], viewKey() || ''), motions);
    if (!found) { wake(); return; }
    const box = new THREE.Box3().setFromObject(mesh), size = Math.max(box.getSize(new THREE.Vector3()).length() * 0.3, 1e-4);
    glyph = dofGlyph(found, size);
    box.getCenter(glyph.position);
    glyph.userData.by = found.by;
    scene.add(glyph);
    wake();
  };
  const onSelection = event => { ids = Array.isArray(event.detail?.ids) ? event.detail.ids : []; draw(); };
  const onMotions = event => { motions = { path: event.detail?.path ?? null, mates: event.detail?.mates || [], parts: event.detail?.parts || {} }; draw(); };
  window.addEventListener('mt-scene-selection', onSelection);
  window.addEventListener('mt-assembly-motions', onMotions);
  return { redraw: draw, dispose: () => { clear(); window.removeEventListener('mt-scene-selection', onSelection); window.removeEventListener('mt-assembly-motions', onMotions); } };
}

// What BrowserTree sends the view (`mt-assembly-motions`): the assembly's mates with their inputs and each part's state, for the file at `path`.
export function assemblyMotions(assembly, path = '') {
  return { path, mates: (assembly?.mates || []).map(row => ({ name: row.module.name, class: row.module.class, bindings: row.module.bindings || {} })),
    parts: Object.fromEntries((assembly?.components || []).map(row => [row.module.name, row.state])) };
}
