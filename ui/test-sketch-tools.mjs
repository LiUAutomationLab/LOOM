import assert from 'node:assert/strict';
import { addEdge, edgesOf, ellipseFrom, ellipsePoints, measure, mergePoints, readSketch, removeSelected, setEllipse, writeSketch } from './src/sketch/sketchModel.js';
import { constraintClick, constraintFromSelection } from './src/sketch/sketchInput.js';
import { COMMAND_TABS } from './src/commandMap.js';

// ---- Tangent: two clicks, like Parallel and Equal; a line and a circle or arc, or two circles/arcs
const line = { name: 'l1', t: 'line', a: 'p', b: 'q' }, arc = { name: 'k1', t: 'arc' }, circle = { name: 'c1', t: 'circle' }, other = { name: 'l2', t: 'line' };
let step = constraintClick('tangent', null, { point: null, edge: line });
assert.deepEqual(step, { draft: { edge: 'l1', kind: 'line' } });
assert.deepEqual(constraintClick('tangent', step.draft, { point: null, edge: arc }), { apply: { t: 'tangent', refs: ['l1', 'k1'] } });
assert.equal(constraintClick('tangent', step.draft, { point: null, edge: other }), null, 'two lines are not tangent');
assert.equal(constraintClick('tangent', step.draft, { point: null, edge: line }), null, 'the same line twice');
step = constraintClick('tangent', null, { point: null, edge: circle });
assert.deepEqual(constraintClick('tangent', step.draft, { point: null, edge: arc }), { apply: { t: 'tangent', refs: ['c1', 'k1'] } });
assert.equal(constraintClick('tangent', null, { point: 'p', edge: null }), null, 'a point is not an edge');
assert.deepEqual(constraintClick('tangent', step.draft, { point: null, edge: { name: 's1', t: 'spline' } }), { apply: { t: 'tangent', refs: ['c1', 's1'] } }, 'a spline can be touched (SK-058)');
// from the selection
assert.deepEqual(constraintFromSelection('tangent', [], [line, circle]), { t: 'tangent', refs: ['l1', 'c1'] });
assert.equal(constraintFromSelection('tangent', [], [line, other]), null);
assert.equal(constraintFromSelection('tangent', ['p'], [line, circle]), null);

// ---- the ribbon: both tools on the Sketch tab, with icons
const sketchTab = COMMAND_TABS.find(tab => tab.id === 'sketch');
const all = sketchTab.panels.flatMap(panel => panel.commands);
for (const [action, icon] of [['sketch:tangent', 'Tangent'], ['sketch:ellipse', 'Egg']]) {
  const command = all.find(row => row.action === action);
  assert.ok(command, `${action} is on the Sketch tab`);
  assert.equal(command.icon, icon);
  assert.ok(command.sketching && command.tip);
}

// ---- Ellipse: centre, end of the long axis, then the width across it
const shape = ellipseFrom([0, 0], [0.03, 0.03], [0, 0.01]);
assert.ok(Math.abs(shape.rx - Math.hypot(0.03, 0.03)) < 1e-12);
assert.ok(Math.abs(shape.ry - 0.01 / Math.SQRT2) < 1e-12, 'the width is the distance from the long axis');
assert.equal(shape.turn, 45);
assert.equal(ellipseFrom([0, 0], [0, 0], [1, 1]), null);
assert.equal(ellipseFrom([0, 0], [0.02, 0], [0.01, 0]), null, 'a third click on the axis gives no width');

let [model, name] = addEdge(readSketch(['point c 10mm 20mm']), 'ellipse', { c: 'c', rx: 0.02, ry: 0.005, turn: 30 });
assert.equal(name, 'el1');
assert.deepEqual(writeSketch(model), ['point c 10mm 20mm', 'ellipse el1 c 20mm 5mm 30']);
assert.deepEqual(writeSketch(readSketch(writeSketch(model))), writeSketch(model));
assert.ok(edgesOf(model).some(edge => edge.name === 'el1'), 'an ellipse is an edge: drawn, picked and selected like a circle');
const outline = ellipsePoints(model, edgesOf(model)[0]);
assert.ok(Math.abs(outline[0][0] - (0.01 + 0.02 * Math.cos(Math.PI / 6))) < 1e-12 && Math.abs(outline[0][1] - (0.02 + 0.02 * Math.sin(Math.PI / 6))) < 1e-12);
assert.deepEqual(measure(model, edgesOf(model)[0]), { major: 0.02, minor: 0.005, turn: 30, centre: [0.01, 0.02] });
assert.deepEqual(writeSketch(setEllipse(model, 'el1', { ry: 0.007 })).slice(-1), ['ellipse el1 c 20mm 7mm 30']);
assert.deepEqual(writeSketch(removeSelected(model, new Set(['p:c']))), [], 'deleting the centre takes the ellipse');
assert.deepEqual(writeSketch(removeSelected(model, new Set(['e:el1']))), [], 'and the ellipse takes the centre');
assert.deepEqual(writeSketch(mergePoints(readSketch(['point c 10mm 20mm', 'point d 10mm 20mm', 'ellipse e d 20mm 10mm']), 'c', 'd')), ['point c 10mm 20mm', 'ellipse e c 20mm 10mm']);
// an ellipse whose sizes follow the dimensions list stays as typed (the solver draws it)
assert.equal(readSketch(['ellipse e O #0 #1']).items[0].t, 'raw');
console.log('sketch tools: ok');
