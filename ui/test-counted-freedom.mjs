import test from 'node:test';
import assert from 'node:assert/strict';
import { countedMotions, countedPart } from './src/countedFreedom.js';
import { askedValues, asksOf, RELATIONS } from './src/coupleJoints.js';

const parts = { rod: { dof: 1, held: 0, linked: true, way: [1, 0, 0], slides: [], turns: [], text: 'moves with the linkage', by: ['links'] },
  base: { dof: 0, held: 0, text: 'fixed', by: ['base_fix'] }, odd: { text: 'no number' } };

test('a part says its own number, and that the others follow', () => {
  assert.deepEqual(countedPart(parts, 'rod'), { dof: 1, text: '1 DOF left: moves with the linkage, the other parts follow (links)' });
  assert.equal(countedPart(parts, 'base').text, '0 DOF: fixed (base_fix)');
  assert.equal(countedPart(parts, 'odd'), null);      // no count: the mates' kinds say it
});

test('a part of a linkage shows the way it goes now', () => {
  assert.deepEqual(countedMotions(parts, 'rod'), { slides: [[1, 0, 0]], turns: [], by: 'links' });
  assert.equal(countedMotions(parts, 'none'), null);
});

test('teeth read from the parts are not typed', () => {
  const [gear, , linear] = RELATIONS;
  assert.deepEqual(askedValues(gear, { driverTeeth: '20', followerTeeth: '40' }, true), { fromParts: true });
  assert.deepEqual(askedValues(gear, { driverTeeth: '20', followerTeeth: '40' }, false), { driverTeeth: '20', followerTeeth: '40' });
  assert.deepEqual([asksOf(gear, true), asksOf(linear, true)], [[], ['ratio']]);
});
