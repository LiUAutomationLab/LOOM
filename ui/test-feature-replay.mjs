// History replay feature by feature (ui/src/featureReplay.js, SC159). Run: node test-feature-replay.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { REPLAY_OFF, replayFeatures, replayReducer, rolledBackTo, speedMs } from './src/featureReplay.js';

const run = (actions, count = 3, state = REPLAY_OFF) => actions.reduce((current, type) => replayReducer(current, typeof type === 'string' ? { type, count } : { ...type, count }), state);

test('the features are the History chips that build: points, planes and suppressed modules are left out', () => {
  const modules = [{ name: 'p', class: 'Geometry.Points.PointXYZ' }, { name: 'top', class: 'Geometry.Planes.StandardPlane' }, { name: 'sketch1', class: 'Geometry.Sketches.Sketch' },
    { name: 'extrude1', class: 'Geometry.Solids.ExtrudeClosedProfile' }, { name: 'old', class: null, suppressed: true }];
  assert.deepEqual(replayFeatures(modules).map(row => row.name), ['sketch1', 'extrude1']);
});

test('Play starts at the first feature, ticks through each one and ends on the whole model', () => {
  let state = run(['start']);
  assert.deepEqual(state, { active: true, index: 1, playing: true });
  state = run(['tick', 'tick'], 3, state);
  assert.equal(state.index, 3);
  assert.deepEqual(run(['tick'], 3, state), REPLAY_OFF);   // after the last feature: the complete model
  assert.deepEqual(run(['start'], 0), REPLAY_OFF);          // no features: nothing to replay
});

test('pause, step and go to a feature hold the replay where it is', () => {
  const paused = run(['start', 'toggle']);
  assert.deepEqual(paused, { active: true, index: 1, playing: false });
  assert.equal(run(['tick'], 3, paused).index, 1);           // a paused replay does not move on
  assert.equal(run(['next', 'next'], 3, paused).index, 3);
  assert.deepEqual(run(['next', 'next', 'next'], 3, paused), REPLAY_OFF);   // Next after the last feature shows the whole model
  assert.equal(run(['prev'], 3).index, 3);                   // Previous from the whole model: the last feature
  assert.equal(run([{ type: 'goto', index: 9 }]).index, 3);
  assert.equal(run(['first'], 3, run([{ type: 'goto', index: 2 }])).index, 1);
  assert.deepEqual(run(['toggle'], 3, run([{ type: 'goto', index: 3 }])), { active: true, index: 1, playing: true });   // Play at the end starts again
});

test('an edit that removes features keeps the replay inside the list', () => {
  const at3 = run([{ type: 'goto', index: 3 }]);
  assert.equal(replayReducer(at3, { type: 'fit', count: 2 }).index, 2);
  assert.deepEqual(replayReducer(at3, { type: 'fit', count: 0 }), REPLAY_OFF);
  assert.ok(speedMs('fast') < speedMs('normal') && speedMs('normal') < speedMs('slow'));
});

test('the History marker rolls the model back to its feature; at the last feature or at the end nothing is rolled back', () => {
  const features = [{ name: 'base_sketch' }, { name: 'base' }, { name: 'wall_sketch' }, { name: 'wall' }];
  assert.deepEqual(rolledBackTo(features, 'base'), { name: 'base', index: 2 });
  assert.equal(rolledBackTo(features, 'wall'), null);            // the last feature: the whole model is built
  assert.equal(rolledBackTo(features, null), null);              // the end
  assert.equal(rolledBackTo(features, 'gone'), null);            // a marker on a module that is no longer there
});

test('Play can stop at the History bar: after that feature the whole (rolled-back) model shows again', async () => {
  const { replayReducer, REPLAY_OFF } = await import('./src/featureReplay.js');
  let state = replayReducer(REPLAY_OFF, { type: 'start', count: 5, end: 2 });
  assert.deepEqual(state, { active: true, index: 1, playing: true, end: 2 });
  state = replayReducer(state, { type: 'tick', count: 5 });
  assert.equal(state.index, 2);
  assert.deepEqual(replayReducer(state, { type: 'tick', count: 5 }), REPLAY_OFF);
  assert.deepEqual(replayReducer(REPLAY_OFF, { type: 'toggle', count: 5, end: 3 }), { active: true, index: 1, playing: true, end: 3 });
});
