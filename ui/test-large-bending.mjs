// Bending and yielding: the headline, the curve, and that the button says what it cannot do.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { largeLegend, largeOverlay, largeVerdict, loadCurve } from './src/simulation/largeBendingModel.js';

const done = { complete: true, yields: true, reached: 1, first_yield: 0.62, yielded_share: 0.034 };

test('the headline says what happened, and that a run stopped short', () => {
  assert.match(largeVerdict(done).text, /^Yields from 62 % of the load\. About 3\.4 % of the part/);
  assert.match(largeVerdict({ ...done, first_yield: null }).text, /goes back to its shape/);
  assert.match(largeVerdict({ ...done, yields: false }).text, /yielding is not looked at/);
  assert.match(largeVerdict({ ...done, complete: false, reached: 0.873 }).text, /Stopped at 87\.3 % of the load/);
});

test('the curve goes up with the load and comes back from where it was', () => {
  const rows = [{ share: 0, movement_m: 0 }, { share: 1, movement_m: 0.02 }, { share: 0, movement_m: 0.01, coming_off: true }];
  const curve = loadCurve(rows, 116, 116);
  assert.equal(curve.on, '8.0,108.0 108.0,8.0');
  assert.equal(curve.off, '108.0,8.0 58.0,108.0');
  assert.equal(loadCurve([], 100, 100), null);
});

test('the view shows the shape asked for, coloured in its own unit', () => {
  const answer = { summary: {}, deformed: ['d'], yielded: ['y'], left: ['l'], max_legend_mpa: 250, max_legend_strain: 2 };
  const before = () => ({ markers: [] });
  assert.deepEqual(['stress', 'yielded', 'left'].map(show => largeOverlay(answer, show, before).meshes[0]), ['d', 'y', 'l']);
  assert.deepEqual([largeLegend(answer, 'stress').unit, largeLegend(answer, 'yielded').max], ['MPa', 2]);
});

test('the button says its limits, and a study can be saved', () => {
  const line = readFileSync('src/commandMap.js', 'utf8').split('\n').find(row => row.includes("'large:check'"));
  assert.match(line, /One solid part, no contact\. With only a yield strength known, the metal does not harden/);
  assert.match(readFileSync('src/simulation/FrameCheck.jsx', 'utf8'), /workspace=\{special \? kind : solid/);
});
