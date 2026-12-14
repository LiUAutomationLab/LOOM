import assert from 'node:assert/strict';
import test from 'node:test';
import { sectionNames, sectionOf, loftEnds, vectorIn, directionMode } from './src/loftTangentHandles.js';
import { valueHandleFor } from './src/moduleCommands.js';

const circle = (path, z, r) => ({ instance_path: path, outputs: { profile: { center: [0, 0, z], normal: [0, 0, 1], radius: r } } });
const trace = [circle('m.a', 0, 0.02), circle('m.b', 0.1, 0.01), circle('m.c', 0.2, 0.005)];

test('the sections are the modules of a plain profiles list', () => {
  assert.deepEqual(sectionNames('[a.profile, b.profile]'), ['a', 'b']);
  assert.equal(sectionNames('[a.profile]'), null);
  assert.equal(sectionNames('makeProfiles(3)'), null);
  assert.equal(sectionNames(''), null);
});

test('a circle section and a polygon section are read from the trace', () => {
  assert.deepEqual(sectionOf(trace, 'a'), { centre: [0, 0, 0], normal: [0, 0, 1] });
  const square = [{ instance_path: 'm.s', outputs: { profile: { points: [[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]].map(coordinates => ({ coordinates })) } } }];
  const found = sectionOf(square, 's');
  assert.deepEqual(found.centre, [0.5, 0.5, 1]);
  assert.deepEqual(found.normal.map(Math.abs), [0, 0, 1]);
  assert.equal(sectionOf(trace, 'missing'), null);
});

test('each end gets an arrow at its section centre pointing into the loft', () => {
  const ends = loftEnds('[a.profile, b.profile, c.profile]', trace);
  assert.deepEqual(ends.start.origin, [0, 0, 0]); assert.deepEqual(ends.start.direction, [0, 0, 1]); assert.ok(Math.abs(ends.start.reach - 0.1) < 1e-12);
  assert.deepEqual(ends.end.origin, [0, 0, 0.2]); assert.deepEqual(ends.end.direction.map(part => part + 0), [0, 0, -1]); assert.ok(Math.abs(ends.end.reach - 0.1) < 1e-12);
});

test('a vector direction replaces the normal, and one pointing away gives no arrow', () => {
  assert.deepEqual(loftEnds('[a.profile, b.profile]', trace, { start: [0, 0, 5] }).start.direction, [0, 0, 1]);
  assert.equal(loftEnds('[a.profile, b.profile]', trace, { start: [0, 0, -1] }).start, null);
  assert.equal(loftEnds('[a.profile, nope.profile]', trace).start, null);
  assert.deepEqual(loftEnds('somethingElse', trace), { start: null, end: null });
});

test('vector text and direction words', () => {
  assert.deepEqual(vectorIn('Point(0, 0, 1)'), [0, 0, 1]);
  assert.equal(vectorIn('Point(0, 0)'), null); assert.equal(vectorIn('Point(0, 0, 0)'), null);
  assert.equal(directionMode('"vector"'), 'vector'); assert.equal(directionMode(''), 'normal'); assert.equal(directionMode(undefined), 'normal');
});

test('LoftOptions has one tangent handle per end, picked by the field being edited', () => {
  assert.equal(valueHandleFor('Geometry.Solids.LoftOptions', 'endTangent').end, 'end');
  assert.equal(valueHandleFor('Geometry.Solids.LoftOptions', 'startTangent').anchor, 'section');
  assert.equal(valueHandleFor('Geometry.Solids.LoftOptions', 'ruled').field, 'startTangent');   // the first one until an end field is opened
  assert.equal(valueHandleFor('Geometry.Solids.LoftOptions', 'endTangent').min, 0);
});
