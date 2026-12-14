// The orbs of a feature pattern (F-m): where the instances are and how a click rewrites the skip list. Run: cd ui && node --test test-feature-pattern-orbs.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { patternOrbsFor, skipList, skipText, toggleInstance, instancePoints, oldSkipInstances, dropOldSkip, orbsFor, featureAnchor } from './src/featurePatternOrbs.js';

const near = (a, b) => a.every((part, i) => Math.abs(part - b[i]) < 1e-9);

test('which classes have orbs', () => {
  assert.equal(patternOrbsFor('Geometry.Operations.LinearFeaturePattern').kind, 'linear');
  assert.equal(patternOrbsFor('RectangularPattern').skip, 'skipInstances');
  assert.equal(patternOrbsFor('FilletEdges'), null);
});
test('skip list text', () => {
  assert.deepEqual(skipList(''), []); assert.deepEqual(skipList('[2, 5]'), [2, 5]); assert.equal(skipList('a.b'), null);
  assert.equal(skipText([5, 2, 2]), '[2, 5]'); assert.equal(skipText([]), '');
});
test('a click toggles an instance; the original stays', () => {
  assert.equal(toggleInstance('', 2), '[2]'); assert.equal(toggleInstance('[2]', 1), '[1, 2]'); assert.equal(toggleInstance('[1, 2]', 1), '[2]');
  assert.equal(toggleInstance('[2]', 2), ''); assert.equal(toggleInstance('', 0), null); assert.equal(toggleInstance('other.list', 3), null);
});
test('linear row and grid, numbered row by row', () => {
  const row = instancePoints('linear', [0, 0, 0], { count: 3, spacing: 0.02, n: [1, 0, 0], count2: 1 });
  assert.deepEqual(row.map(item => item.index), [0, 1, 2]); assert.ok(near(row[2].at, [0.04, 0, 0])); assert.ok(row[0].seed);
  const grid = instancePoints('linear', [0, 0, 0], { count: 3, spacing: 0.02, n: [2, 0, 0], count2: 2, spacing2: 0.01, n2: [0, 1, 0] });
  assert.equal(grid.length, 6); assert.ok(near(grid[4].at, [0.02, 0.01, 0]));
  const cross = instancePoints('linear', [0, 0, 0], { count: 3, spacing: 0.02, n: [1, 0, 0], count2: 3, spacing2: 0.01, n2: [0, 1, 0], seedOnly: true });
  assert.deepEqual(cross.map(item => item.index), [0, 1, 2, 3, 6]);
  assert.deepEqual(instancePoints('linear', [0, 0, 0], { count: 3, spacing: 0.02, n: [0, 0, 0] }), []);
});
test('circular: a full turn is even steps, a part turn ends at the angle', () => {
  const full = instancePoints('circular', [0.01, 0, 0], { count: 4, angle: 2 * Math.PI, axisPoint: [0, 0, 0], axisDirection: [0, 0, 1] });
  assert.ok(Math.abs(full[1].at[1] - 0.01) < 1e-9); assert.ok(Math.abs(full[2].at[0] + 0.01) < 1e-9);
  const part = instancePoints('circular', [0.01, 0, 0], { count: 3, angle: Math.PI, axisPoint: [0, 0, 0], axisDirection: [0, 0, 1] });
  assert.ok(Math.abs(part[2].at[0] + 0.01) < 1e-9);
});
test('rectangular: alignment and old skip strings', () => {
  const left = instancePoints('rectangular', [0, 0, 0], { countA: 3, countB: 2, a: [0.02, 0, 0], b: [0, 0.02, 0] });
  assert.equal(left.length, 6); assert.ok(near(left[4].at, [0.02, 0.02, 0]));
  const centre = instancePoints('rectangular', [0, 0, 0], { countA: 3, countB: 1, a: [0.02, 0, 0], b: [0, 0.02, 0], alignment: 'centre' });
  assert.ok(near(centre[0].at, [-0.02, 0, 0]));
  const back = instancePoints('rectangular', [0, 0, 0], { countA: 2, countB: 1, a: [0.02, 0, 0], b: [0, 0.02, 0], reverse: true });
  assert.ok(near(back[1].at, [-0.02, 0, 0]));
  assert.deepEqual(oldSkipInstances('["2,2", "3,1"]', 3, 2), [4, 2]); assert.equal(dropOldSkip('["2,2", "3,1"]', 4, 3), '["3,1"]');
});
test('skipped orbs are flagged, the seed never', () => {
  const orbs = orbsFor(instancePoints('linear', [0, 0, 0], { count: 3, spacing: 1, n: [1, 0, 0] }), [0, 2]);
  assert.deepEqual(orbs.map(item => item.skipped), [false, false, true]);
});
test('the feature position is read from the model text', () => {
  const source = 'pick_2.x = 60 mm;\n pick_2.y = 30 mm;\n pick_2.z = 6 mm;\n hole_wizard2.at = pick_2.point;\n';
  assert.ok(near(featureAnchor(source, 'hole_wizard2.solid'), [0.06, 0.03, 0.006]));
  assert.equal(featureAnchor(source, 'other.solid'), null);
});

// ---- read from the kernel's call trace (shapes copied from a real build of a box with a 10 x 10 mm cut, patterned)
import { specCentre, patternFromTrace, placeFromSteps, axisFromText } from './src/featurePatternOrbs.js';
const tool = { op: 'box', corner: [0.07, 0.05, -0.005], dx: 0.01, dy: 0.01, dz: 0.02 };
const feature = { op: 'boolean', kind: 'difference', a: { op: 'box', corner: [0, 0, 0], dx: 0.1, dy: 0.1, dz: 0.01 }, b: tool };
const rowFor = (cls, inputs, build) => [{ instance_path: 'make_output.pat', class: cls, inputs: { feature: { build: feature }, ...inputs }, outputs: { solid: { build } } }];
const turned = angle => ({ op: 'transform', kind: 'rotate', angle, axis_start: [0.05, 0.05, 0], axis_end: [0.05, 0.05, 1], base: tool });
const cut = (a, b) => ({ op: 'boolean', kind: 'difference', a, b });
const turnedCentre = angle => specCentre(turned(angle));

test('the centre of a tool, moved or turned', () => {
  assert.ok(near(specCentre(tool), [0.075, 0.055, 0.005]));
  assert.ok(near(specCentre({ op: 'transform', kind: 'translate', vector: [0.01, 0, 0], base: tool }), [0.085, 0.055, 0.005]));
  assert.ok(near(specCentre(turned(Math.PI)), [0.025, 0.045, 0.005]));
  assert.equal(specCentre({ op: 'loft' }), null);
});
test('a circular pattern: seed at the tool centre, axis from the turns (not the model centre), copies where the kernel turned them', () => {
  const trace = rowFor('CircularFeaturePattern', { count: 4, skip: [2] }, cut(cut(feature, turned(Math.PI / 2)), turned(3 * Math.PI / 2)));
  const info = patternFromTrace(trace, 'pat');
  assert.ok(near(info.seed, [0.075, 0.055, 0.005])); assert.ok(near(info.axisPoint, [0.05, 0.05, 0])); assert.ok(near(info.axisDirection, [0, 0, 1])); assert.equal(info.steps.length, 2);
  const points = instancePoints('circular', info.seed, { count: 4, angle: 2 * Math.PI, axisPoint: [9, 9, 9], axisDirection: [0, 0, 1] });   // a wrong axis typed in: the steps win
  const placed = placeFromSteps(points, info);
  assert.ok(near(placed[1].at, turnedCentre(Math.PI / 2))); assert.ok(near(placed[3].at, turnedCentre(3 * Math.PI / 2))); assert.ok(near(placed[2].at, points[2].at));   // 2 is skipped: typed values
  assert.equal(patternFromTrace(trace, 'other'), null);
});
test('a linear pattern: the moves are the translations in order', () => {
  const move = vector => ({ op: 'transform', kind: 'translate', vector, base: tool });
  const info = patternFromTrace(rowFor('LinearFeaturePattern', { count: 4, skip: [2] }, cut(cut(feature, move([0.015, 0, 0])), move([0.045, 0, 0]))), 'pat');
  assert.deepEqual(info.steps.map(step => step.vector), [[0.015, 0, 0], [0.045, 0, 0]]);
  const points = instancePoints('linear', info.seed, { count: 4, spacing: 0.02, n: [1, 0, 0], count2: 1 });   // typed 20 mm, built 15 mm and 45 mm: the build wins
  const placed = placeFromSteps(points, info);
  assert.ok(near(placed[1].at, [0.09, 0.055, 0.005])); assert.ok(near(placed[3].at, [0.12, 0.055, 0.005])); assert.ok(near(placed[2].at, points[2].at));
  assert.equal(placeFromSteps(points, { ...info, skip: [] }), points, 'a mismatch of counts leaves the typed positions');
});
test('the axis from the model text', () => {
  const source = 'ax.startPoint = a0.point; ax.endPoint = a1.point; a0.x = 50 mm; a0.y = 50 mm; a0.z = 0 m; a1.x = 50 mm; a1.y = 50 mm; a1.z = 1 m;';
  const axis = axisFromText(source, 'ax.line');
  assert.ok(near(axis.point, [0.05, 0.05, 0])); assert.ok(near(axis.direction, [0, 0, 1]));
  assert.deepEqual(axisFromText('', 'x_axis.line').direction, [1, 0, 0]);
  assert.equal(axisFromText(source, ''), null);
});
