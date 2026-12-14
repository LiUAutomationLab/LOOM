// The helper's "Do it with me" checklist (ui/src/help/guide.js): what ticks a step off.
import test from 'node:test';
import assert from 'node:assert/strict';
import { current, onEvent, startGuide, toggle } from './src/help/guide.js';

const shell = startGuide({ title: 'Do it with me: Shell', steps: [
  { text: 'Press Shell (Design > Solid > Modify > Shell (key S))', done_when: { event: 'mt-ribbon-run', label: 'Shell' } },
  { text: 'Click the solid' }, { text: 'Click the faces to remove as openings' }, { text: 'Type the wall thickness' },
  { text: 'Press OK to add it', done_when: { event: 'mt-feature-added' } }] });

test('pressing the button ticks the first step, and another button does not', () => {
  assert.equal(current(shell), 0);
  assert.equal(onEvent(shell, 'mt-ribbon-run', { label: 'Fillet' }), shell);
  const pressed = onEvent(shell, 'mt-ribbon-run', { label: 'Shell' });
  assert.deepEqual(pressed.done, [true, false, false, false, false]);
  assert.equal(current(pressed), 1);
});

test('the feature being added finishes the list: every step before it was done', () => {
  const added = onEvent(onEvent(shell, 'mt-ribbon-run', { label: 'Shell' }), 'mt-feature-added');
  assert.equal(added.finished, true);
  assert.equal(current(added), -1);
});

test('a step can be ticked and unticked by hand, and the last tick finishes it', () => {
  let state = toggle(shell, 1);
  assert.equal(state.done[1], true);
  state = toggle(state, 1);
  assert.equal(state.done[1], false);
  for (const index of [0, 1, 2, 3, 4]) state = toggle(state, index);
  assert.equal(state.finished, true);
  assert.equal(toggle(state, 9), state);
});
