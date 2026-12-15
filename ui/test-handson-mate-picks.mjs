// Hands-on pass 2026-12-08, Mate and joint picking (HA-11, HA-12, HA-13, HA-14, HA-17, HA-19, HA-21). The kernel side (HA-15, HA-19, HA-14's
// moves) is tests/test_handson_mate_picks.py.
// Run: node --test test-handson-mate-picks.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { bodyPickRow, frameChanges, mateClickRow, mateStepRank, withoutGuessedMateBodies } from './src/matePicks.js';
import { insertBindings, guessedBindings } from './src/commandMap.js';
import { groupsFor } from './src/panelGroups.js';
import { differenceNote, moveNote, readDifference } from './src/previewDifference.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const REVOLUTE = 'Geometry.Joints.RevoluteJoint', MATE = 'Geometry.Assembly.MateSolid';
const PICK = 'Pick(0.44, 0, 0.05, 0.779, -0.627, 0)', PICK2 = 'Pick(0.1, 0, 0.05, 0, -1, 0)';

// Hands-on HA-12 (2026-12-08): the first click filled only Part, and the same face had to be clicked again for "Face on the part".
test('HA-12: with the Part or Parent row open a face click is that side\'s face pick, which also fills the part', () => {
  assert.equal(bodyPickRow(REVOLUTE, 'solid'), 'fromPoint');
  assert.equal(bodyPickRow(MATE, 'parent'), 'toPoint');
  assert.equal(bodyPickRow('Geometry.Joints.Constrain', 'solid'), 'fromPoint');
  assert.equal(bodyPickRow(REVOLUTE, 'angle'), null);
  assert.equal(bodyPickRow('Geometry.Operations.FilletEdges', 'solid'), null, 'other tools keep their body rows');
  const form = source('ModuleForm.jsx');
  assert.match(form, /row\.name === \(bodyPickRow\(module\.class, active\) \|\| active\) && pointFieldKind\(row\.type\)/, 'the pick target follows the body row');
});

// Hands-on HA-13 (2026-12-08): with the part's face picked and "Face on the part" still open, a click on the box replaced the cup's picks and
// the box became the moving part. Hands-on HA-17: two clicks on the box top did nothing (a click on a body row toggled the body out and back in).
test('HA-13, HA-17: a click goes to the side of the mate it belongs to', () => {
  const picked = { solid: 'cup_1.solid', fromPoint: PICK, fromEntity: '"face"' };
  assert.equal(mateClickRow(REVOLUTE, 'fromPoint', picked, 'box_1.solid'), 'toPoint', 'another part: the parent\'s face');
  assert.equal(mateClickRow(REVOLUTE, 'fromPoint', picked, 'cup_1.solid'), 'fromPoint', 'the part again: its face is moved');
  assert.equal(mateClickRow(REVOLUTE, 'fromPoint', { solid: 'box_1.solid' }, 'cup_1.solid'), 'fromPoint', 'no face picked yet: the click is the part\'s face (and part)');
  assert.equal(mateClickRow(REVOLUTE, 'toPoint', { ...picked, parent: 'box_1.solid', toPoint: PICK2 }, 'cup_1.solid'), 'fromPoint', 'the part is not its own parent');
  assert.equal(mateClickRow(REVOLUTE, 'toPoint', { ...picked, parent: 'box_1.solid', toPoint: PICK2 }, 'box_1.solid'), 'toPoint');
  assert.equal(mateClickRow(REVOLUTE, 'parent', { ...picked, parent: 'box_1.solid' }, 'box_1.solid'), 'toPoint', 'HA-17: the Parent row open, a click re-picks its face');
  assert.equal(mateClickRow(REVOLUTE, 'fromPoint', picked, null), 'fromPoint', 'a click not on a known body stays where it was');
  assert.equal(mateClickRow('Geometry.Operations.FilletEdges', 'at', picked, 'box_1.solid'), null);
  const form = source('ModuleForm.jsx');
  assert.match(form, /const routed = mateClickRow\(module\.class, pickTarget\.name, values, clickedBody\);/);
  assert.match(form, /takePick\(\(routed && \(info\?\.parameters \|\| \[\]\)\.find\(row => row\.name === routed\)\) \|\| pickTarget, event\)/);
});

// Hands-on HA-11 (2026-12-08): Mate opened with Part filled from the box left selected by the last insert (or guessed as the newest body), so the
// first click went to the wrong role.
test('HA-11: a new Mate or joint starts with Part and Parent empty unless the command was opened with them, or one part is selected (GAP-056)', () => {
  const entry = { class: REVOLUTE, inputs: [{ name: 'solid', type: 'Solid', required: true }, { name: 'fromPoint', type: 'Point', required: true },
    { name: 'toPoint', type: 'Point', required: true }, { name: 'parent', type: 'Solid' }] };
  const suggestions = [{ type: 'Solid', text: 'cup_1.solid' }, { type: 'Solid', text: 'box_1.solid' }];
  const opened = insertBindings(entry, suggestions, null, [], {}, {});
  assert.equal(opened.solid, undefined, 'not the newest body');
  const selected = insertBindings(entry, [...suggestions, { type: 'Point', text: 'box_1.origin' }], null, ['box_1'], {}, {});
  assert.equal(selected.solid, 'box_1.solid', 'the part selected is the part to move');
  assert.equal(selected.fromPoint, undefined, 'its face waits for a click, not filled with its origin');
  assert.equal(insertBindings(entry, suggestions, null, ['box_1', 'cup_1'], {}, {}).solid, undefined, 'two parts selected say nothing about which moves');
  assert.equal(opened.parent, undefined);
  assert.deepEqual(guessedBindings(entry, suggestions, null, ['box_1'], {}), {});
  const quick = insertBindings(entry, suggestions, null, [], { solid: 'cup_1.solid', parent: 'box_1.solid', fromPoint: PICK }, {});      // Quick mates' two picks
  assert.equal(quick.solid, 'cup_1.solid');
  assert.equal(quick.parent, 'box_1.solid');
  const union = { class: 'Geometry.Boolean.BooleanUnion', inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }] };
  assert.ok(insertBindings(union, suggestions, null, [], {}, {}).target, 'other tools still start from the model');
  assert.deepEqual(withoutGuessedMateBodies('Geometry.Operations.FilletEdges', { solid: 'a.solid' }), { solid: 'a.solid' });
});

// Hands-on HA-19 (2026-12-08): the Revolute was written with fromPoint = Pick(...) and the class defaults fromNz = 1; toNz = 1 beside it, which
// read as the axis used (the kernel takes the round face's axis from the click).
test('HA-19: a clicked face replaces the typed axis rows: not written on insert, taken out by an edit that clicks', () => {
  const values = { solid: 'cup_1.solid', fromPoint: PICK, fromEntity: '"face"', toPoint: PICK2, toEntity: '"face"' };
  const written = frameChanges(REVOLUTE, { ...values, fromNx: '0', fromNz: '1', toNz: '1', angle: '0 deg' }, values);
  assert.deepEqual(Object.keys(written).filter(port => /N[xyz]$/.test(port)), []);
  assert.equal(written.angle, '0 deg');
  const typed = { fromPoint: 'corner.point', toPoint: PICK2, toEntity: '"face"' };
  assert.deepEqual(Object.keys(frameChanges(MATE, { fromNz: '1', toNz: '1' }, typed)), ['fromNz'], 'a typed point keeps its axis');
  const file = { fromPoint: 'corner.point', fromNz: '1', toNz: '1' };
  assert.deepEqual(frameChanges(REVOLUTE, { fromPoint: PICK, fromEntity: '"face"' }, { ...file, fromPoint: PICK, fromEntity: '"face"' }, false, file),
    { fromPoint: PICK, fromEntity: '"face"', fromNz: null }, 'an edit that clicks the part\'s face takes its typed axis out of the file');
  assert.deepEqual(frameChanges(REVOLUTE, {}, { ...file, fromPoint: PICK, fromEntity: '"face"' }, false, file), {}, 'opening an edit changes nothing by itself');
  assert.match(source('ModuleForm.jsx'), /return frameChanges\(module\.class, withoutUnusedFill\(module\.class, \{ \.\.\.defaults,/);
});

// Hands-on HA-21 (2026-12-08): a Revolute panel had 13 rows, mate rows among them a hinge user does not need.
test('HA-21: a joint panel is part, face, parent, face and its value; the pick options wait folded', () => {
  const rows = ['solid', 'fromPoint', 'toPoint', 'angle', 'angleMin', 'angleMax', 'parent', 'fromEntity', 'toEntity', 'relation', 'flip', 'axisEnds']
    .map(name => ({ name, type: /Point$/.test(name) ? 'Point' : 'String', default: /Point$|solid|parent/.test(name) ? undefined : '"x"', required: /Point$/.test(name) }));
  const groups = groupsFor(REVOLUTE, rows);
  const picks = groups.find(group => group.id === 'mate-options');
  assert.deepEqual(picks.rows.map(row => row.name), ['relation', 'flip', 'axisEnds', 'fromEntity', 'toEntity']);
  assert.equal(picks.optional, false, 'a plain group: opened by its title, nothing cleared');
  assert.ok(groups.some(group => group.id === 'limits'));
  const constrain = groupsFor('Geometry.Joints.Constrain', rows);
  assert.deepEqual(constrain.find(group => group.id === 'constrain-picks').rows.map(row => row.name), ['axisEnds', 'fromEntity', 'toEntity'], 'Constrain keeps Flip in sight');
  const order = ['solid', 'fromPoint', 'toPoint', 'parent'].sort((a, b) => mateStepRank(REVOLUTE, a) - mateStepRank(REVOLUTE, b));
  assert.deepEqual(order, ['solid', 'fromPoint', 'parent', 'toPoint']);
  assert.equal(mateStepRank('Geometry.Operations.FilletEdges', 'solid'), 0);
  assert.match(source('ModuleForm.jsx'), /mateStepRank\(module\.class, a\.row\.name\) - mateStepRank\(module\.class, b\.row\.name\)/);
});

// Hands-on HA-14 (2026-12-08): the Mate preview read "takes away 3,516,251 mm3 - adds 3,516,251 mm3 - 6 new faces".
test('HA-14: a preview that only moves a part says how far it moved and turned', () => {
  assert.equal(moveNote([{ distance: 0.12, angle: Math.PI / 2 }]), 'Preview: the part moves 120 mm and turns 90°');
  assert.equal(moveNote([{ distance: 0.0254, angle: 0 }], 'in'), 'Preview: the part moves 1 in');
  assert.equal(moveNote([{ distance: 0, angle: 51 * Math.PI / 180 }]), 'Preview: the part turns 51°');
  assert.equal(moveNote([{ distance: 0.05, angle: 0 }, { distance: 0.12, angle: 0.1 }]), 'Preview: 2 parts move up to 120 mm and turn up to 5.7°');
  assert.equal(moveNote([{ distance: 0, angle: 0 }]), 'Preview: the part stays where it is');
  assert.equal(moveNote([]), null);
  const reply = readDifference({ exact: true, moves: [{ label: 'body', distance: 0.12, angle: 0 }] });
  assert.equal(differenceNote(reply), 'Preview: the part moves 120 mm');
  assert.match(source('previewTintScene.js'), /exact\.length \|\| difference\.moves\?\.length \? differenceNote/);
});

// Hands-on HA-14 round 3 (2026-12-09): the note did not say which part the mate moves.
test('HA-14: the move note names the part it moves', () => {
  assert.equal(moveNote([{ distance: 0.12, angle: Math.PI / 2, part: 'cup' }]), 'Preview: cup moves 120 mm and turns 90°');
  assert.equal(moveNote([{ distance: 0.05, angle: 0, part: 'cup' }, { distance: 0.12, angle: 0, part: 'lid' }]), 'Preview: 2 parts (cup, lid) move up to 120 mm');
  const reply = readDifference({ exact: true, moves: [{ label: 'solid', part: 'bracket', distance: 0.12, angle: 0 }] });
  assert.equal(differenceNote(reply), 'Preview: bracket moves 120 mm');
});
