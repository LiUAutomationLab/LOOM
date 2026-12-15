// Gap audit TR-043 (2026-12-14): a drawing of the model as it stood after one step.
import test from 'node:test';
import assert from 'node:assert/strict';
import { stageItems, stageRequest } from './src/drawingStage.js';

test('a built feature of a saved file offers a drawing at that step', () => {
  assert.deepEqual(stageItems({ name: 'weld1' }, 'User Library/A/B.mt').map(item => item.id), ['drawStage']);
  assert.deepEqual(stageItems({ name: 'weld1', suppressed: true }, 'User Library/A/B.mt'), []);
  assert.deepEqual(stageItems({ name: 'weld1' }, ''), []);
  assert.deepEqual(stageRequest('User Library/A/B.mt', 'weld1'), { subject_path: 'User Library/A/B.mt', after: 'weld1' });
});
