import test from 'node:test';
import assert from 'node:assert/strict';
import { describeLoad, rememberSolids, rememberedSolids } from './src/loading/loadProgress.js';

test('a known total gives a true fraction and a count', () => {
  const view = describeLoad({ stage: 'build', built: 464, expected: 1856, elapsed: 7.6 });
  assert.equal(view.label, 'Building solids');
  assert.equal(view.detail, '464 of 1,856');
  assert.ok(Math.abs(view.fraction - (0.1 + 0.7 * 0.25)) < 1e-9);
  assert.equal(view.seconds, '8 s');
});

test('an unknown total sweeps but still counts', () => {
  const view = describeLoad({ stage: 'build', built: 52 });
  assert.equal(view.fraction, null);
  assert.equal(view.detail, '52 so far');
  assert.equal(describeLoad({ stage: 'compile' }).fraction, null);
  assert.equal(describeLoad({ stage: 'compile', elapsed: 1 }).seconds, '');
});

test('the download reports megabytes and moves the bar', () => {
  const view = describeLoad({ stage: 'receive', received: 35e6, total: 70e6 });
  assert.equal(view.detail, '35 MB of 70 MB');
  assert.ok(Math.abs(view.fraction - 0.93) < 1e-9);
  assert.equal(describeLoad({ stage: 'nonsense' }).label, 'Starting');
});

test('the solid count is remembered per file and survives missing storage', () => {
  const rows = new Map(), store = { getItem: key => rows.get(key) ?? null, setItem: (key, value) => rows.set(key, value) };
  assert.equal(rememberedSolids('a.mt', store), null);
  rememberSolids('a.mt', 930, store);
  assert.equal(rememberedSolids('a.mt', store), 930);
  rememberSolids('a.mt', 0, store);
  assert.equal(rememberedSolids('a.mt', store), 930);
  assert.equal(rememberedSolids('a.mt', null), null);
  rememberSolids('a.mt', 5, null);
});

test('Cancel has its own corner of the loading card, so the stage names do not move it', async () => {
  const { readFileSync } = await import('node:fs');
  const css = readFileSync(new URL('./src/loading/modelLoading.css', import.meta.url), 'utf8');
  assert.match(css, /\.ml-card \{ position: relative; \}/);
  assert.match(css, /\.ml-card \.build-progress-cancel \{ position: absolute; top: [^;]+; right: /);
});
