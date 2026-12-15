// Move and Rotate by handles (audit SK-049).
import assert from 'node:assert/strict';
import test from 'node:test';
import { pointAt, readSketch } from './src/sketch/sketchModel.js';
import { applyMove, askMove, dragStep, dragged, moveCentre } from './src/sketch/sketchMoveHandles.js';

const start = readSketch(['point a 0 0', 'point b 20mm 0', 'line l a b', 'point c 50mm 0']), chosen = new Set(['e:l']);
const at = (model, name) => { const p = pointAt(model, name); return [p.u, p.v].map(x => Number((x * 1000).toFixed(6))); };
test('a drag goes in round steps: across, up, both, or a turn in whole degrees', () => {
  assert.deepEqual([2000, 4000, 900].map(dragStep).map(x => Number(x.toPrecision(3))), [0.002, 0.001, 0.005]);
  assert.deepEqual(dragged('u', [0, 0], [0, 0], [0.0131, 0.02], 4000), { du: 0.013, dv: 0 });
  assert.deepEqual(dragged('uv', [0, 0], [0, 0], [0.0131, 0.0202], 4000), { du: 0.013, dv: 0.02 });
  assert.deepEqual(dragged('turn', [0.01, 0], [0.02, 0], [0.01, 0.01], 4000), { turn: 90 });
  assert.deepEqual(dragged('turn', [0, 0], [-1, 0.01], [-1, -0.01], 4000), { turn: 1 });      // past 180 degrees it goes on
});
test('the selection moves and turns about its middle, the rest stays', () => {
  const centre = moveCentre(start, chosen);
  assert.deepEqual(centre, [0.01, 0]);
  const turned = applyMove(start, chosen, centre, { turn: 90 });
  assert.deepEqual([at(turned, 'a'), at(turned, 'b'), at(turned, 'c')], [[10, -10], [10, 10], [50, 0]]);
  const typed = askMove(chosen, centre, [{ name: 'step', type: 'Length', default: '7 mm' }]);
  assert.deepEqual(at(typed.finish(start, { du: '-5', dv: 'inputs.step', turn: '0' }), 'a'), [-5, 7]);
  assert.equal(typed.finish(start, { du: '0 mm', dv: '0 mm', turn: '0' }), start);
  assert.match(typed.finish(start, { du: 'x', dv: '0', turn: '0' }).error, /two lengths/);
});
