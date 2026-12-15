// Hand-built assembly, 13 December 2026: the 3D view, its bars and its picks (GAP-024, 027, 042, 044, 046, 047, 055, 071, 079, 080, 084, 102, 105).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { roomForParts } from './src/viewFreeArea.js';
import { AXIS_NEAR_RIM_PX, EDGE_NEAR_FACE_PX, missedPick } from './src/featurePicking.js';
import { pickOnlyFor, pickSortFor } from './src/moduleCommands.js';
import { emptyFile } from './src/emptyFile.js';
import { errorLine, explainError } from './src/kernelErrors.js';
import { turnOf } from './src/sketch/sketchModel.js';
import { liveReadout } from './src/sketch/sketchTyped.js';
import { patternFields } from './src/sketch/sketchPatternFields.js';
import { fixedLines } from './src/fixedHint.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('GAP-024: a line drawn to the right reads 0 degrees, not 360', () => {
  const drawn = to => liveReadout('line', {}, { start: { at: [0, 0] } }, to, { units: 'mm', decimals: 2 });
  assert.match(drawn([0.04, -1e-12]), / 0°$/);
  assert.match(drawn([0.04, -0.00001]), / 0°$/, 'a hair below level, rounded for the label');
  assert.match(drawn([0, -0.04]), / 270°$/);
  assert.equal(turnOf(1, -1e-12), 0); assert.equal(turnOf(1, -1e-12, 180), 0); assert.equal(turnOf(0, 1), 90);
  assert.equal(patternFields('3, 20, -0.0000000001').angle, 0);
});

test('GAP-027: a value of the wrong sort is said in plain words, without the file', () => {
  const said = explainError('User Library/ShaftStand/Shaft.mt:75: Integer cannot bind to List<Solid> input');
  assert.equal(said.cause, 'This row takes bodies, but it was given a whole number.');
  assert.match(said.fix, /Click the body in the 3D view/);
  assert.match(explainError('a.mt:3: Length cannot bind to Angle input angle').cause, /^This row \(angle\) takes an angle, but it was given a length\.$/);
  assert.match(explainError('a.mt:3: Length cannot bind to Plane input plane').fix, /Click it/);
  for (const text of ['x.mt:1: Solid cannot bind to Geometry.Frames.Frame input at']) assert.doesNotMatch(explainError(text).cause, /\.mt|bind|List</);
});

test('GAP-042: an empty file shows the grid; a failed or hidden one does not count as empty', () => {
  const open = { drawn: false, loading: false, evaluated: {}, modules: [], hidden: false, failed: false };
  assert.equal(emptyFile(open), true);
  for (const change of [{ drawn: true }, { loading: true }, { evaluated: null }, { modules: undefined }, { modules: [{}] }, { hidden: true }, { failed: true }]) assert.equal(emptyFile({ ...open, ...change }), false, JSON.stringify(change));
});

const view = { left: 0, top: 0, right: 1200, bottom: 800 }, browser = { left: 10, top: 10, right: 250, bottom: 790 }, panel = { left: 888, top: 164, right: 1188, bottom: 400 };
test('GAP-055: a panel opened over a part slides the model into the free part of the view', () => {
  const parts = [{ left: 300, top: 300, right: 500, bottom: 500 }, { left: 900, top: 450, right: 1100, bottom: 650 }];
  const room = roomForParts(view, [browser, panel], panel, parts);
  assert.ok(room.scale > 1 && room.shift < 0);
  const at = x => 600 + (x - 600) / room.scale + room.shift;
  assert.ok(at(300) >= 260 && at(1100) <= 878, `${at(300)} .. ${at(1100)} lies between the Browser and the panel`);
  assert.equal(roomForParts(view, [browser, panel], panel, [parts[0], { left: 520, top: 300, right: 700, bottom: 500 }]), null, 'nothing covered: the view stays');
  assert.equal(roomForParts(view, [browser, panel], panel, [{ left: 300, top: 450, right: 950, bottom: 650 }]), null, 'the only body, hardly covered');
  assert.ok(roomForParts(view, [browser, panel], panel, [parts[1]]).shift < 0, 'the only body, under the panel');
  assert.equal(roomForParts(view, [browser, panel], panel, [parts[0], { left: 900, top: 100, right: 2400, bottom: 900 }]), null, 'zoomed in on a detail: the view stays');
  assert.equal(roomForParts(view, [browser, panel], null, parts), null);
  const small = { left: 0, top: 0, right: 860, bottom: 570 }, beside = { left: 252, top: 10, right: 552, bottom: 560 };      // a 1200 px window with the Chat open
  const tight = roomForParts(small, [browser, beside], beside, [{ left: 390, top: 250, right: 615, bottom: 360 }, { left: 592, top: 320, right: 683, bottom: 400 }]);
  const put = x => 430 + (x - 430) / tight.scale + tight.shift;
  assert.ok(put(390) >= 560 && put(683) <= 860, `${put(390)} .. ${put(683)}`);
  assert.equal(roomForParts({ ...small, right: 700 }, [browser, beside], beside, [{ left: 390, top: 250, right: 615, bottom: 360 }, { left: 592, top: 320, right: 683, bottom: 400 }]), null, 'no room at all');
});

test('GAP-079, GAP-105: an axis row refuses a flat face, and a click that names nothing is answered', () => {
  for (const name of ['Geometry.Solids.Cylinder', 'Geometry.Operations.RotateSolid', 'Geometry.Joints.ScrewJoint']) assert.equal(pickSortFor(name, 'axisAt'), 'axis');
  assert.equal(pickSortFor('Geometry.Joints.CamFollower', 'followerAt'), 'axis');
  // HA-004: the hole of a screw is a rim or a round face, not an edge of the plate
  for (const [name, port] of [['FastenerPart', 'axisAt'], ['IsoFastenerStack', 'axisAt'], ['IsoScrew', 'axisAt'], ['FastenerInHole', 'at'], ['FastenersInHoles', 'holeAt']]) assert.equal(pickSortFor(`Geometry.Hardware.${name}`, port), 'round');
  assert.match(missedPick('round'), /rim or the wall of a hole/);
  assert.equal(pickOnlyFor('Geometry.Hardware.FastenerPart', 'axisAt'), null, 'a face or an edge, still');
  assert.equal(pickSortFor('Geometry.Operations.FilletEdges', 'at'), 'edge');
  assert.ok(AXIS_NEAR_RIM_PX > EDGE_NEAR_FACE_PX);
  assert.equal(missedPick('edge', true), 'No edge here: click nearer to one, or choose Faces');
  assert.match(missedPick('axis'), /hole rim, a round face or a straight edge/);
  const scene = read('./src/ThreeWireframe.jsx'), form = read('./src/ModuleForm.jsx');
  assert.match(scene, /if \(!found\) sayMissed\(event\);/);
  assert.match(form, /addEventListener\('mt-pick-missed', onMissed\)/);
  assert.match(scene, /rimsOnly = true;/);      // beside a rim the rim is taken before a straight edge
  const wrong = errorLine('Preview failed: User Library/Asm/Main.mt:11: Standard Library/Geometry/15Hardware/IsoScrew.mt:20: The axis pick names no straight edge, circular edge or round face: That face is not round: pick a cylinder, cone, torus or sphere face');
  assert.equal(wrong.text, 'Preview failed. The click is not on a hole or another round face. Click the rim or the wall of the hole, or a round face. The 3D view still shows the last preview that worked.');
  const other = errorLine('User Library/Asm/My part.mt:11: An M10 screw does not go through a 9 mm hole\nBuild error in joint (IsoScrew) at User Library/Asm/Main.mt:11');
  assert.equal(other.text, 'An M10 screw does not go through a 9 mm hole.');
  assert.match(other.raw, /Main\.mt:11/);
  assert.match(form, /Alt \+ click takes the one behind/);      // GAP-080
});

test('GAP-071: the part that is fixed says so at its own line', () => {
  const text = 'MT A {\n  descriptor { role Assembly; fixed ["plate1"]; }\n  steps {\n    module Demo.Plate plate1;\n    module Demo.Pin pin1;\n  }\n}\n';
  const from = text.indexOf('module Demo.Plate'), index = { instances: new Map([['plate1', { name: 'plate1', from, to: from + 10 }], ['pin1', { name: 'pin1', from: text.indexOf('module Demo.Pin'), to: text.indexOf('module Demo.Pin') + 5 }]]) };
  const [line, ...more] = fixedLines(text, index);
  assert.equal(more.length, 0); assert.equal(text.slice(0, line.at).split('\n').pop().trim(), 'module Demo.Plate plate1;');
  assert.deepEqual(fixedLines(text.replace('fixed ["plate1"]; ', ''), index), []);
});

test('GAP-044: Insert design opens the library with every + on, and a press that puts the library away keeps its click', () => {
  const app = read('./src/App.jsx'), library = read('./src/LibraryPanel.jsx');
  assert.match(app, /action === 'app:library-open'\) \{ libraryLeave\.current = false; setPinned\(true\)/);
  assert.match(app, /addEventListener\('pointerup', put, \{ once: true, capture: true \}\)/);
  assert.match(library, /inserting \? ' inserting' : ''/);
  assert.match(read('./src/viewBars.css'), /\.library-panel\.inserting \.library-leaf \.insert-button \{ opacity: 1;/);
});

test('GAP-023, GAP-046, GAP-102: the bars keep to the view, one set of each in a sketch', () => {
  const css = read('./src/viewBars.css');
  assert.match(css, /:has\(\.sketch-editor\) :is\(\.three-bottom-toolbar, \.history-timeline\) \{ display: none; \}/);
  assert.match(css, /:has\(\.ribbon-end-button\.main\) \.sk-corner \{ display: none; \}/);
  assert.match(css, /\.ribbon-panels > \.ribbon-end \{ position: sticky;/);
  assert.match(css, /> \.selection-bar \{ --beside:/);
});
