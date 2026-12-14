import assert from 'node:assert/strict';
import test from 'node:test';
import { curveNamesIn, guideHandlesFor, guidePoints, plainLength } from './src/guideHandles.js';

const SOURCE = `
    module Geometry.Points.PointXYZ p1; p1.x = 0.1 m; p1.y = 0 m; p1.z = 0 m;
    module Geometry.Points.PointXYZ p2; p2.x = 20 mm; p2.y = 5 mm; p2.z = inputs.height;
    module Geometry.Points.PointXYZ p3; p3.x = 0.1 m; p3.y = 0 m; p3.z = 0.2 m;
    module Geometry.Curves.InterpolatedCurve g; g.points = [p1.point, p2.point, p3.point];
`;
test('names of curve modules in a guide field', () => {
  assert.deepEqual(curveNamesIn('[g.curve, h.curve, g.curve]'), ['g', 'h']);
  assert.deepEqual(curveNamesIn('g.curve'), ['g']);
  assert.deepEqual(curveNamesIn(''), []);
});
test('plain lengths only', () => {
  assert.equal(plainLength('20 mm'), 0.02); assert.equal(plainLength('0.1 m'), 0.1); assert.equal(plainLength('0.5'), 0.5);
  assert.equal(plainLength('inputs.height'), null); assert.equal(plainLength('2 * 3 mm'), null);
});
test('the points of a guide, free ones with their spot', () => {
  const rows = guidePoints(SOURCE, 'g');
  assert.deepEqual(rows.map(row => row.name), ['p1', 'p2', 'p3']);
  assert.deepEqual(rows[0].at, [0.1, 0, 0]); assert.equal(rows[1].at, null); assert.deepEqual(rows[2].at, [0.1, 0, 0.2]);
});
test('only a Sweep or GuidedLoft has guide handles', () => {
  assert.equal(guideHandlesFor('Geometry.Solids.Sweep', { guide: '[g.curve]' }, SOURCE).length, 3);
  assert.equal(guideHandlesFor('Geometry.Solids.GuidedLoft', { guides: '[g.curve]' }, SOURCE).length, 3);
  assert.equal(guideHandlesFor('Geometry.Solids.Box', { guide: '[g.curve]' }, SOURCE).length, 0);
  assert.equal(guideHandlesFor('Geometry.Solids.Sweep', { guide: '' }, SOURCE).length, 0);
});

import { freshPointName, pointEntries, withPointAfter, withoutPoint } from './src/guideHandles.js';
test('insert and remove a point of the list', () => {
  const entries = pointEntries(SOURCE, 'g');
  assert.deepEqual(entries, ['p1.point', 'p2.point', 'p3.point']);
  assert.equal(withoutPoint(entries, 'p2'), '[p1.point, p3.point]');
  assert.equal(withoutPoint(['a.point', 'b.point'], 'a'), null);      // never below two
  assert.equal(withoutPoint(entries, 'zz'), null);
  assert.equal(withPointAfter(entries, 'p1', 'n1'), '[p1.point, n1.point, p2.point, p3.point]');
  assert.equal(withPointAfter(entries, 'p3', 'n1'), '[p1.point, p2.point, p3.point, n1.point]');
  assert.equal(withPointAfter(entries, 'zz', 'n1'), null);
  assert.equal(pointEntries('g.points = pts;', 'g'), null);
  assert.equal(freshPointName('guidePoint1 guidePoint2'), 'guidePoint3');
});

import { evaluateLength, readNames } from './src/guideHandles.js';
const HEX = `
  configuration { parameter Length size domain [1.5 mm,19 mm] default 5 mm; parameter Length longArm domain [20 mm,300 mm] default 80 mm; }
  algorithm {
    let Length r = inputs.size / 2 / cos(30 deg);
    let Length zc = inputs.size / 2;
    module Geometry.Points.PointXYZ c3; c3.x = 0 mm; c3.y = 0 mm - r; c3.z = zc;
    module Geometry.Points.PointXYZ c4; c4.x = 0 mm; c4.y = 0 mm - r * cos(60 deg); c4.z = zc - r * sin(60 deg);
    module Geometry.Points.PointXYZ q; q.x = other.point; q.y = 0 mm; q.z = 0 mm;
    module Geometry.Curves.InterpolatedCurve g; g.points = [c3.point, c4.point, q.point];
  }`;
test('expressions of lets and configuration defaults', () => {
  const names = readNames(HEX);
  assert.ok(Math.abs(evaluateLength('inputs.size / 2 / cos(30 deg)', names) - 0.0025 / Math.cos(Math.PI / 6)) < 1e-12);
  assert.ok(Math.abs(evaluateLength('0 mm - r * cos(60 deg)', names) + 0.0028867513459 / 2) < 1e-9);
  assert.ok(Number.isNaN(evaluateLength('unknown + 1 mm', names)));
  assert.ok(Number.isNaN(evaluateLength('other.point', names)));
});
test('points written as expressions get a spot but are not free', () => {
  const rows = guidePoints(HEX, 'g');
  assert.deepEqual(rows.map(row => row.free), [false, false, false]);
  assert.ok(Math.abs(rows[0].at[1] + 0.0028867513) < 1e-9 && Math.abs(rows[0].at[2] - 0.0025) < 1e-12);
  assert.equal(rows[2].at, null);      // reads another point: no spot
  assert.equal(guidePoints(SOURCE, 'g')[0].free, true);
});

test('a point that reads another point coordinate gets a spot', () => {
  const src = `
    module Geometry.Points.PointXYZ a; a.x = 10 mm; a.y = 0 mm; a.z = 5 mm;
    module Geometry.Points.PointXYZ b; b.x = a.point.coordinates[0] + 20 mm; b.y = a.point.coordinates[2] * 2; b.z = 0 mm;
    module Geometry.Points.PointXYZ c; c.x = c.point.coordinates[1]; c.y = c.point.coordinates[0]; c.z = 0 mm;
    module Geometry.Curves.Polyline g; g.points = [a.point, b.point, c.point];`;
  const rows = guidePoints(src, 'g');
  assert.deepEqual(rows[1].at.map(v => Number(v.toFixed(6))), [0.03, 0.01, 0]);
  assert.equal(rows[1].free, false);
  assert.equal(rows[2].at, null);      // a loop: no spot, no hang
});

test('the kernel curve samples are used when they match the dots', async () => {
  const { curveSamples } = await import('./src/guideHandles.js');
  const points = [[0, 0, 0], [1, 0, 0], [2, 1, 0]];
  const trace = [{ instance_path: 'make_output.w0', outputs: {} }, { instance_path: 'make_output.route', outputs: { curve: { samples: [[0, 0, 0], [1, 0, 0], [2, 1, 0]], points: points.map(coordinates => ({ coordinates })) } } }];
  assert.equal(curveSamples(trace, 'route', points).length, 3);
  assert.equal(curveSamples(trace, 'route', [...points, [3, 0, 0]]), null);      // a point was added since: out of date
  assert.equal(curveSamples(trace, 'route', [[0, 0, 0], [1, 0.5, 0], [2, 1, 0]]), null);      // a dot was moved since
  assert.equal(curveSamples(trace, 'other', points), null);
  assert.equal(curveSamples(undefined, 'route', points), null);
});
