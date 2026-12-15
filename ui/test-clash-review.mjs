// The interference review and hole alignment (2026-12-13): accepting one pair or all alike, taking back, and showing one finding alone.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { accepted, alike, familyLabel, overlayOf, pairOf, plainName, takenBack } from './src/clashReview.js';
import { analysisKindOf, KIND_LABEL } from './src/analysisPanelModel.js';

const row = (no, a, b, more = {}) => ({ no, a, b, problem: 'overlap', state: 'open', overlap_m3: 1e-9, ...more });
const result = () => ({
  kind: 'interference', can_accept: true, quiet: [{ a: 'old*', b: 'pin', reason: 'x' }],
  summary: [['To look at', 4, ''], ['Accepted', 0, ''], ['Pairs checked', '9 of 9', '']],
  rows: [row(1, 'wheel', 'chain 29'), row(2, 'wheel', 'chain 30'), row(3, 'chain 7', 'wheel'), row(4, 'fork', 'axle', { problem: 'too close', overlap_m3: undefined, gap_m: 0.0002 })],
  overlay: { ghost: true, meshes: [1, 2, 3].map(no => ({ body: `clash${no}`, row: no, values: [0, 0] })), lines: [{ row: 4, points: [], color: '#d9453b' }],
    markers: [1, 2, 3, 4].map(no => ({ row: no, at: [0, 0, 0], label: String(no), color: '#d9453b' })) },
});

test('pairs that differ by their number only are alike, in either order', () => {
  const { rows } = result();
  assert.deepEqual(alike(rows, rows[0]).map(item => item.no), [2, 3]);
  assert.deepEqual(alike(rows, rows[3]), []);
  assert.equal(familyLabel(rows[0]), 'wheel and chain');
  assert.deepEqual(alike([row(1, 'spoke[1]', 'hub'), row(2, 'spoke[2]', 'hub')], row(1, 'spoke[1]', 'hub')).map(item => item.no), [2]);
});

test('accepting keeps the size that was seen, and the answer is updated without measuring again', () => {
  const before = result();
  assert.deepEqual(pairOf(before.rows[0]), { a: 'wheel', b: 'chain 29', overlap_m3: 1e-9 });
  assert.deepEqual(pairOf(before.rows[3]), { a: 'fork', b: 'axle', distance_m: 0.0002 });
  assert.deepEqual(pairOf(row(9, 'a', 'b', { overlap_m3: null })), { a: 'a', b: 'b' }, 'a size nobody measured is not made up');
  const after = accepted(before, [1, 2], 'teeth', [['wheel', 'chain 29'], ['wheel', 'chain 30']], '2026-12-13');
  assert.deepEqual(after.rows.map(item => item.state), ['accepted', 'accepted', 'open', 'open']);
  assert.deepEqual(after.summary.slice(0, 2), [['To look at', 2, ''], ['Accepted', 2, '']]);
  assert.deepEqual(after.overlay.meshes.map(mesh => mesh.values[0]), [1, 1, 0]);
  assert.deepEqual(after.overlay.markers.map(mark => mark.label), ['', '', '3', '4']);
  assert.equal(before.rows[0].state, 'open', 'the old answer is left alone');
  const back = takenBack(after, ['wheel', 'chain 29']);
  assert.deepEqual(back.rows.map(item => item.state), ['open', 'accepted', 'open', 'open']);
  assert.equal(back.overlay.markers[0].label, '1');
  assert.deepEqual(takenBack(before, ['old*', 'pin']).quiet, []);
});

test('one finding alone in the 3D view', () => {
  const { overlay } = result(), only = overlayOf(overlay, 2);
  assert.deepEqual([only.meshes.length, only.lines.length, only.markers.length], [1, 0, 1]);
  assert.equal(overlayOf(overlay, null), overlay);
  assert.equal(plainName('spoke[[]3]'), 'spoke[3]');
});

test('both open the panel beside the 3D view', () => {
  assert.equal(analysisKindOf('inspect:interference'), 'interference');
  assert.equal(analysisKindOf('inspect:hole-alignment'), 'hole-alignment');
  assert.equal(KIND_LABEL['hole-alignment'], 'Hole alignment');
});
