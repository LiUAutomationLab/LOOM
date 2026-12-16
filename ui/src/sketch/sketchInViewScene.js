// Audit SK-019 (2026-12-08): the 3D view's side of drawing a sketch. The sketch editor (a flat drawing over the 3D view) tells this module where it
// looks; the camera then stands normal to the sketch plane with the same scale and pan, so the part is seen shaded behind the drawing and lines up
// with it. Orbit hands the mouse to the 3D view: the drawing fades out and the sketch is drawn here, on its plane in the model; Normal To (Ctrl+8,
// the Normal to button, Esc) brings the camera back square and the editor takes over again. Editing happens only while normal to the plane.
//
// Events (window):
//   mt-sketch-in-view  detail: { action: 'follow', plane, view: { scale, ox, oy }, editor: element, name }   the editor's view changed (normal to the plane)
//                      detail: { action: 'orbit', plane, lines: [[[u, v], ...], ...], construction: [[[u, v], ...], ...], name }   orbit: draw the sketch here
//                      detail: { action: 'end' }   the sketch closed: put the view as it was (camera type, grid, the sketch's own drawing)
//   mt-sketch-turned   sent by this module: the camera left the normal (the view cube, a standard view): the editor goes to orbit
//   mt-sketch-normal   sent by this module: Normal To was asked while orbiting: the editor snaps back to drawing
//   mt-sketch-plane-pointer  sent by this module while orbiting (audit SK-019, round 3): detail { phase: down|move|up, uv: [u, v], button, keys }:
//                      a left press within 8 px of a sketch point (orbit detail `points`) drags it on the plane (the view does not turn), and with
//                      a drawing tool (orbit detail `drawing`) a left click that did not turn the view places at the plane point under it.
//                      Round 4: with a drawing tool, the pointer moving over the view with no button held is told as phase 'hover' (the editor's
//                      cursor, snaps and rubber band follow it)
//   mt-sketch-in-view  detail: { action: 'draft', lines: [[[u, v], ...], ...] }   while orbited (round 4): the rubber band, the editor's own 2D preview,
//                      drawn on the plane over the part (never hidden by it); an empty list clears it
import * as THREE from 'three';
import { orbitLook, planeHit, planePoint, sketchCamera, sketchFrame, sketchSegments, turnedAway } from './sketchCamera.js';

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const fromScene = ({ x, y, z }) => [x, -z, y];
const LINE = 0x3b82f6, CONSTRUCTION = 0x8a94a6, DRAFT = 0xf59e0b;

// `ortho(half)` puts the orthographic camera on with that half height; `ownCamera()` puts back the camera the preferences choose; `hidden()` lists
// what is hidden while drawing (the 3D grid: the editor draws its own); `box()` the model's box; `animateTo` the view's own camera move.
export function attachSketchInView({ scene, getCamera, controls, container, wake, ortho, ownCamera, hidden = () => [], box = () => null, animateTo, stopTween = () => {}, active = () => true }) {
  let state = null;   // { follow, orbit, normal, shown: [visible], own: [object] }
  const group = new THREE.Group();
  group.userData.sketchInView = true;
  scene.add(group);
  const drafts = new THREE.Group();   // the rubber band while orbited (round 4): apart from the outline, which is redrawn only when the model changes
  drafts.userData.sketchInView = true; drafts.userData.sketchDraft = true;
  scene.add(drafts);
  const empty = holder => { for (const child of [...holder.children]) { holder.remove(child); child.geometry?.dispose(); child.material?.dispose(); } };
  const clearDraft = () => empty(drafts);
  const clear = () => { empty(group); clearDraft(); };
  const segments = (points, colour, opacity, depthTest) => {
    const object = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points.map(toScene)), new THREE.LineBasicMaterial({ color: colour, transparent: opacity < 1, opacity, depthTest }));
    object.raycast = () => {}; object.renderOrder = depthTest ? 31 : 30;
    return object;
  };
  const hideOwn = name => {   // the sketch being edited is also in the scene as it was last built: hidden, so the old and the new do not both show
    if (!name) return;
    scene.traverse(item => { if (item.userData.sketch === name && item.visible) { item.visible = false; state.own.push(item); } });
  };
  // the grid is rebuilt as the view zooms (a new one keeps the old one's on/off), so what is hidden is looked up again each time, by place in the list
  const hide = () => hidden().forEach(item => { if (item) item.visible = false; });
  const show = () => hidden().forEach((item, index) => { if (item && state.shown[index] !== undefined) item.visible = state.shown[index]; });
  const begin = name => {
    if (state) return;
    state = { follow: null, orbit: false, normal: null, shown: hidden().map(item => item?.visible), own: [] };
    hide();
    hideOwn(name);
  };
  const upright = way => { const up = getCamera().up; if (way) up.copy(way); else up.set(0, 1, 0); };
  const place = () => {   // the camera normal to the plane, the plane point under the canvas centre where the editor has it, at the editor's scale
    const row = state?.follow;
    if (!row?.editor?.isConnected) return;
    const canvas = container.getBoundingClientRect(), editor = row.editor.getBoundingClientRect();
    if (!canvas.height || !row.view?.scale) return;
    const model = box(), size = model && !model.isEmpty() ? model.getSize(new THREE.Vector3()).length() : 1;
    const middle = model && !model.isEmpty() ? fromScene(model.getCenter(new THREE.Vector3())) : [0, 0, 0];
    const pose = sketchCamera({ plane: row.plane, view: row.view, editor, canvas, distance: 1 });
    const reach = Math.max(1, size * 2 + Math.hypot(...pose.target.map((c, i) => c - middle[i])));   // back far enough to see all the model in front of the plane
    const { target, position, half, normal } = sketchCamera({ plane: row.plane, view: row.view, editor, canvas, distance: reach });
    stopTween();
    ortho(half);
    upright(row.plane.xDirection ? toScene(sketchFrame(row.plane).v) : null);      // a sketch with its own horizontal is seen with that level (audit SK-004)
    const damping = controls.enableDamping; controls.enableDamping = false; controls.update(); controls.enableDamping = damping;   // spend any drift left from an orbit first
    getCamera().position.copy(toScene(position)); controls.target.copy(toScene(target)); controls.update();
    state.normal = normal;
    wake();
  };
  const showDraft = lines => {   // the editor's 2D preview, mapped through the sketch plane: the same (u, v) points, on the plane in the model
    clearDraft();
    const points = sketchSegments(state.plane, lines);
    if (points.length) drafts.add(segments(points, DRAFT, 0.95, false));
    wake();
  };
  const onSketch = event => {
    if (!active()) return;
    const detail = event.detail || {};
    if (detail.action === 'end') { end(); return; }
    if (detail.action === 'draft') { if (state?.orbit && state.plane) showDraft(detail.lines || []); else clearDraft(); return; }
    begin(detail.name);
    if (detail.action === 'follow') {
      const wasOrbit = state.orbit;
      state.orbit = false; state.follow = detail; clear();
      hide();
      place();
      if (wasOrbit) wake();
    } else if (detail.action === 'orbit') {
      empty(group);   // the outline only: the rubber band stays until the editor sends a new one
      state.plane = detail.plane; state.points = detail.points || []; state.drawing = Boolean(detail.drawing);
      const lines = sketchSegments(detail.plane, detail.lines), dashed = sketchSegments(detail.plane, detail.construction);
      if (lines.length) { group.add(segments(lines, LINE, 1, true)); group.add(segments(lines, LINE, 0.35, false)); }   // seen, and faint where the part hides it
      if (dashed.length) group.add(segments(dashed, CONSTRUCTION, 0.6, false));
      if (!state.orbit) {   // first time: the view the preferences choose, the grid back, and a slanted look so the plane reads as 3D
        state.orbit = true;
        upright(null);
        show();
        ownCamera();
        if (!turnedAway(getCamera().position.clone().sub(controls.target).toArray(), toScene(state.normal || [0, 0, 1]).toArray())) {
          const look = toScene(orbitLook(detail.plane)), distance = getCamera().position.distanceTo(controls.target);
          animateTo(controls.target.clone().addScaledVector(look, distance).toArray(), controls.target.toArray());
        }
      }
      wake();
    }
  };
  function end() {
    clearDraft();
    if (!state) return;
    clear();
    show();
    state.own.forEach(item => { item.visible = true; });
    state = null;
    upright(null);
    ownCamera(); wake();
  }
  // The camera moved (called from the render loop when it did): turned off the normal while drawing means the user turned the view (view cube,
  // a standard view): the editor goes to orbit, so the drawing is never shown over a view it does not match.
  const moved = () => {
    if (!state || state.orbit || !state.normal || !state.follow) return;
    const camera = getCamera(), look = fromScene(camera.position.clone().sub(controls.target));
    if (turnedAway(look, state.normal)) window.dispatchEvent(new CustomEvent('mt-sketch-turned'));
  };
  // A view command while a sketch is open: Normal To while orbiting goes back to drawing (true: the command is taken).
  const command = action => {
    if (!state || !state.orbit || action !== 'view:normal-to') return false;
    window.dispatchEvent(new CustomEvent('mt-sketch-normal'));
    return true;
  };
  // ---- drawing and dragging while orbited (audit SK-019, round 3): the pointer met with the sketch plane, handed to the editor
  const caster = new THREE.Raycaster();
  const hitOf = event => {
    const r = container.getBoundingClientRect();
    if (!r.width || !r.height || !state?.plane) return null;
    getCamera().updateMatrixWorld();
    caster.setFromCamera(new THREE.Vector2((event.clientX - r.left) / r.width * 2 - 1, 1 - (event.clientY - r.top) / r.height * 2), getCamera());
    return planeHit(state.plane, fromScene(caster.ray.origin), fromScene(caster.ray.direction));
  };
  const screenOf = uv => {
    const r = container.getBoundingClientRect(), p = toScene(planePoint(state.plane, uv)).project(getCamera());
    return [r.left + (p.x + 1) / 2 * r.width, r.top + (1 - p.y) / 2 * r.height];
  };
  const tell = (phase, uv, event) => window.dispatchEvent(new CustomEvent('mt-sketch-plane-pointer', {
    detail: { phase, uv, button: 0, keys: { shift: Boolean(event.shiftKey), ctrl: Boolean(event.ctrlKey), alt: Boolean(event.altKey), meta: Boolean(event.metaKey) } } }));
  let press = null;      // { mode: 'drag', enabled, uv } a point held on the plane; { mode: 'click', x, y } a press that may be a click
  const onPress = event => {
    if (!state?.orbit || !state.plane || event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || !active()) return;
    const uv = hitOf(event);
    if (!uv) return;
    const near = state.points.some(([, a, b]) => { const [x, y] = screenOf([a, b]); return Math.hypot(x - event.clientX, y - event.clientY) <= 8; });
    if (near) {      // the view does not turn: the point follows the pointer on the plane
      press = { mode: 'drag', enabled: controls.enabled, uv };
      controls.enabled = false; event.stopPropagation(); event.preventDefault?.();
      tell('down', uv, event);
    } else if (state.drawing) press = { mode: 'click', x: event.clientX, y: event.clientY };
  };
  const onHover = event => {   // round 4: with a drawing tool, the pointer over the turned view (no button held) moves the editor's cursor on the plane
    if (press || event.buttons || !state?.orbit || !state.drawing || !state.plane || !active()) return;
    const uv = hitOf(event);
    if (uv) tell('hover', uv, event);
  };
  const onDrag = event => {
    if (press?.mode !== 'drag') return;
    const uv = hitOf(event);
    if (uv) { press.uv = uv; tell('move', uv, event); }
    event.stopPropagation();
  };
  const onRelease = event => {
    const was = press; press = null;
    if (!was || !state?.orbit) { if (was?.mode === 'drag') controls.enabled = was.enabled; return; }
    if (was.mode === 'drag') { controls.enabled = was.enabled; tell('up', hitOf(event) || was.uv, event); event.stopPropagation(); return; }
    if (Math.hypot(event.clientX - was.x, event.clientY - was.y) > 4) return;      // it was a drag: the view turned
    const uv = hitOf(event);
    if (uv) { tell('down', uv, event); tell('up', uv, event); }
  };
  container.addEventListener?.('pointerdown', onPress, true);
  container.addEventListener?.('pointermove', onHover);
  window.addEventListener('pointermove', onDrag, true);
  window.addEventListener('pointerup', onRelease, true);
  const resized = () => { if (state && !state.orbit) place(); };
  const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(resized);
  observer?.observe(container);
  window.addEventListener('mt-sketch-in-view', onSketch);
  return {
    moved, command,
    drawing: () => Boolean(state && !state.orbit),   // the view is held flat and square to the sketch
    dispose: () => {
      end(); observer?.disconnect(); window.removeEventListener('mt-sketch-in-view', onSketch); scene.remove(group); scene.remove(drafts); clear();
      container.removeEventListener?.('pointerdown', onPress, true); container.removeEventListener?.('pointermove', onHover); window.removeEventListener('pointermove', onDrag, true); window.removeEventListener('pointerup', onRelease, true);
    },
  };
}
