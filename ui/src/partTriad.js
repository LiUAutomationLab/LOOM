// Move (drag): a triad on a part that moves or turns it, through its mates, stopping at contact (audit AS-017, 2026-12-08).
// The server says where the part may go (motion.drag_part, mtstudio/motion/part_drag.py): a free part goes where it is dragged, a part a MateSet
// or Constrain places slides and turns only as its mates allow, a part on a frame joint is left to Drag parts (its joint). Any of them stops
// where it would run into another part. Letting go writes it: a free part opens Move/Copy with the move filled in (as before), a mated part
// gets its mate's start (motion.drag_write), so the mates solve from where it was dropped. A free component placed by its own bindings, or not
// placed yet, moved flat (a turn about the vertical and a shift), gets the move in those bindings (motion.drag_write; AS-014, 2026-12-09).
//
// Keys while the triad is on: R turns, T (or G) moves, Esc stops. The triad sits on the part's middle, so a turn is about the part itself.
import * as THREE from 'three';
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js';
import { poseFromMatrix } from './motionViewport.js';

const IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]];

/** A rigid move of the scene (a THREE.Matrix4's elements, column-major) as the model's 3 x 4 move: the scene's (x, y, z) are the model's (x, z, -y). */
export function sceneToModelMove(elements) {
  const e = elements, S = [[e[0], e[4], e[8], e[12]], [e[1], e[5], e[9], e[13]], [e[2], e[6], e[10], e[14]]];
  // model m -> scene C m with C = [[1,0,0],[0,0,1],[0,-1,0]]; the model move is C^T S C
  const C = [[1, 0, 0], [0, 0, 1], [0, -1, 0]], Ct = [[1, 0, 0], [0, 0, -1], [0, 1, 0]];
  const R = Ct.map(row => [0, 1, 2].map(j => [0, 1, 2].reduce((sum, k) => sum + row[k] * [0, 1, 2].reduce((s2, l) => s2 + S[k][l] * C[l][j], 0), 0)));
  const t = Ct.map(row => row[0] * S[0][3] + row[1] * S[1][3] + row[2] * S[2][3]);
  const clean = v => Math.abs(v) < 1e-12 ? 0 : v;
  return R.map((row, i) => [...row.map(clean), clean(t[i])]);
}

/** Whether a 3 x 4 move turns the part (more than a micro-radian), not only shifts it. */
export const turns = m => [0, 1, 2].some(i => [0, 1, 2].some(j => Math.abs(m[i][j] - (i === j ? 1 : 0)) > 1e-6));

/** Whether a move does anything at all. */
export const movesAtAll = m => turns(m) || Math.hypot(m[0][3], m[1][3], m[2][3]) > 1e-9;

/** The Move/Copy inputs a free part's drag writes: a shift as dx, dy, dz (mm), a turn as the matrix (12 numbers, metres). */
export function moveCopyBindings(m, solid) {
  const mm = value => `${Number((value * 1000).toFixed(3))} mm`;
  const base = solid ? { solid } : {};
  if (!turns(m)) return { ...base, dx: mm(m[0][3]), dy: mm(m[1][3]), dz: mm(m[2][3]) };
  return { ...base, matrix: `[${m.flat().map(v => Number(v.toPrecision(10))).join(', ')}]` };
}

/** Whether letting go writes the drag with motion.drag_write: a mated or exploded part, or a free part whose drop goes into its own place
 *  bindings (placeDx ...: a component placed by them or not placed yet, moved flat; audit AS-014, 2026-12-09). Else a Move/Copy opens. */
export const dropWritesPlace = reply => reply?.kind === 'mates' || reply?.kind === 'explode' || (reply?.kind === 'free' && reply.place === true);

/** The line under the triad: what the part does and what stopped it. */
export function triadStatus(reply, mode) {
  if (!reply) return `${mode === 'rotate' ? 'Turn' : 'Move'} the part: drag a handle (R turns, T moves, Esc stops)`;
  if (reply.error) return reply.error;
  if (reply.kind === 'joint') return reply.why || 'Its joint places it: use Drag parts';
  const how = reply.kind === 'mates' ? `as ${reply.module} allows` : reply.kind === 'explode' ? `as exploded step ${reply.module}: a slide and a turn (R) both go in the step when you let go` : 'freely';   // AS-022 round 3; the turn 2026-12-09
  return reply.stopped ? `Stopped: ${reply.contact}` : `Moves ${how}`;
}

// Ask the open model's engine (App.jsx's mt-run-command, with a reply).
const ask = (command, params, quiet = true) => new Promise(resolve => {
  window.dispatchEvent(new CustomEvent('mt-run-command', { detail: { command, params, quiet, reply: resolve } }));
});

/** The triad in a live scene. ctx: { scene, getCamera, renderer, controls, container, wake, meshes: () => Map(id -> mesh) }. Returns { start, stop, dispose }. */
export function attachPartTriad({ scene, getCamera, renderer, controls, container, wake = () => {}, meshes }) {
  let triad = null, pivot = null, state = null, chip = null;
  const pose = poses => window.dispatchEvent(new CustomEvent('mt-body-pose', { detail: { poses } }));
  const say = text => { if (chip) chip.querySelector('span').textContent = text; };
  const stop = () => {
    if (triad) { triad.detach(); scene.remove(triad.getHelper()); triad.dispose(); triad = null; }
    if (pivot) { scene.remove(pivot); pivot = null; }
    chip?.remove(); chip = null;
    window.removeEventListener('keydown', onKey, true);
    if (controls) controls.enabled = true;
    state = null; wake();
  };
  const setMode = mode => { if (!triad || !state) return; state.mode = mode; triad.setMode(mode); say(triadStatus(state.reply, mode)); chip?.querySelectorAll('button[data-mode]').forEach(b => b.classList.toggle('active', b.dataset.mode === mode)); wake(); };
  function onKey(event) {
    if (!state || event.target?.closest?.('input, textarea, [contenteditable="true"]')) return;
    const key = event.key.toLowerCase();
    if (key === 'r') setMode('rotate'); else if (key === 't' || key === 'g') setMode('translate'); else if (key === 'escape') { pose(null); stop(); } else return;
    event.preventDefault(); event.stopPropagation();
  }
  const current = () => sceneToModelMove(new THREE.Matrix4().multiplyMatrices(pivot.matrixWorld, state.startInverse).elements);
  // one question in flight: while it runs, the latest move waits, and only the newest is asked next
  const send = () => {
    if (!state || state.busy || !state.wanted) return;
    const matrix = state.wanted, asked = state;
    state.wanted = null; state.busy = true;
    ask('motion.drag_part', { mesh: state.id, matrix }).then(reply => {
      if (asked !== state) return;
      state.busy = false; state.reply = reply && (reply.ok !== false) ? reply : { error: reply?.error || 'The engine did not answer', kind: 'free', poses: { [state.id]: matrix }, matrix };
      if (state.reply.poses) pose(Object.fromEntries(Object.entries(state.reply.poses).map(([id, m]) => [id, poseFromMatrix(m)])));
      say(triadStatus(state.reply, state.mode));
      wake();
      if (state.wanted) send(); else if (state.dropped) finish();
    });
  };
  const finish = () => {
    const done = state, reply = done.reply;
    stop();
    if (!reply || reply.kind === 'joint' || !movesAtAll(reply.matrix || IDENTITY)) { pose(null); return; }
    if (dropWritesPlace(reply)) { ask('motion.drag_write', { mesh: done.id, matrix: reply.matrix }, false).then(() => pose(null)); return; }
    pose(null);   // a free part: Move/Copy opens with the move filled in (its preview shows it)
    window.dispatchEvent(new CustomEvent('mt-insert-module', { detail: { class: 'Geometry.Operations.MoveCopy', bindings: moveCopyBindings(reply.matrix, done.solid) } }));
  };
  const start = ({ id, solid } = {}) => {
    const mesh = meshes().get(id);
    if (!mesh) return;
    stop();
    const box = new THREE.Box3().setFromObject(mesh);
    pivot = new THREE.Object3D();
    box.getCenter(pivot.position);
    scene.add(pivot); pivot.updateMatrixWorld(true);
    state = { id, solid, mode: 'translate', startInverse: pivot.matrixWorld.clone().invert(), wanted: null, busy: false, reply: null, dropped: false };
    triad = new TransformControls(getCamera(), renderer.domElement);
    triad.setMode('translate'); triad.attach(pivot); scene.add(triad.getHelper());
    triad.addEventListener('change', wake);
    triad.addEventListener('objectChange', () => { if (!state) return; pivot.updateMatrixWorld(true); state.wanted = current(); send(); });
    triad.addEventListener('dragging-changed', drag => {
      if (controls) controls.enabled = !drag.value;
      if (drag.value || !state) return;
      state.dropped = true;
      if (!state.busy && !state.wanted) finish();
      else send();
    });
    chip = document.createElement('div');
    chip.className = 'part-triad-chip';
    chip.innerHTML = '<button type="button" data-mode="translate" class="active">Move (T)</button><button type="button" data-mode="rotate">Turn (R)</button><span></span><button type="button" data-stop>Done</button>';
    chip.addEventListener('click', event => { const mode = event.target.closest('button')?.dataset.mode; if (mode) setMode(mode); else if (event.target.closest('[data-stop]')) { pose(null); stop(); } });
    (container || renderer.domElement.parentElement)?.appendChild(chip);
    say(triadStatus(null, 'translate'));
    window.addEventListener('keydown', onKey, true);
    wake();
  };
  return { start, stop, dispose: stop };
}
