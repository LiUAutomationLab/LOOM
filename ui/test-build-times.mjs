import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { readTimes, slowest, summary, timeShort, timeWords } from './src/buildTimes.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

test('each step says its time, and a reused one says so with the time it once took', () => {
  const first = readTimes('a.mt', { module_timings: { box: 12, union: 1840, p: 0.1 } });
  assert.equal(summary(first), 'Built in 1.9 s');
  assert.deepEqual(slowest(first).map(row => row.name), ['union', 'box']);
  assert.equal(timeWords(first.rows[0]), 'built in 1.8 s');
  const again = readTimes('a.mt', { module_timings: { box: 14, union: 0.4, p: 0.1 }, module_reused: { union: 1840, p: null } });
  const union = again.rows.find(row => row.name === 'union');
  assert.equal(timeWords(union), 'reused, not built again (1.8 s when it was built)');
  assert.equal(timeShort(union), 'reused');
  assert.deepEqual([again.built, again.reused, slowest(again).map(row => row.name)], [1, 2, ['box']]);
  assert.equal(summary(readTimes('b.mt', { module_timings: { box: 0.2 }, module_reused: { box: 30 } })), 'Nothing rebuilt');
  assert.deepEqual(slowest(readTimes('b.mt', { module_timings: { box: 0, pad: 0 }, module_reused: { box: 30, pad: null } })).map(row => [row.name, row.ms]), [['box', 30]]);
  assert.equal(summary(readTimes('b.mt', null)), '');
});

test('the Browser and the status bar show them', () => {
  assert.match(source('BrowserTree.jsx'), /timeWords\(timeOf\.get\(module\.name\)\)/);
  assert.match(source('StatusBar.jsx'), /<BuildTimes \/>/);
  assert.match(source('LibraryWorkspace.jsx'), /showTimes\(readTimes\(sourcePath, timedBuild\)\)/);
  assert.match(source('previewOutputs.js'), /module_reused:workspace\.module_reused/);
});
