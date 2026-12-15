// Named exploded views (gap audit AS-140 to AS-142): which part a body is, where the steps put it, the trails, the drag.
import test from 'node:test';
import assert from 'node:assert/strict';
import { componentsOf, explode, middleOf, movedStep, posesOf, stepFromDrag, stepMatrix, withoutStep, withStep } from './src/explodedViews.js';

const main = { instance_path: 'make_output', source_path: 'User Library/A/Main.mt' };
const body = (id, links, box = [0, 0, 0, 0.01, 0.01, 0.01]) => ({ id, box, chain: [...links.map(([path, file]) => ({ instance_path: `make_output.${path}`, source_path: file })), main] });
const PIN = 'User Library/A/Pin.mt', MATE = 'Standard Library/Geometry/09Assembly/MateSolid.mt', ROW = 'Standard Library/Geometry/09Assembly/ComponentPattern.mt';
const near = (a, b) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-9, `${a} is not ${b}`));

test('a body is the part that was put in, not the mate; a copy has its number', () => {
  const bodies = [body('a', [['pin.body', 'x'], ['pin', PIN], ['pinIn', MATE]]), body('b', [['pin.body', 'x'], ['pin', PIN], ['row', ROW]]), body('c', [['pin.body', 'x'], ['pin', PIN], ['row', ROW]]),
    body('d', [['box', 'Standard Library/Geometry/01Solids/Box.mt']]), body('e', [['pin.body', 'x'], ['pin', PIN], ['group', 'Standard Library/Geometry/09Assembly/Component.mt']])];
  assert.deepEqual(componentsOf(bodies).map(row => row.part), ['pin', 'row#1', 'row#2', 'box', 'group']);
});

const parts = [{ id: 'a', part: 'pin', box: [0, 0, 0, 0.02, 0.02, 0.02] }, { id: 'b', part: 'row#1', box: [0.1, 0, 0, 0.12, 0.02, 0.02] }, { id: 'c', part: 'row#2', box: [0.2, 0, 0, 0.22, 0.02, 0.02] }];

test('steps open one after the other, a pattern name moves every copy', () => {
  const view = { steps: [{ parts: ['pin'], move: [0, 0, 40] }, { parts: ['row', 'pin'], move: [10, 0, 0] }] };
  const open = explode(view, parts).matrices;
  near(open.get('a').map(row => row[3]), [0.01, 0, 0.04]);
  near(open.get('c').map(row => row[3]), [0.01, 0, 0]);
  const half = explode(view, parts, 0.5).matrices;
  near(half.get('a').map(row => row[3]), [0, 0, 0.02]);
  assert.equal(half.has('b'), false);
  assert.equal(posesOf(explode(view, parts, 0).matrices), null);
  assert.equal(explode({ steps: [{ parts: ['row#2'], move: [0, 5, 0] }] }, parts).matrices.size, 1);
});

test('trails are on from the start, follow the corners, and go off for the view or one step', () => {
  const steps = [{ parts: ['pin'], move: [0, 0, 40] }, { parts: ['pin'], move: [30, 0, 0] }];
  const [line, ...more] = explode({ steps }, parts).trails;
  assert.equal(more.length, 0);
  near(line.flat(), [0.01, 0.01, 0.01, 0.01, 0.01, 0.05, 0.04, 0.01, 0.05]);
  assert.deepEqual(explode({ trails: false, steps }, parts).trails, []);
  assert.equal(explode({ steps: [{ ...steps[0], trail: false }, steps[1]] }, parts).trails[0].length, 2);
});

test('a turn is about the middle of the parts where they are then', () => {
  const view = { steps: [{ parts: ['pin'], move: [0, 0, 40] }, { parts: ['pin'], move: [0, 0, 0], turn: 90, axis: [1, 0, 0] }] };
  near(middleOf(parts, explode(view, parts).matrices, ['pin']), [0.01, 0.01, 0.05]);
});

test('a drag is written as the step that does the same', () => {
  const middle = [0.01, 0.01, 0.05], step = { parts: ['pin'], move: [5, 0, -12], turn: 30, axis: [0, 1, 0] };
  const back = stepFromDrag(stepMatrix(step, middle), ['pin'], middle);
  assert.deepEqual(back, step);
  assert.deepEqual(stepFromDrag([[1, 0, 0, 0.0123], [0, 1, 0, 0], [0, 0, 1, 0]], ['pin'], middle), { parts: ['pin'], move: [12.3, 0, 0] });
});

test('the list: add, change, move, take out', () => {
  const view = { name: 'A', steps: [{ parts: ['a'] }, { parts: ['b'] }] }, names = row => row.steps.map(step => step.parts[0]).join('');
  assert.equal(names(withStep(view, null, { parts: ['c'] })), 'abc');
  assert.equal(names(withStep(view, 0, { parts: ['c'] })), 'cb');
  assert.equal(names(movedStep(view, 0, 1)), 'ba');
  assert.equal(movedStep(view, 1, 1), view);
  assert.equal(names(withoutStep(view, 0)), 'b');
});
