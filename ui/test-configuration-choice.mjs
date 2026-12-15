// A size changed on the model in a file with configurations (dimensioning audit 2026-12-13, DM-083)
import assert from 'node:assert/strict';
import test from 'node:test';
import { choiceParams, configurationChoice } from './src/configurationChoice.js';

test('a minus offset into the other part has a Flip beside its warning (DM-125)', async () => {
  const { offsetFlipFix } = await import("./src/jointLimitFix.js");
  const text = 'steps { module Geometry.Joints.RigidJoint seat; seat.offset = -5 mm; seat.flip = true; }', said = 'the part overlaps its parent by 500 mm3 after this mate: the offset is negative. Give it the other sign, or turn Faces against each other (flip) over';
  const fix = offsetFlipFix(said, 'seat', text), { from, to, insert } = fix.edits[0];
  assert.equal(text.slice(0, from) + insert + text.slice(to), text.replace('-5 mm', '5 mm'));
  assert.equal(offsetFlipFix('the part overlaps its parent by 500 mm3 after this mate: check the faces picked', 'seat', text), null);
});
test('the values of the mates are offered as columns, but not one a parameter gives already (DM-136)', async () => {
  const { mateValues } = await import('./src/p6/configTools.js');
  const modules = [{ name: 'hinge', class: 'Geometry.Joints.RevoluteJoint', bindings: { angleMax: '90 deg', angle: 'inputs.open' } }, { name: 'box', class: 'Geometry.Solids.Box', bindings: { offset: '1 mm' } }];
  const inputs = [{ name: 'angle', type: 'Angle', default: '0 deg' }, { name: 'angleMax', type: 'Angle', default: '1000 deg' }, { name: 'offset', type: 'Length', default: '0 m' }, { name: 'axis', type: 'String', default: '"z"' }];
  assert.deepEqual(mateValues(modules, { 'Geometry.Joints.RevoluteJoint': inputs, 'Geometry.Solids.Box': inputs }).map(row => `${row.module}.${row.field} ${row.text}`), ['hinge.angleMax 90 deg', 'hinge.offset 0 m']);
});
test('the choice is there only when the size can differ between configurations', () => {
  const rows = [{ name: 'Small', values: { width: '20 mm' } }, { name: 'Big', values: {} }];
  assert.equal(configurationChoice({ module: 'base', field: 'height' }, rows), null);
  assert.equal(configurationChoice({ parameter: 'width' }, []), null);
  const asked = configurationChoice({ parameter: 'width' }, rows);
  assert.deepEqual(asked.options.map(([id]) => id), ['', 'all', 'c:Small', 'c:Big']);
  assert.equal(asked.note, 'Small keeps its own value.');
  assert.deepEqual(['', 'all', 'c:Small'].map(choiceParams), [{}, { configurations: 'all' }, { configurations: ['Small'], model: false }]);
});

test('a mate written as a sentence has the same Flip, and the same stop (DM-125)', async () => {
  const { limitFix, offsetFlipFix } = await import('./src/jointLimitFix.js');
  const text = 'steps {\n  fix pin.body.bottom on block.seat.top near (10 mm, 5 mm, 15 mm) by -3 mm as m1;\n  hinge a.x on b.y turn 120 deg from 0 deg to 100 deg as flap;\n}';
  const done = fix => { const { from, to, insert } = fix.edits[0]; return text.slice(0, from) + insert + text.slice(to); };
  const said = 'the part overlaps its parent by 236 mm3 after this mate: the offset is negative. Give it the other sign';
  assert.equal(done(offsetFlipFix(said, 'm1', text)), text.replace('by -3 mm', 'by 3 mm'));
  assert.equal(done(limitFix('The joint angle 120 deg is outside its limits 0 to 100 deg', 'flap', text)), text.replace('turn 120 deg', 'turn 100 deg'));
  assert.equal(offsetFlipFix(said, 'flap', text), null);
});
