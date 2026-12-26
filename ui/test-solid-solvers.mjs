// Solid stress: the two solvers in the panel's list, and what is said when the peak stress of a fitted run has not settled.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SOLVERS, changeText, solidCaseFromPicks } from './src/simulation/frameCheckModel.js';

test('Quick comes first, Fitted second, and the panel sends the choice', () => {
  assert.deepEqual(SOLVERS.map(([value]) => value), ['quick', 'fitted']);
  const panel = readFileSync('src/simulation/FrameCheck.jsx', 'utf8');
  assert.match(panel, /\.\.\.\(special \? \{\} : \{ solver \}\)/);
  assert.match(panel, /summary\.solver_name \|\| 'Quick \(cubes\)'/);      // a run from before the choice was made by the cubes
});

test('a peak that still moves, or sits at a support, is said', () => {
  assert.match(changeText({ peak_change: 0.135 }), /changed by 14 %/);
  assert.match(changeText({ peak_change: 0.01, peak_at_support: true }), /at a support/);
});

test('a Quick result says where its peak is rough', () => assert.match(readFileSync('src/simulation/FrameCheck.jsx', 'utf8'), /summary\.caution && /));

test('the case does not depend on the solver', () => {
  assert.deepEqual(Object.keys(solidCaseFromPicks([{ kind: 'support', at: [0, 0, 0] }], false)), ['supports', 'loads', 'gravity']);
});
