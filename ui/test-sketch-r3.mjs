// Design tools audit, round 3 (2026-12-09): the sketch editor split (SK-046) and the rows closed after it (SK-008, SK-050, SK-053,
// SK-056, SK-057, SK-060, SK-019, SK-052). The pure parts are run; what only the UI shows is checked in the source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { lockNote, lockPlacing } from './src/sketch/sketchDimBox.js';
import { SKETCH_KEY_COMMANDS, sketchKeyCommand, sketchKeyOf, sketchKeymap } from './src/sketch/sketchKeys.js';
import { addEdge, addPoint, emptySketch } from './src/sketch/sketchModel.js';

const source = file => readFileSync(new URL(`./src/sketch/${file}`, import.meta.url), 'utf8');
const editor = source('SketchEditor.jsx');

// Audit SK-046 (2026-12-09): SketchEditor.jsx is the coordinator; the value boxes, bars, status line, keys and handlers are modules.
test('SK-046: the editor is split into components and handler modules', () => {
  for (const [file, name] of [['DimPromptBox.jsx', 'DimPromptBox'], ['TypedHud.jsx', 'TypedHud'], ['SketchContextBar.jsx', 'SketchContextBar'], ['SketchStatusBar.jsx', 'SketchStatusLine'],
    ['SketchToolPanel.jsx', 'SketchToolPanel'], ['sketchKeyHandler.js', 'sketchKeyHandler'], ['sketchPointer.js', 'runOnDown'], ['sketchClick.js', 'runClick'],
    ['sketchP3Commands.js', 'runP3Command'], ['sketchSubmitPrompt.js', 'runSubmitPrompt'], ['sketchFinishTyped.js', 'runFinishTyped']]) {
    assert.match(source(file), new RegExp(`export (default )?(function|const) ${name}\\b`), `${file} exports ${name}`);
    assert.match(editor, new RegExp(`\\b${name}\\b`), `the editor uses ${name}`);
  }
  for (const css of ['sketchStatus.css', 'sketchContextBar.css', 'typedHud.css']) assert.ok(source(css).length > 100, css);
  const lines = editor.split('\n').length;
  assert.ok(lines < 2000, `SketchEditor.jsx has ${lines} lines (3015 before the split)`);
  assert.ok(!/const KIND_ICONS|const VARIANTS = |const HINTS = |^ {4}const key = event => \{\r?$/m.test(editor), 'the moved tables and the key handler are not left behind');
});

const slanted = () => {
  let m = emptySketch(), p, q;
  [m, p] = addPoint(m, 0, 0); [m, q] = addPoint(m, 0.03, 0.04);
  [m] = addEdge(m, 'line', { a: p, b: q });
  return { m, p, q };
};

// Audit SK-056 / SK-008 (2026-12-09): Shift+K holds the kind while placing (Space pans), as right-click does; the status line names the key.
test('SK-056: a key holds the dimension kind while placing, and the hint names it', () => {
  const row = SKETCH_KEY_COMMANDS.find(item => item.command === 'lock-kind');
  assert.deepEqual(row.defaults, ['Shift+K']);
  assert.equal(sketchKeyCommand({ key: 'K', shiftKey: true }, sketchKeymap({})), 'lock-kind');
  assert.equal(sketchKeyCommand({ key: 'k' }, sketchKeymap({})), 'mirror', 'K alone is still Mirror');
  assert.equal(sketchKeyOf('lock-kind', {}), 'Shift+K');
  assert.equal(sketchKeyOf('lock-kind', { 'sketch:lock-kind': ['Y'] }), 'Y', 'a key changed on the Shortcuts page is the one shown');
  const { m, p, q } = slanted(), free = { a: p, b: q };
  assert.equal(lockNote(free, 'Shift+K'), ' Shift+K or right-click holds this kind.');
  const held = lockPlacing(m, free, [0.015, 0.08]);
  assert.match(lockNote(held, 'Shift+K'), /^ Held as (Horizontal|Vertical|Aligned): shift\+K or right-click frees it\.$/);
  assert.equal(lockNote({ edge: 'c1' }, 'Shift+K'), '', 'nothing to hold for a circle');
  assert.ok(lockNote(free, 'Shift+K').length <= 60 && lockNote(held, 'Shift+K').length <= 60, 'short (SK-050)');
  assert.match(source('sketchKeyHandler.js'), /sketchKey === 'lock-kind'\) \{[\s\S]{0,300}lockPlacing\(live\.current\.model, old\.placing, world\)/);
  assert.match(source('SketchStatusBar.jsx'), /lockNote\(placing, sketchKeyOf\('lock-kind'/);
  assert.match(source('sketchPointer.js'), /if \(tool === 'dimension' && lockablePlacing\(draft\?\.placing\)\) \{[^\n]*lockPlacing\(/, 'right-click holds it too (SK-008)');
});

// Audit SK-050 (2026-12-09): every per-tool status hint is about 60 characters; what it used to teach is its `more`, the '?' tooltip.
test('SK-050: the per-tool hints are short and keep their teaching in the tooltip', async () => {
  const { TOOL_HINTS, MIRROR_DYNAMIC, toolHint, statusHint } = await import('./src/sketch/sketchHints.js');
  const { CLICK_TOOLS } = await import('./src/sketch/sketchTools.js');
  const rows = [...Object.values(TOOL_HINTS), ...Object.values(CLICK_TOOLS).map(tool => tool.hints).filter(Boolean), MIRROR_DYNAMIC];
  let taught = 0;
  for (const row of rows) for (let stage = 0; stage < [].concat(row).length; stage++) {
    const { text, more } = toolHint(row, stage);
    assert.ok(text.length > 0 && text.length <= 62, `${text.length}: ${text}`);
    if (more) { taught++; assert.ok(more.length > text.length, more); }
  }
  assert.ok(taught >= 40, `${taught} hints keep their long words`);
  assert.deepEqual(toolHint(['a', { text: 'b', more: 'bb' }], 5), { text: 'b', more: 'bb' }, 'past the last click: the last hint');
  assert.match(toolHint(TOOL_HINTS.fillet).more, /select them first/);
  assert.equal(statusHint(toolHint(TOOL_HINTS.fillet).text, { more: toolHint(TOOL_HINTS.fillet).more }).title.split('\n')[0], toolHint(TOOL_HINTS.fillet).more);
  assert.match(editor, /const toolRow = toolHint\(hintRow, stage\)/);
  assert.match(editor, /more: placing \? PLACE_HINTS\[placing\]\.more : toolRow\.more/);
});

// Audit SK-053 (2026-12-09): the suggestion list is driven by the keys: down and up mark one, Enter takes it, Esc closes the list.
test('SK-053: arrows, Enter and Esc drive the suggestion list', async () => {
  const { hintListKey } = await import('./src/sketch/sketchDimBox.js');
  const key = (k, extra = {}) => ({ key: k, ...extra });
  assert.deepEqual(hintListKey(key('ArrowDown'), 5, undefined), { at: 0 });
  assert.deepEqual(hintListKey(key('ArrowDown'), 5, 4), { at: 0 }, 'round from the last to the first');
  assert.deepEqual(hintListKey(key('ArrowUp'), 5, undefined), { at: 4 });
  assert.deepEqual(hintListKey(key('ArrowUp'), 5, 2), { at: 1 });
  assert.deepEqual(hintListKey(key('Enter'), 5, 2), { pick: 2 });
  assert.equal(hintListKey(key('Enter'), 5, undefined), null, 'nothing marked: Enter accepts the box');
  assert.deepEqual(hintListKey(key('Escape'), 5, undefined), { close: true });
  assert.equal(hintListKey(key('ArrowDown'), 0, undefined), null, 'no list: the arrows step the value');
  assert.equal(hintListKey(key('ArrowUp', { shiftKey: true }), 5, undefined), null, 'Shift+arrow still steps by 10');
  assert.equal(hintListKey(key('a'), 5, 1), null);
  const box = source('DimPromptBox.jsx');
  assert.match(box, /const move = hintListKey\(event, listed\.length, prompt\.hintAt\);/);
  assert.match(box, /onKeyDown=\{keys\}/);
  assert.match(box, /<DimHintList hints=\{\{ \.\.\.hints, next: listed \}\} active=\{prompt\.hintAt\}/);
  assert.match(box, /hintsClosed: shownValue\(row\)/, 'Esc closes the list for this text only');
  assert.match(source('DimensionBox.jsx'), /aria-selected=\{index === active\}/);
  assert.match(source('dimensionBox.css'), /\.dim-hint-list li\[aria-selected="true"\]/);
});

// Audit SK-060 (round 3): angles can be hidden one by one too: the menu offers it, the flag is written (`at 0mm 0mm hidden`, an
// angle has no place of its own) and the editor draws neither the arc nor the mark of a hidden angle.
test('SK-060: Hide this dimension works for angles', async () => {
  const { readSketch, writeSketch } = await import('./src/sketch/sketchModel.js');
  const { setDimFlag, hiddenDims, showAllDims } = await import('./src/sketch/sketchDimBox.js');
  const { markMenuItems } = await import('./src/sketch/sketchDimKinds.js');
  const model = readSketch(['point a 0 0', 'point b 0.02 0', 'point c 0 0.02', 'line l1 a b', 'line l2 a c', 'dim angle l1 l2 90', 'dim anglepts b a c 90']);
  for (const index of [5, 6]) {
    assert.ok(markMenuItems(model, index).some(row => row.run.name === 'markHideOne'), `angle ${index} offers Hide this dimension`);
    const hidden = setDimFlag(model, index, 'hidden', true, null);
    assert.notEqual(hidden, model, 'an angle with no place still hides');
    assert.deepEqual(hiddenDims(hidden), [index]);
    assert.match(writeSketch(hidden)[index], / at 0mm 0mm hidden$/);
    assert.equal(readSketch(writeSketch(hidden)).items[index].hidden, true, 'read back');
    assert.deepEqual(hiddenDims(showAllDims(hidden)), []);
  }
  const editor = source('SketchEditor.jsx');
  assert.match(editor, /ANGLE_DIMS\.includes\(item\.kind\) && !item\.hidden && /, 'no arc for a hidden angle');
  assert.match(editor, /if \(item\.t === 'dim' && item\.hidden\) return;/, 'no mark for a hidden angle');
});

// Audit SK-057 (round 3): path length and the doubled angle about a centre line are read, written, offered from the selection and drawn as marks.
test('SK-057: path length and doubled angle in the editor', async () => {
  const { readSketch, writeSketch, removeSelected } = await import('./src/sketch/sketchModel.js');
  const { extraRelations, applyExtraRelation, pathLength, doubledAngle } = await import('./src/sketch/sketchDimKinds.js');
  const rows = ['point o 0 0 fixed', 'point t 0 0.02 fixed', 'axis c o t', 'point p 0.01 0.01', 'line l o p', 'point q 0.01 0.03', 'line m p q',
    'dim pathlength l m 40mm', 'dim doubleangle l c 90', 'ref pathlength l m', 'ref doubleangle l c'];
  const model = readSketch(rows);
  assert.deepEqual(model.items[7], { t: 'dim', kind: 'pathlength', edges: ['l', 'm'], value: '40mm' });
  assert.deepEqual(model.items[8], { t: 'dim', kind: 'doubleangle', a: 'l', b: 'c', value: '90' });
  assert.deepEqual(writeSketch(model).slice(7), rows.slice(7), 'written back the same');
  assert.ok(Math.abs(pathLength(model, ['l', 'm']) - (Math.SQRT2 * 0.01 + 0.02)) < 1e-12);
  assert.ok(Math.abs(doubledAngle(model, 'l', 'c') - 90) < 1e-9);
  const edges = name => model.items.filter(item => item.name === name);
  const picked = [...edges('l'), ...edges('m')];
  assert.ok(extraRelations([], picked).includes('pathlength'));
  assert.ok(extraRelations([], picked).includes('doubleangle'));
  const added = applyExtraRelation(model, 'pathlength', [], picked);
  assert.match(writeSketch(added).at(-1), /^dim pathlength l m #\d+$/);
  assert.equal(added.dims.at(-1), `${Number(((Math.SQRT2 * 0.01 + 0.02) * 1000).toFixed(3))}mm`, 'holds the length it has now');
  const doubled = applyExtraRelation(model, 'doubleangle', [], [...edges('c'), ...edges('l')]);
  assert.equal(writeSketch(doubled).at(-1), 'dim doubleangle l c 90', 'the axis is the centre line, whichever was picked first');
  assert.ok(!writeSketch(removeSelected(model, new Set(['e:m']))).some(row => /^(dim|ref) pathlength/.test(row)), 'a removed edge takes the path length with it');
  assert.ok(!writeSketch(removeSelected(model, new Set(['e:c']))).some(row => /doubleangle/.test(row)), 'and the centre line its doubled angle');
  const editor = source('SketchEditor.jsx');
  assert.match(editor, /item\.kind === 'doubleangle' \? `2∠ \$\{value\}` : `⤳ \$\{value\}`/);
});

// Audit SK-019 (round 3): drawing and dragging while orbited. The turned 3D view meets the pointer with the sketch plane; a press near a
// point drags it on the plane (the view does not turn), a click with a drawing tool places there; the editor's own handlers run on that point.
test('SK-019: a pointer in the turned view lands on the sketch plane', async () => {
  const { planeHit, planePoint, sketchFrame } = await import('./src/sketch/sketchCamera.js');
  const { planePointerEvent } = await import('./src/sketch/sketchInView.js');
  for (const plane of [{ normal: [0, 0, 1], origin: [0, 0, 0] }, { normal: [0, -1, 0], origin: [0, 0.01, 0] }, { normal: [1, 2, 3], origin: [0.01, 0.02, -0.03] }]) {
    const spot = [0.012, -0.007], target = planePoint(plane, spot), from = [target[0] + 0.3, target[1] - 0.2, target[2] + 0.5];
    const n = sketchFrame(plane).n, ahead = (from[0] - target[0]) * n[0] + (from[1] - target[1]) * n[1] + (from[2] - target[2]) * n[2];
    const shot = ahead > 0 ? from : [2 * target[0] - from[0], 2 * target[1] - from[1], 2 * target[2] - from[2]];
    const hit = planeHit(plane, shot, [target[0] - shot[0], target[1] - shot[1], target[2] - shot[2]]);
    assert.ok(Math.hypot(hit[0] - spot[0], hit[1] - spot[1]) < 1e-12, 'a slanted ray meets the plane at the point it was aimed at');
    const u = sketchFrame(plane).u;
    assert.equal(planeHit(plane, shot, u), null, 'a ray along the plane misses');
    assert.equal(planeHit(plane, shot, [shot[0] - target[0], shot[1] - target[1], shot[2] - target[2]]), null, 'the plane behind the ray');
  }
  const svg = { tag: 'svg' }, event = planePointerEvent({ phase: 'down', uv: [0.01, 0.02], keys: { shift: true } }, ([a, b]) => [100 + a * 1000, 300 - b * 1000], { left: 5, top: 7 }, svg);
  assert.deepEqual([event.type, event.clientX, event.clientY, event.button, event.buttons, event.shiftKey, event.target], ['pointerdown', 115, 287, 0, 1, true, svg]);
  assert.equal(planePointerEvent({ phase: 'up', uv: [0, 0] }, () => [0, 0], { left: 0, top: 0 }, svg).buttons, 0);
});

test('SK-019: the 3D view hands a press near a point, and a click with a drawing tool, to the editor', async () => {
  const THREE = await import('three');
  const { attachSketchInView } = await import('./src/sketch/sketchInViewScene.js');
  const { planePoint } = await import('./src/sketch/sketchCamera.js');
  const events = new EventTarget(); globalThis.window = events;
  const box = { left: 0, top: 0, width: 800, height: 600 }, container = Object.assign(new EventTarget(), { getBoundingClientRect: () => box });
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(45, 800 / 600, 0.01, 100);
  const controls = { target: new THREE.Vector3(), enabled: true, enableDamping: false, update() { camera.lookAt(this.target); } };
  const hook = attachSketchInView({ scene, getCamera: () => camera, controls, container, wake: () => {}, ortho: () => {}, ownCamera: () => {}, animateTo: () => {} });
  const plane = { normal: [0, 0, 1], origin: [0, 0, 0] }, toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
  const told = []; events.addEventListener('mt-sketch-plane-pointer', event => told.push(event.detail));
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'orbit', plane, name: 'S', lines: [], construction: [], points: [['p', 0.01, 0.005]], drawing: false } }));
  camera.position.copy(toScene([0.05, -0.08, 0.1])); controls.update(); camera.updateMatrixWorld();      // turned well off the normal
  const screen = uv => { const p = toScene(planePoint(plane, uv)).project(camera); return [(p.x + 1) / 2 * 800, (1 - p.y) / 2 * 600]; };
  const fire = (target, type, [x, y], extra = {}) => { const event = Object.assign(new Event(type), { clientX: x, clientY: y, button: 0, ...extra }); target.dispatchEvent(event); return event; };
  const close = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9;
  // a press on the point: it is held on the plane, the view does not turn, and it follows the pointer
  fire(container, 'pointerdown', screen([0.01, 0.005]));
  assert.equal(controls.enabled, false, 'the view does not turn while a point is dragged');
  fire(events, 'pointermove', screen([0.02, 0.012]));
  fire(events, 'pointerup', screen([0.02, 0.012]));
  assert.deepEqual(told.map(row => row.phase), ['down', 'move', 'up']);
  assert.ok(close(told[0].uv, [0.01, 0.005]) && close(told[1].uv, [0.02, 0.012]) && close(told[2].uv, [0.02, 0.012]), 'on the plane under the pointer');
  assert.equal(controls.enabled, true);
  // away from the points, with the select tool: the view turns as before, nothing is told
  told.length = 0;
  fire(container, 'pointerdown', screen([-0.02, 0.01])); fire(events, 'pointerup', screen([-0.02, 0.01]));
  assert.deepEqual(told, []);
  // a drawing tool: a click places at the plane point; a drag still only turns the view
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'orbit', plane, name: 'S', lines: [], construction: [], points: [], drawing: true } }));
  fire(container, 'pointerdown', screen([-0.02, 0.01])); fire(events, 'pointerup', screen([-0.02, 0.01]));
  assert.deepEqual(told.map(row => row.phase), ['down', 'up']);
  assert.ok(close(told[0].uv, [-0.02, 0.01]));
  told.length = 0;
  const [x, y] = screen([0, 0]);
  fire(container, 'pointerdown', [x, y]); fire(events, 'pointerup', [x + 30, y]);
  assert.deepEqual(told, [], 'a drag turned the view');
  hook.dispose();
  // the editor runs its own handlers on the plane point, only while orbiting
  assert.match(editor, /\(\{ down: h\.onDown, move: h\.onMove, hover: h\.onMove, up: h\.onUp \}\)\[detail\.phase\]\?\.\(planePointerEvent\(detail, h\.toScreen/);
  assert.match(editor, /planeHandlers\.current = \{ onDown, onMove, onUp, toScreen \};/);
  assert.match(editor, /drawing: tool !== 'select', onPlanePointer/);
});

// Audit SK-019 (round 4): the rubber band while orbited. The pointer over the turned view (no button) is met with the plane and moves the
// editor's cursor ('hover'); the editor's own 2D preview of every draw tool is sent as (u, v) polylines and drawn on the plane in the 3D view.
test('SK-019: the rubber band follows the pointer on the sketch plane while orbited', async () => {
  const THREE = await import('three');
  const { attachSketchInView } = await import('./src/sketch/sketchInViewScene.js');
  const { planePoint } = await import('./src/sketch/sketchCamera.js');
  const { draftLines, planePointerEvent } = await import('./src/sketch/sketchInView.js');
  // a hover is a pointer move with no button held, so the editor's move handler only moves its cursor (no drag, no marquee)
  const hover = planePointerEvent({ phase: 'hover', uv: [0.01, 0.02] }, ([a, b]) => [a * 1000, -b * 1000], { left: 0, top: 0 }, {});
  assert.deepEqual([hover.type, hover.buttons], ['pointermove', 0]);
  assert.equal(planePointerEvent({ phase: 'move', uv: [0, 0] }, () => [0, 0], { left: 0, top: 0 }, {}).buttons, 1, 'a drag move still holds the button');
  assert.deepEqual(draftLines([[0, 0], [0.01, 0.02]], [[[1, 1]], [[0, 0], [1, 0], [1, 1]]]), [[[0, 0], [0.01, 0.02]], [[0, 0], [1, 0], [1, 1]]], 'the preview and ghosts with two or more points');
  assert.deepEqual(draftLines(null, []), [], 'no draft: nothing');

  const events = new EventTarget(); globalThis.window = events;
  const box = { left: 0, top: 0, width: 800, height: 600 }, container = Object.assign(new EventTarget(), { getBoundingClientRect: () => box });
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(45, 800 / 600, 0.01, 100);
  const controls = { target: new THREE.Vector3(), enabled: true, enableDamping: false, update() { camera.lookAt(this.target); } };
  const hook = attachSketchInView({ scene, getCamera: () => camera, controls, container, wake: () => {}, ortho: () => {}, ownCamera: () => {}, animateTo: () => {} });
  const plane = { normal: [0, -1, 0], origin: [0, 0.01, 0] }, toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
  const told = []; events.addEventListener('mt-sketch-plane-pointer', event => told.push(event.detail));
  const draftObjects = () => { let group = null; scene.traverse(item => { if (item.userData.sketchDraft) group = item; }); return group; };
  const fire = (target, type, [x, y], extra = {}) => target.dispatchEvent(Object.assign(new Event(type), { clientX: x, clientY: y, button: 0, buttons: 0, ...extra }));
  // a draft sent before orbit is not drawn (the editor is drawing in 2D then)
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'draft', lines: [[[0, 0], [0.01, 0]]] } }));
  assert.equal(draftObjects()?.children.length || 0, 0);
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'orbit', plane, name: 'S', lines: [], construction: [], points: [], drawing: true } }));
  camera.position.copy(toScene([0.06, -0.1, 0.07])); controls.update(); camera.updateMatrixWorld();
  const screen = uv => { const p = toScene(planePoint(plane, uv)).project(camera); return [(p.x + 1) / 2 * 800, (1 - p.y) / 2 * 600]; };
  fire(container, 'pointermove', screen([0.02, -0.01]));
  assert.equal(told.length, 1); assert.equal(told[0].phase, 'hover');
  assert.ok(Math.hypot(told[0].uv[0] - 0.02, told[0].uv[1] + 0.01) < 1e-9, 'the hover lands on the plane under the pointer');
  fire(container, 'pointermove', screen([0.03, 0]), { buttons: 1 });
  assert.equal(told.length, 1, 'a move with a button held turns the view: no hover');
  // the editor's preview (a rectangle being drawn) is drawn on the plane, at the model points of its (u, v)
  const rect = [[0, 0], [0.02, 0], [0.02, -0.01], [0, -0.01], [0, 0]];
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'draft', lines: [rect] } }));
  const drawn = draftObjects().children;
  assert.equal(drawn.length, 1);
  const position = drawn[0].geometry.getAttribute('position');
  assert.equal(position.count, 8, 'four sides, two ends each');
  const corner = toScene(planePoint(plane, [0.02, -0.01]));
  assert.ok(Math.hypot(position.getX(3) - corner.x, position.getY(3) - corner.y, position.getZ(3) - corner.z) < 1e-9, 'on the sketch plane in the model');
  assert.equal(drawn[0].material.depthTest, false, 'seen over the part');
  // a new outline (the model changed) keeps the band; an empty draft clears it; Normal To (follow) clears it
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'orbit', plane, name: 'S', lines: [[[0, 0], [0.01, 0]]], construction: [], points: [], drawing: true } }));
  assert.equal(draftObjects().children.length, 1);
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'draft', lines: [] } }));
  assert.equal(draftObjects().children.length, 0);
  events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'draft', lines: [rect] } }));
  hook.dispose();
  assert.equal(draftObjects(), null, 'gone with the view');
  // the editor sends its own 2D preview (every draw tool's: previewOf) and the Mirror ghosts, again whenever the draft or tool changes
  assert.match(editor, /useSketchDraftInView\(\{ orbit, store: cursorStore, linesOf: cursor => draftLines\(previewOf\(cursor\), mirrorGhostOf\(cursor\)\), deps: \[draft, tool,/);
  assert.match(source('sketchInView.js'), /store\.subscribe\(update\)/);
});
