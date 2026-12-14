import assert from 'node:assert/strict';
import { test } from 'node:test';
import { openLabel, profileSummary } from './src/sketch/sketchModel.js';

// What POST /api/sketch/solve answers for a sketch of open chains (mtstudio/kernel/sketch.py editor_state): it finishes as paths.
const twoChains = { solved: true, closed: false, path_ok: true, open_paths: 2,
  profile_message: 'This sketch is 2 open paths, not a closed profile (loose ends O, a, b, d): close its outline to extrude it (use its paths for a sweep or a pattern along a path)' };

test('the status line names open paths, and an open profile only when it cannot be built', () => {
  assert.equal(openLabel(twoChains), '2 open paths');
  assert.equal(openLabel({ ...twoChains, open_paths: 1 }), 'Open path');
  assert.equal(openLabel({ closed: false, path_ok: false, profile_message: 'The sketch is not a closed profile: point p2 has 3 edges meeting at it' }), 'Open profile');
});

test('Inspect Sketch says how many open chains there are, beside closed loops too', () => {
  assert.equal(profileSummary(twoChains), '2 open chains (paths)');
  assert.equal(profileSummary({ ...twoChains, open_paths: 1 }), 'one open chain (a path)');
  assert.equal(profileSummary({ closed: true, open_paths: 0 }), 'closed');
  assert.equal(profileSummary({ closed: true, open_paths: 1 }), 'closed, and 1 open chain (a path) beside it');
  assert.equal(profileSummary({ closed: false, path_ok: false, profile_message: 'Arc k has no length' }), 'Arc k has no length');
  assert.equal(profileSummary(null), '...');
});
