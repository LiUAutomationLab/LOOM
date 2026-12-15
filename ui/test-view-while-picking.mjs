// The camera and the panels while a command is picking (hands-on batch 4, group D, 2026-12-08): HS-11, HS-02, HA-16, HA-14.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { featureViewHeld, forgetCamera, keepCamera, keptCamera } from './src/cameraMemory.js';
import { coveredSides, freeSpan, noteSpot, panelShouldMove } from './src/viewFreeArea.js';
import { BY_ID, defaultValues } from './src/settings.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const view = { left: 0, top: 0, right: 1200, bottom: 800 };
const browser = { left: 10, top: 10, right: 250, bottom: 790 };          // the Browser at the left
const panel = { left: 888, top: 164, right: 1188, bottom: 700 };        // a command panel docked at the right, below the view cube

// Hands-on HS-11 (2026-12-08): a view made again for the same open file keeps its camera; only a file without one (just opened) is fitted
test('HS-11: the camera of an open file outlives the 3D view, and is forgotten when the file closes', () => {
  assert.equal(keptCamera('User Library/Box/Box.mt'), null);
  keepCamera('User Library/Box/Box.mt', { position: [1, 2, 3], target: [0, 0, 0], zoom: 1 });
  assert.deepEqual(keptCamera('User Library/Box/Box.mt').position, [1, 2, 3]);
  assert.equal(keptCamera('User Library/Other/Other.mt'), null, 'each file has its own camera');
  keepCamera('', { position: [1, 1, 1], target: [0, 0, 0] });
  assert.equal(keptCamera(''), null, 'a view with no file keeps nothing');
  keepCamera('User Library/Box/Box.mt', { position: null, target: [0, 0, 0] });
  assert.deepEqual(keptCamera('User Library/Box/Box.mt').position, [1, 2, 3], 'a broken pose does not replace a good one');
  forgetCamera('User Library/Box/Box.mt');
  assert.equal(keptCamera('User Library/Box/Box.mt'), null);
});

// Hands-on HS-11 (2026-12-08): the cause was the 3D view's mount: its camera lived in a ref of the view itself, so a view made again (an empty or
// failed preview build, a reload) found none and fitted the whole model
test('HS-11: the 3D view takes the kept camera before it fits, and keeps its own as it closes', () => {
  const source = read('./src/ThreeWireframe.jsx');
  const mount = source.indexOf('const kept=keptCamera(viewKey)'), fit = source.indexOf('else fitView(true);', mount);
  assert.ok(mount > 0 && fit > mount, 'the kept camera is read before the fallback fit');
  assert.match(source.slice(mount, fit), /else if\(kept\)\{controls\.target\.fromArray\(kept\.target\);camera\.position\.fromArray\(kept\.position\);\}/);
  assert.match(source, /keepCamera\(viewKey, \{ position: camera\.position\.toArray\(\), target: controls\.target\.toArray\(\)/);
  const update = source.slice(source.indexOf('const update=data=>{'), source.indexOf('sectionControl.current=section;'));
  // the one exception (the user, 2026-12-11: "after building a part, it should fit to screen"): a part that grows past its last bounds is
  // fitted; an edit inside them, a sketch, a reopened view (no bounds yet) and a failed build that comes back keep the person's camera
  assert.doesNotMatch(update.replace('if(grew)fitView();', ''), /fitView|preset\(/, 'a model update moves the camera only when the part grew');
  assert.match(update, /const grew=solidBox!==null&&!solids\.isEmpty\(\)/, 'no bounds yet (a view made again) or no solids: no fit');
  assert.match(update, /if\(solidBox===null\|\|!solids\.isEmpty\(\)\)solidBox=solids;/, 'an empty build keeps the last bounds');
  const workspace = read('./src/LibraryWorkspace.jsx');
  assert.match(workspace, /useEffect\(\(\) => \(\) => \{ window\.setTimeout\(\(\) => forgetCamera\(sourcePath\), 0\); \}, \[sourcePath\]\);/);
});

// Hands-on HS-11 (2026-12-08): the view asked for after a feature waits for its build; with a command open by then it is dropped
test('HS-11: a waiting after-feature view does not move the camera while a command panel is open', () => {
  assert.equal(featureViewHeld({ action: 'view:iso', feature: true }, true), true);
  assert.equal(featureViewHeld({ action: 'view:iso', feature: true }, false), false);
  assert.equal(featureViewHeld({ action: 'view:frame' }, true), false, 'a finished sketch still frames its plane');
  assert.equal(featureViewHeld(null, true), false);
  const workspace = read('./src/LibraryWorkspace.jsx');
  assert.match(workspace, /waitView\(\{ action: mode === 'fit' \? 'fit' : 'view:iso', frame: null, feature: true \}\)/);
  assert.match(workspace, /if \(featureViewHeld\(view, Boolean\(window\.document\.querySelector\('\.module-form\.step-panel'\)\)\)\) return;/);
});

// Hands-on HS-02 (2026-12-08): after OK on Edge flange or Hem the camera stays where it is, unless Preferences ask for a fit
test('HS-02: a feature added keeps the view by default; Isometric and Fit are still offered', () => {
  assert.equal(BY_ID.get('design.afterFeature').default, 'stay');
  assert.equal(defaultValues()['design.afterFeature'], 'stay');
  assert.deepEqual(BY_ID.get('design.afterFeature').options.map(row => row.value ?? row[0] ?? row).sort(), ['fit', 'iso', 'stay']);
  assert.match(read('./src/LibraryWorkspace.jsx'), /if \(mode === 'stay'\) return;/);
});

// Hands-on HA-16 (2026-12-08): the free part of the view is what the Browser and the command panel leave
test('HA-16: the covered sides and the free stretch of the view', () => {
  assert.deepEqual(coveredSides(view, [browser, panel]), { left: 260, right: 322 });
  assert.deepEqual(coveredSides(view, [browser, panel], { top: 30, bottom: 60 }), { left: 260, right: 0 }, 'a panel below the band does not count');
  const span = freeSpan(view, [browser, panel]);
  assert.equal(span.from, 260); assert.equal(span.to, 878); assert.equal(span.shift, -31);
  assert.equal(freeSpan(view, []).shift, 0);
  const wide = { left: 0, top: 0, right: 700, bottom: 800 };
  assert.equal(freeSpan(wide, [{ left: 0, top: 0, right: 600, bottom: 800 }]).shift, 0, 'panels leaving less than 40% free: the whole view counts, as before');
  assert.equal(freeSpan(view, [{ left: 0, top: 0, right: 0, bottom: 0 }]).shift, 0, 'a hidden panel covers nothing');
});

test('HA-16: the panel moves off a picked part only when the part is less in the way on the other side', () => {
  const there = { left: 262, top: 164, right: 562, bottom: 700 };     // beside the Browser
  assert.equal(panelShouldMove({ left: 900, top: 300, right: 1100, bottom: 500 }, panel, there), true, 'a part under the right panel');
  assert.equal(panelShouldMove({ left: 600, top: 300, right: 800, bottom: 500 }, panel, there), false, 'a part clear of the panel');
  assert.equal(panelShouldMove({ left: 100, top: 100, right: 1150, bottom: 750 }, panel, there), false, 'a part across the whole view: no gain in moving');
  assert.equal(panelShouldMove(null, panel, there), false);
});

test('HA-16: the wiring: the pick events move the panel, CSS puts it on that side, Fit view and the agent view use the free part', () => {
  const module = read('./src/viewFreeArea.js');
  assert.match(module, /\['mt-point-picked', 'mt-face-picked'\]/);
  assert.match(module, /slot\.dataset\.side = onLeft \? 'right' : 'left'/);
  assert.match(module, /if \(!slot\.firstElementChild\) delete slot\.dataset\.side;/, 'the next panel opens where panels always open');
  const source = read('./src/ThreeWireframe.jsx');
  assert.match(source, /const panelClear=attachPanelClear\(\{THREE,container,getCamera:\(\)=>camera,meshes:\(\)=>nativeMeshes,makeRoom:\(room,again\)=>slideModel\(room,again\)\}\)/);
  assert.match(source, /panelClear\.dispose\(\);/);
  assert.match(source, /freeSpan\(box,viewCovers\(container\.closest\('\.three-viewport'\)\)\)/);
  assert.match(read('./src/agentMirror.js'), /freeSpan\(box, viewCovers\(canvas\.closest\('\.three-viewport'\)\)\)/);
  const css = read('./src/styles.css');
  assert.match(css, /\.feature-slot\[data-side="left"\] \{ left: 10px; right: auto;/);
  assert.match(css, /\.feature-slot\[data-side="right"\] \{ left: auto; right: 12px;/);
});

// Hands-on HA-14 (2026-12-08): the preview note is centred in the free part at its own height, not under the Browser
test('HA-14: the preview note sits in the free part of the view', () => {
  const spot = noteSpot(view, [browser, panel], { top: 40, bottom: 62 });
  assert.equal(spot.centre, (260 + 1200) / 2, 'the command panel starts lower: only the Browser counts at the note\'s height');
  assert.equal(spot.maxWidth, 1200 - 260 - 20);
  const high = { ...panel, top: 10 };
  assert.equal(noteSpot(view, [browser, high], { top: 40, bottom: 62 }).centre, (260 + 878) / 2);
  assert.equal(noteSpot(view, [], { top: 40, bottom: 62 }).centre, 600);
  const tint = read('./src/previewTintScene.js');
  assert.match(tint, /const show = \(\) => \{ note\.style\.display = ''; placeNote\(note, container\); \};/);
  assert.doesNotMatch(tint, /note\.style\.display = '';\s*\n\s*\};/, 'every place the note is shown places it');
});
