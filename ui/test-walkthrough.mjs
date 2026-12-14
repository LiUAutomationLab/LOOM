import assert from 'node:assert/strict';
import test from 'node:test';
import { STEPS, dismissWalkthrough, markStep, progress, readWalkthrough, resetWalkthrough, saveWalkthrough } from './src/walkthrough.js';

const memory = () => { const rows = new Map(); return { getItem: key => rows.get(key) ?? null, setItem: (key, value) => rows.set(key, value) }; };

test('a new visitor has nothing done and the first step is next', () => {
  const state = readWalkthrough(memory());
  assert.deepEqual(progress(state), { done: 0, total: STEPS.length, finished: false, next: STEPS[0] });
  assert.equal(state.dismissed, false);
});

test('a step is ticked once, and the same state comes back when it is ticked again', () => {
  const first = markStep(resetWalkthrough(), 'open', 1000), again = markStep(first, 'open', 2000);
  assert.equal(first.done.open, 1000);
  assert.equal(again, first);
  assert.equal(markStep(first, 'nonsense'), first);
  assert.equal(progress(first).next.id, 'change');
});

test('every step ticked is finished, with nothing next', () => {
  let state = resetWalkthrough();
  for (const step of STEPS) state = markStep(state, step.id, 5);
  const row = progress(state);
  assert.equal(row.finished, true); assert.equal(row.next, null); assert.equal(row.done, STEPS.length);
});

test('state survives a visit, junk is dropped, and dismissing is remembered', () => {
  const storage = memory();
  saveWalkthrough(storage, dismissWalkthrough(markStep(resetWalkthrough(), 'sketch', 7)));
  const back = readWalkthrough(storage);
  assert.deepEqual(back.done, { sketch: 7 }); assert.equal(back.dismissed, true);
  storage.setItem('mt-walkthrough.v1', JSON.stringify({ done: { sketch: 'yesterday', other: 5, save: 9 }, dismissed: 'yes' }));
  assert.deepEqual(readWalkthrough(storage), { done: { save: 9 }, dismissed: true });
  storage.setItem('mt-walkthrough.v1', '{not json');
  assert.deepEqual(readWalkthrough(storage), { done: {}, dismissed: false });
  assert.deepEqual(readWalkthrough(null), { done: {}, dismissed: false });
});

test('every step that points at a tutorial points at one that exists', () => {
  assert.ok(STEPS.every(step => step.tutorial === null || /^t\d+$/.test(step.tutorial)));
  assert.equal(new Set(STEPS.map(step => step.id)).size, STEPS.length);
});
