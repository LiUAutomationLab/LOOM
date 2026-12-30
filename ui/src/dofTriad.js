// A small DOF triad in 3D on the selected part of an assembly (Audit AS-013 round 3, 2026-12-09), as Onshape draws one: a double arrow for
// each way the part may still slide and a ring for each axis it may still turn about, at the part's middle; a grey dot when nothing is left.
// The Browser already says it in words ("1 DOF left: turns about Z", mateFreedom.js); this is the same reading drawn where the part is.
// Off until View options > How a part can move is on (2026-12-27); while a mate's panel is open it stands on that mate's part anyway.
// What moves the part comes from the Browser's assembly reading (BrowserTree sends `mt-assembly-motions`): the mate that made the body (a
// module of its call chain), or the part's state (fixed, free) when no mate did.
import * as THREE from 'three';
import { bodyModules } from './sceneContext.js';
import { heldFreedom } from './mateRank.js';
import { holdsOnly, tickedWays } from './mateFreedom.js';
import { countedMotions } from './countedFreedom.js';
import { getValues } from './settings.js';

const word = text => String(text ?? '').trim().replace(/^"|"$/g, '');
const unit = v => { const n = Math.hypot(...v); return n > 1e-12 ? v.map(c => c / n) : [0, 0, 1]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
// two directions square to n and to each other (the plane a part slides over)
export function across(n) {
  const a = unit(n), seed = Math.abs(a[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], u = unit(cross(seed, a));
  return [u, unit(cross(a, u))];
}

// A joint's own X, Y, Z when its axis is n, as the kernel takes them (geometry_mechanism._plane_axes).
export function jointAxes(n) {
  const z = unit(n), ref = Math.abs(z[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0], d = ref[0] * z[0] + ref[1] * z[1], x = unit(ref.map((c, i) => c - z[i] * d));
  return [x, cross(z, x), z];
}

// The mate's axis in the model's coordinates, or null when it is written as a name or a formula (the bicycle's steering axis: a ring about Z
// was drawn there, 18 degrees off): toNx/toNy/toNz when typed as numbers, else the way the target pick pointed (Pick(x, y, z, nx, ny, nz)), else Z.
export function mateAxis(bindings = {}) {
  const typed = ['toNx', 'toNy', 'toNz'].map(port => String(bindings[port] ?? '').trim());
  if (typed.some(text => text && !/^-?\d+(\.\d+)?(e-?\d+)?$/i.test(text))) return null;
  if (typed.every(text => /^-?\d+(\.\d+)?(e-?\d+)?$/i.test(text)) && typed.some(text => Number(text))) return unit(typed.map(Number));
  const pick = /Pick\(\s*[^,]+,[^,]+,[^,]+,\s*(-?[\d.e-]+)\s*,\s*(-?[\d.e-]+)\s*,\s*(-?[\d.e-]+)\s*(?:,\s*"[^"]*"\s*)?\)/i.exec(String(bindings.toPoint ?? ''));
  if (pick) { const v = pick.slice(1).map(Number); if (v.every(Number.isFinite) && v.some(Boolean)) return unit(v); }
  return [0, 0, 1];
}

// What a joint of this file gave in the last build (the trace): its body, made by a move of the joint's kind.
const builtBody = (trace, name) => {
  for (const row of Array.isArray(trace) ? trace : []) {
    const path = String(row?.instance_path || '').split('.');
    if (path.length !== 2 || path[1] !== name) continue;
    const out = row.outputs || {}, body = out.solid || (Array.isArray(out.solids) ? out.solids[0] : null);
    if (body?.build) return body;
  }
  return null;
};
// The axis a joint was built about, when its input is a name or a formula (the bicycle's steering axis: gap audit AS-087) or a picked edge.
export function builtAxis(trace, name) {
  const build = builtBody(trace, name)?.build || {};
  const axis = build.to_axis || (Array.isArray(build.axis_start) && Array.isArray(build.axis_end) ? build.axis_end.map((c, i) => c - build.axis_start[i]) : null);
  return Array.isArray(axis) && axis.length === 3 && axis.every(Number.isFinite) && axis.some(Boolean) ? unit(axis) : null;
}
// A later joint turns the axis of an earlier one with the part (a steered wheel still spins about its own axle): the direction as it is after `last`.
function carried(trace, name, last, v) {
  if (name === last) return v;
  const from = builtBody(trace, name)?.placement?.m, to = builtBody(trace, last)?.placement?.m;
  if (from?.length !== 12 || to?.length !== 12) return v;
  const own = [0, 1, 2].map(c => from[c] * v[0] + from[4 + c] * v[1] + from[8 + c] * v[2]);
  return [0, 4, 8].map(r => to[r] * own[0] + to[r + 1] * own[1] + to[r + 2] * own[2]);
}

const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const FREE = { slides: [X, Y, Z], turns: [X, Y, Z] }, LOCKED = { slides: [], turns: [] };
const planar = n => ({ slides: across(n || Z), turns: [n || Z] });
const cylinder = n => ({ slides: [n], turns: [n] });

// { slides: [direction ...], turns: [axis ...] } (model coordinates) a mate module ({ class, bindings }) leaves its part, or null when its class
// works its own out (MateSet, Motion link ...). The same kinds as mateFreedom.js.
export function mateMotions(module, trace = null) {
  const short = String(module?.class || '').split('.').pop(), bindings = module?.bindings || {}, n = builtAxis(trace, module?.name) || (['AsBuiltJoint', 'OriginJoint'].includes(short) ? null : mateAxis(bindings));
  if (!n && !['RigidJoint', 'Ground', 'GroundSolid', 'BallJoint', 'PathMate'].includes(short) && !(short === 'OriginJoint' && ['rigid', 'ball', ''].includes(word(bindings.kind)))) return null;   // its way is not known here: draw none rather than a wrong one
  switch (short) {
    case 'RigidJoint': case 'Ground': case 'GroundSolid': return LOCKED;
    case 'RevoluteJoint': case 'GearCoupling': return { slides: [], turns: [n] };
    case 'SliderJoint': case 'RackPinion': case 'CamFollower': return { slides: [n], turns: [] };
    case 'ScrewJoint': case 'CylindricalJoint': case 'MateSolid': case 'MateSolids': return cylinder(n);
    case 'PinSlotJoint': return { slides: [across(n)[0]], turns: [n] };
    case 'UniversalJoint': return { slides: [], turns: across(n) };       // two crossed axes square to the frame's axis (AS-009)
    case 'GeneralJoint': { const own = jointAxes(n), ways = tickedWays(bindings), along = way => own['XYZ'.indexOf(way)]; return { slides: ways.slides.map(along), turns: ways.turns.map(along) }; }
    case 'PathMate': return { slides: [X], turns: [] };                   // along its path (the way is the path's, not drawn here)
    case 'BallJoint': return { slides: [], turns: [X, Y, Z] };
    case 'PlanarJoint': case 'MateFaces': return planar(n);
    case 'Constrain': {
      const kind = word(bindings.kind) || 'coincident';
      if (kind === 'concentric') return word(bindings.lockTurn) === 'true' ? { slides: [n], turns: [] } : cylinder(n);
      if (kind === 'insert') return { slides: [], turns: [n] };
      if (kind === 'profileCentre') return { slides: [], turns: [n] };
      if (['angle', 'parallel', 'perpendicular', 'limitAngle'].includes(kind)) return { slides: [X, Y, Z], turns: [n] };
      return planar(n);       // coincident, distance, tangent: on the face
    }
    case 'AsBuiltJoint': return word(bindings.kind) === 'slider' ? { slides: [n], turns: [] } : { slides: [], turns: [n] };
    case 'OriginJoint': {
      const kind = word(bindings.kind) || 'rigid';
      return { rigid: LOCKED, revolute: { slides: [], turns: [n] }, slider: { slides: [n], turns: [] }, cylindrical: cylinder(n), ball: { slides: [], turns: [X, Y, Z] },
        planar: planar(n), pinSlot: { slides: [across(n || Z)[0]], turns: [n] } }[kind] || null;
    }
    default: return null;
  }
}

// What the triad shows for a body: `modules` the modules of this file it came through (its call chain), `motions` the Browser's reading
// ({ mates: [{ name, class, bindings }], parts: { name: state } }). Joints it went through one after the other add up, as the Browser's count
// does (mateFreedom.js); mates that only hold a face narrow each other, so two of them draw nothing. With no mate, a fixed part is
// locked and a free or placed part is free. null: not a part of the assembly (nothing drawn).
export function bodyMotions(modules = [], motions = {}, trace = null) {
  const mates = (motions.mates || []).filter(row => modules.includes(row.name));
  const counted = mates.length ? countedMotions(motions.counted, modules.find(name => motions.parts && name in motions.parts)) : null;
  if (counted) return counted;      // the server's count from all the mates together (AS-087)
  if (mates.length) {
    if (mates.length > 1 && mates.every(mate => String(mate.class || '').endsWith('.Constrain'))) {      // several face mates: what they leave together (AS-087)
      const left = heldFreedom(mates.map(mate => mate.name), trace);
      return left && { slides: left.slides, turns: left.turns, by: mates[mates.length - 1].name };
    }
    const found = mates.map(mate => mateMotions(mate, trace));
    if (found.includes(null) || (mates.length > 1 && mates.some(holdsOnly))) return null;
    const parallel = (a, b) => Math.abs(Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) - 1) < 1e-6;
    const merged = key => found.flatMap((row, i) => row[key].map(v => carried(trace, mates[i].name, mates[mates.length - 1].name, v))).filter((v, i, all) => !all.slice(0, i).some(other => parallel(v, other)));
    return { slides: merged('slides'), turns: merged('turns'), by: mates[mates.length - 1].name };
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
      const arrow = new THREE.ArrowHelper(way.clone().multiplyScalar(sign), new THREE.Vector3(), size, colourOf(v), size * 0.16, size * 0.07);
      arrow.traverse(part => { if (part.material) { part.material.depthTest = false; part.material.transparent = true; } part.renderOrder = 999; });
      group.add(arrow);
    }
  }
  for (const v of found.turns || []) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(size * 0.7, size * 0.012, 8, 96), material(colourOf(v)));
    ring.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), toScene(v).normalize());   // a torus lies in its xy plane: its axis is z
    ring.renderOrder = 999;
    const thin = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(new THREE.EllipseCurve(0, 0, size * 0.7, size * 0.7).getPoints(96)), new THREE.LineBasicMaterial({ color: colourOf(v), depthTest: false, transparent: true }));
    thin.renderOrder = 999;      // a line is never under a pixel wide: on a small part the ring alone was
    ring.add(thin);
    group.add(ring);
  }
  if (!(found.slides || []).length && !(found.turns || []).length) {
    const dot = new THREE.Mesh(new THREE.SphereGeometry(size * 0.045, 16, 12), material(0x8a8f98));
    dot.renderOrder = 999;
    group.add(dot);
  }
  return group;
}

/** The body the triad stands on, or null for none: the part of the open mate panel, else the one body selected when the setting is on or a mate panel is open. */
export function triadBody({ on = false, mate = null, ids = [], bodies = [], modulesOf = () => [] } = {}) {
  if (!on && !mate) return null;
  const own = mate?.part ? bodies.find(id => modulesOf(id).includes(mate.part)) : undefined;
  return own ?? (ids.length === 1 ? ids[0] : null);
}

/** The triad in a live scene: ctx { scene, meshes: () => Map(id -> mesh), chainOf: id -> call chain, viewKey: () => path, wake }. */
export function attachDofTriad({ scene, meshes, chainOf, viewKey, wake = () => {} }) {
  let glyph = null, motions = { path: null, mates: [], parts: {} }, ids = [], mate = null, on = getValues()['graphics.freedom'] === true;
  const clear = () => { if (!glyph) return; scene.remove(glyph); glyph.traverse(part => { part.geometry?.dispose?.(); part.material?.dispose?.(); }); glyph = null; };
  const draw = () => {
    clear();
    const modulesOf = id => bodyModules(chainOf(id) || [], viewKey() || '');
    const id = motions.path === (viewKey() || '') ? triadBody({ on, mate, ids, bodies: [...meshes().keys()], modulesOf }) : null, mesh = id !== null && meshes().get(id);
    const found = mesh && bodyMotions(modulesOf(id), motions, window.mtGuideTrace);
    if (!found) { wake(); return; }
    const box = new THREE.Box3().setFromObject(mesh), all = new THREE.Box3(), across3 = b => b.getSize(new THREE.Vector3()).length();
    for (const other of meshes().values()) if (other.visible) all.expandByObject(other);
    const size = Math.max(across3(box) * 0.22, all.isEmpty() ? 0 : across3(all) * 0.04, 1e-4);      // a pin in a large assembly still gets one that can be seen
    glyph = dofGlyph(found, size);
    box.getCenter(glyph.position);
    glyph.userData.by = found.by;
    scene.add(glyph);
    wake();
  };
  const onSelection = event => { ids = Array.isArray(event.detail?.ids) ? event.detail.ids : []; draw(); };
  const onMotions = event => { motions = { path: event.detail?.path ?? null, mates: event.detail?.mates || [], parts: event.detail?.parts || {}, counted: event.detail?.counted || {} }; draw(); };
  const onMate = event => { mate = event.detail || null; draw(); };
  const onSettings = () => { const next = getValues()['graphics.freedom'] === true; if (next !== on) { on = next; draw(); } };
  window.addEventListener('mt-mate-panel', onMate);
  window.addEventListener('mt-settings-change', onSettings);
  window.addEventListener('mt-scene-selection', onSelection);
  window.addEventListener('mt-assembly-motions', onMotions);
  return { redraw: draw, dispose: () => { clear(); window.removeEventListener('mt-mate-panel', onMate); window.removeEventListener('mt-settings-change', onSettings); window.removeEventListener('mt-scene-selection', onSelection); window.removeEventListener('mt-assembly-motions', onMotions); } };
}

// What BrowserTree sends the view (`mt-assembly-motions`): the assembly's mates with their inputs and each part's state, for the file at `path`.
export function assemblyMotions(assembly, path = '', counted = null) {
  return { path, ...(Object.keys(counted || {}).length ? { counted } : {}), mates: (assembly?.mates || []).map(row => ({ name: row.module.name, class: row.module.class, bindings: row.module.bindings || {} })),
    parts: Object.fromEntries((assembly?.components || []).map(row => [row.module.name, row.state])) };
}
