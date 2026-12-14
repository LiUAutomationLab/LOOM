// Planes from the build (ui/src/planeFrames.js), Merge result on by default (PF-003), Mirror body keeps the original (PF-009) and Normal To (PF-019).
// Run: node --test test-plane-frames.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { sketchPlaneOf, planeMeetsBox, normalToSide } from './src/planeFrames.js';
import { insertBindings, joinBindings, guessedBindings, prefillBindings } from './src/commandMap.js';
import { SHORTCUTS } from './src/shortcuts.js';
import { allCommands } from './src/commandRegistry.js';

const TRACE = [
  { instance_path: 'make_output.base', outputs: { solid: {} } },
  { instance_path: 'make_output.sketch_1', outputs: { plane: { origin: [0, 0, 0.01], normal: [0, 0, 1], defined: 'fully' } } },   // on the top face of the base
  { instance_path: 'make_output.sketch_2', outputs: { plane: { origin: [0, 0, 0.5], normal: [0, 0, 1], defined: 'under' } } },    // high above it
];
const BOX = [-0.02, -0.02, 0, 0.02, 0.02, 0.01];   // the base, 40 x 40 x 10 mm

test('a sketch plane read from the trace, and whether a plane meets a box', () => {
  assert.deepEqual(sketchPlaneOf(TRACE, 'sketch_1'), { origin: [0, 0, 0.01], normal: [0, 0, 1] });
  assert.equal(sketchPlaneOf(TRACE, 'base'), null);
  assert.equal(sketchPlaneOf(null, 'sketch_1'), null);
  assert.equal(planeMeetsBox({ origin: [0, 0, 0.01], normal: [0, 0, 1] }, BOX), true);    // on its top face
  assert.equal(planeMeetsBox({ origin: [0, 0, 0.005], normal: [0, 0, 2] }, BOX), true);   // through it
  assert.equal(planeMeetsBox({ origin: [0, 0, 0.5], normal: [0, 0, 1] }, BOX), false);
  assert.equal(planeMeetsBox({ origin: [0.02, 0, 0], normal: [1, 0, 0] }, BOX), true);    // on its side face
  assert.equal(planeMeetsBox({ origin: [0, 0, 0] , normal: [0, 0, 1] }, null), false);
});

// Audit PF-003 (2026-12-08)
const EXTRUDE = { class: 'Geometry.Solids.ExtrudeClosedProfile', inputs: [
  { name: 'profile', type: 'ClosedProfile', required: true }, { name: 'plane', type: 'Plane', required: true }, { name: 'distance', type: 'Length' },
  { name: 'operation', type: 'String', domain: { options: ['new', 'join', 'cut', 'intersect'] } }, { name: 'targets', type: 'List<Solid>' }] };
const ONE = [{ text: 'base.solid', type: 'Solid' }, { text: 'sketch_1.profile', type: 'ClosedProfile' }, { text: 'sketch_1.plane', type: 'Plane' }];
const SCENE = { trace: TRACE, box: BOX };

test('PF-003: Merge result is ticked when the model has one body and the profile sketch meets it', () => {
  const values = insertBindings(EXTRUDE, ONE, null, [], {}, SCENE);
  assert.equal(values.operation, '"join"');
  assert.equal(values.targets, '[base.solid]');
  assert.equal(values.profile, 'sketch_1.profile');
  globalThis.window = { mtGuideTrace: TRACE, mtModelBox: BOX };   // the 3D view on screen, as the panel reads it
  try {
    assert.equal(insertBindings(EXTRUDE, ONE).operation, '"join"');
    assert.equal(guessedBindings(EXTRUDE, ONE).targets, '[base.solid]');   // the body joined is marked "filled in for you: check it", as every guess is
  } finally { delete globalThis.window; }
  assert.equal(joinBindings(EXTRUDE, { profile: 'sketch_2.profile' }, ONE, SCENE).operation, undefined);   // a sketch away from the body: a new body
  const two = [...ONE, { text: 'lid.solid', type: 'Solid' }];
  assert.deepEqual(joinBindings(EXTRUDE, { profile: 'sketch_1.profile' }, two, SCENE), {});                // two bodies: which to join is not plain
  const used = [{ text: 'base.solid', type: 'Solid', consumed: true }, { text: 'shell.solid', type: 'Solid' }];
  assert.deepEqual(joinBindings(EXTRUDE, { profile: 'sketch_1.profile' }, used, SCENE), { operation: '"join"', targets: '[shell.solid]' });   // a used body does not count
  assert.deepEqual(joinBindings(EXTRUDE, { profile: 'sketch_1.profile' }, ONE, {}), {});                  // nothing known of the scene: a new body, as before
  assert.deepEqual(joinBindings(EXTRUDE, { profile: 'sketch_1.profile' }, [], SCENE), {});                // no body yet
  assert.deepEqual(joinBindings(EXTRUDE, { profile: 'sketch_1.profile', operation: '"cut"' }, ONE, SCENE), {});   // an operation already chosen stays
  assert.equal(insertBindings(EXTRUDE, ONE, null, [], { operation: '"new"' }, SCENE).operation, '"new"');  // carried over from another Kind: kept
  const box = { class: 'Geometry.Solids.Box', inputs: [{ name: 'operation', type: 'String' }, { name: 'targets', type: 'List<Solid>' }] };
  assert.deepEqual(joinBindings(box, {}, ONE, SCENE), {});                                                 // no profile, nothing to say it touches
  assert.equal(prefillBindings(EXTRUDE, ONE).operation, undefined);                                        // the class default ("new") is not touched
  const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt', import.meta.url), 'utf8');
  assert.match(mt, /parameter String operation domain \["new", "join", "cut", "intersect"\] default "new";/);
});

// Audit PF-009 (2026-12-08)
test('PF-009: Mirror body keeps the original (the panel writes keepOriginal true; the class default stays false)', () => {
  const mirror = { class: 'Geometry.Operations.MirrorSolid', inputs: [{ name: 'solid', type: 'Solid', required: true }, { name: 'plane', type: 'Plane' }, { name: 'keepOriginal', type: 'Boolean' }] };
  const values = insertBindings(mirror, ONE, null, [], {}, SCENE);
  assert.equal(values.keepOriginal, 'true');
  assert.equal(values.solid, 'base.solid');
  assert.equal(guessedBindings(mirror, ONE).keepOriginal, undefined);   // a set choice, not a guess from the model
  assert.equal(insertBindings(mirror, ONE, null, [], { keepOriginal: 'false' }, SCENE).keepOriginal, 'false');
  const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/07Operations/MirrorSolid.mt', import.meta.url), 'utf8');
  assert.match(mt, /parameter Boolean keepOriginal default false;/);
});

// Audit PF-019 (2026-12-08)
test('PF-019: Normal To looks at a face from its front, at a sketch from the camera side, and turns round when pressed again', () => {
  assert.equal(normalToSide([0.6, 0, 0.8], [0, 0, 1], true), 1);
  assert.equal(normalToSide([0.6, 0, -0.8], [0, 0, 1], true), 1);    // a face seen from behind: looked at from its front
  assert.equal(normalToSide([0.6, 0, -0.8], [0, 0, 1], false), -1);  // a sketch plane: from the side the camera is on
  assert.equal(normalToSide([0, 0, 1], [0, 0, 1], true), -1);        // already straight on: again turns to the back
  assert.equal(normalToSide([0, 0, -1], [0, 0, 2], false), 1);
});

test('PF-019: Normal To has Ctrl+8 (and 8), a ribbon button, and the Browser answers for a sketch or plane', () => {
  const row = SHORTCUTS.find(item => item.action === 'view:normal-to');
  assert.equal(row.keys, 'Ctrl+8');
  assert.deepEqual(row.also, ['8']);
  const command = allCommands([]).find(item => item.id === 'view:normal-to');
  assert.deepEqual(command.defaults, ['Ctrl+8', '8']);
  const clash = allCommands([]).filter(item => item.id !== 'view:normal-to' && item.defaults.some(key => ['Ctrl+8', '8'].includes(key)));
  assert.deepEqual(clash, []);
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /else if\(action==='view:normal-to'\)/);
  assert.match(view, /window\.dispatchEvent\(new CustomEvent\('mt-normal-to'\)\)/);
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');
  assert.match(tree, /window\.addEventListener\('mt-normal-to', ask\)/);
  const ribbon = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  assert.match(ribbon, /label: 'Normal To', icon: 'Target', action: 'view:normal-to'/);
});
