import assert from 'node:assert/strict';
import test from 'node:test';
import { DEFINED_MARKS, sketchStatesOf } from './src/browserColours.js';

test('each built sketch says how far its rules pin it; the tree marks under (-) and over (+), not fully', () => {
  const states = sketchStatesOf({ program_trace: [
    { instance_path: 'make_output.sketch1', outputs: { plane: { defined: 'under' }, profile: {} } },
    { instance_path: 'make_output.sketch2', outputs: { plane: { defined: 'fully' } } },
    { instance_path: 'make_output.sketch3', outputs: { plane: { defined: 'over' } } },
    { instance_path: 'make_output.plane1', outputs: { plane: { origin: [0, 0, 0] } } },
    { instance_path: 'make_output.extrude1', outputs: { solid: {} } },
  ] });
  assert.deepEqual([...states], [['sketch1', 'under'], ['sketch2', 'fully'], ['sketch3', 'over']]);
  assert.equal(DEFINED_MARKS.under[0], '(-)');
  assert.equal(DEFINED_MARKS.over[0], '(+)');
  assert.equal(DEFINED_MARKS.fully, undefined);
  assert.equal(sketchStatesOf(null).size, 0);
});
