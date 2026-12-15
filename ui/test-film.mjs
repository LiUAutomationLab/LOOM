// Save film (gap audit AS-137): the size, times and name of a film, and the panels that offer it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { filmKind, filmName, filmSize, filmTimes, saveFilm } from './src/film.js';
import { studyFrameAt } from './src/motionStudyExport.js';

test('MP4 where the browser writes it, else WebM, else nothing', () => {
  assert.equal(filmKind({ isTypeSupported: () => true })[1], 'mp4');
  assert.equal(filmKind({ isTypeSupported: type => type.includes('webm') })[1], 'webm');
  assert.equal(filmKind(undefined), null);
});
test('the picture is even in size and at most full HD', () => {
  assert.deepEqual(filmSize(3841, 2161), [1920, 1080]);
  assert.deepEqual(filmSize(801, 601), [802, 602]);
});
test('a film of two seconds has 50 steps and ends on time; its name is a file name', () => {
  const times = filmTimes(2);
  assert.deepEqual([times.length, times[0], times.at(-1)], [51, 0, 2]);
  assert.equal(filmName(' Open: 1/2 ', 'mp4'), 'Open_ 1_2.mp4');
});
test('a study goes through all its frames, the last one at the end', () => {
  const study = { frames: Array(13).fill({}) };
  assert.deepEqual([0, 0.15, 1, 1.95].map(t => studyFrameAt(study, t)), [0, 1, 6, 12]);
});
test('a browser that cannot record says so', async () => {
  await assert.rejects(saveFilm({ seconds: 1, show() {} }), /cannot record a film/);
});
test('the study, the simulation and the exploded views offer it', () => {
  for (const file of ['AssemblyTabs.jsx', 'motion/MotionPlayer.jsx', 'p6/ExplodedPanel.jsx']) assert.match(readFileSync(new URL(`./src/${file}`, import.meta.url), 'utf8'), /<FilmButton /);
});
