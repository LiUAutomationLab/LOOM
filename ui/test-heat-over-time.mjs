// Heat over time: how long until a temperature, the words, and the moments the 3D view plays.
import test from 'node:test';
import assert from 'node:assert/strict';
import { curves, firstReach, heatOverlay, reachText, timeText } from './src/simulation/heatOverTimeModel.js';

const times = [0, 100, 200], warming = [20, 40, 50], cooling = [100, 60, 40];

test('how long until: a time, later, or never', () => {
  assert.equal(firstReach(times, warming, 30), 50);
  assert.equal(firstReach(times, cooling, 50), 150);
  assert.equal(reachText(times, warming, 45, 80), 'It reaches 45 °C after 2 min 30 s.');
  assert.equal(reachText(times, warming, 30, 80), 'It reaches 30 °C almost at once, within 1 min 40 s.');
  assert.match(reachText(times, warming, 70, 80), /^Not within 3 min 20 s, but later: after a long time it settles at 80\.0 °C/);
  assert.match(reachText(times, warming, 90, 80), /^Never, with this heat: after a long time it settles at 80\.0 °C/);
  assert.match(reachText(times, warming, 10, 80), /^Never/);
  assert.match(reachText(times, cooling, 30, 20), /^Not within .* but later/);
  assert.match(reachText(times, cooling, 10, 20), /^Never/);
  assert.match(reachText(times, warming, 90, null), /never settles/);
  assert.equal(reachText(times, warming, 20, 80), 'It starts at 20 °C.');
});

test('times in plain words', () => {
  assert.deepEqual([0, 4.26, 42.4, 60, 250, 3600, 7500].map(timeText), ['0 s', '4.3 s', '42 s', '1 min', '4 min 10 s', '1 h', '2 h 5 min']);
});

test('the curves fill the drawing', () => {
  const plot = curves({ times, hottest: warming, coldest: [20, 20, 20], follow: [{ values: [20, 30, 35] }] }, 300, 120);
  assert.deepEqual(plot.lines.map(line => line.name), ['hottest', 'coldest', 'follow']);
  assert.equal(plot.lines[0].points, '8.0,112.0 150.0,42.7 292.0,8.0');
});

test('the view shows the moment asked for, on one scale, with the followed point', () => {
  const answer = { surface: [{ body: 'a', nodes: [1, 0, 1] }], frames: { times: [0, 200], values: [[20, 20], [50, 30]] }, legend: { min: 20, max: 50 }, case: { temperatures: [{ at: [0, 0, 0], celsius: 50 }], heat: [] } };
  assert.deepEqual([0, 1, 9].map(moment => heatOverlay(answer, moment, [], null).meshes[0].values), [[20, 20, 20], [30, 50, 30], [30, 50, 30]]);
  assert.deepEqual(heatOverlay(answer, 0, [], null).legend, { type: 'range', min: 20, max: 50 });
  assert.deepEqual(heatOverlay(answer, 0, [], [1, 1, 1]).markers.map(marker => marker.label), ['Held at 50 °C', 'followed point']);
  assert.equal(heatOverlay(null, 0, [], null), null);
});
