// Inspect options of P12 (SolidCraft rows SC142, SC147, SC153, SC158 ...): a body subset for most analyses, any accessibility direction,
// inertia about a point, continuity samples. The old forms send what they sent before.
import assert from 'node:assert/strict';
import { BODY_SUBSET_KINDS, DEFAULT_OPTIONS, requestOptions } from './src/analysisPanelModel.js';

assert.deepEqual(requestOptions('accessibility', DEFAULT_OPTIONS.accessibility), { directions: [[0, 0, 1]] });
const tilted = requestOptions('accessibility', { ...DEFAULT_OPTIONS.accessibility, other: true, vector: [0, 3, 4] });
assert.deepEqual(tilted.directions, [[0, 0, 1], [0, 0.6, 0.8]]);
assert.deepEqual(requestOptions('accessibility', { directions: [], other: true, vector: [0, 0, 0] }).directions, []);      // a zero vector is no direction

assert.deepEqual(requestOptions('mass', DEFAULT_OPTIONS.mass), {});
assert.deepEqual(requestOptions('mass', { about: true, point: [100, 0, -50] }), { about: [0.1, 0, -0.05] });

assert.deepEqual(requestOptions('continuity', DEFAULT_OPTIONS.continuity), { angle_tolerance_deg: 0.1 });
assert.deepEqual(requestOptions('continuity', { ...DEFAULT_OPTIONS.continuity, samples: 40 }), { angle_tolerance_deg: 0.1, samples: 40 });

for (const kind of ['mass', 'curvature', 'contact', 'comb', 'isocurves', 'min-radius', 'continuity']) assert.ok(BODY_SUBSET_KINDS.includes(kind), kind);
assert.deepEqual(requestOptions('curvature', { type: 'radius', bodies: ['b1', 'b2'] }), { type: 'radius', bodies: ['b1', 'b2'] });
assert.deepEqual(requestOptions('curvature', { type: 'mean', bodies: [] }), { type: 'mean' });
assert.equal(requestOptions('measure', { bodies: ['b1'] }, []).bodies, undefined);          // measure works on picks, not on a subset
console.log('p12 analysis options ok');
