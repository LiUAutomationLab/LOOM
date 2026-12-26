// Buckling: what the panel says, and that the button says what it cannot do.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bucklingOverlay, bucklingVerdict, firstText } from './src/simulation/bucklingModel.js';

const run = { factor: 2.3, yield_factor: 5, first: 'buckling', far: 1000 };

test('the headline: a factor of 1 or less is a failure, and so is yielding under this load', () => {
  assert.deepEqual(bucklingVerdict(run), { tone: 'close', text: 'Folds at 2.30 x this load.' });
  assert.deepEqual(bucklingVerdict({ ...run, factor: 1 }), { tone: 'bad', text: 'Fails: folds at 1.00 x this load.' });
  assert.equal(bucklingVerdict({ ...run, yield_factor: 0.8 }).tone, 'bad');
  assert.match(bucklingVerdict({ ...run, factor: null }).text, /No buckling found below 1000 x/);
});

test('what comes first, and that it is not known without a yield strength', () => {
  assert.match(firstText(run), /^Buckling comes first/);
  assert.match(firstText({ ...run, yield_factor: 1.5, first: 'yielding' }), /^Yielding comes first/);
  assert.match(firstText({ ...run, yield_factor: 1.5, first: 'unsure' }), /^Not certain/);
  assert.match(firstText({ ...run, yield_factor: null, first: '' }), /no yield strength/);
});

test('the view shows the shape asked for', () => {
  const answer = { summary: {}, surface: ['s'], shapes: [['a'], ['b']] }, before = () => ({ markers: [] });
  assert.deepEqual(['stress', '0', '1'].map(show => bucklingOverlay(answer, show, before).meshes[0]), ['a', 'a', 'b']);
  assert.deepEqual(bucklingOverlay({ ...answer, shapes: [] }, '0', before).meshes, ['s']);
});

test('the button and the panel say that real parts fold below the ideal load', () => {
  const line = readFileSync('src/commandMap.js', 'utf8').split('\n').find(row => row.includes("'buckling:check'"));
  assert.match(line, /One solid part, no contact\. Real parts fold below this ideal load/);
  assert.match(readFileSync('src/simulation/BucklingResult.jsx', 'utf8'), /Real parts fold below this load, because of small imperfections/);
});
