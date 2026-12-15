import test from 'node:test';
import assert from 'node:assert/strict';
import { coupleWords, jointOf, relationsFor } from './src/coupleJoints.js';
import { mateSetClick } from './src/constructionInputs.js';

const joints = [{ name: 'hinge', part: 'wheel', ways: ['turns'] }, { name: 'slide', part: 'table', ways: ['slides'] }, { name: 'late', part: 'wheel', ways: ['turns'], follows: ['angle'] }];

test('a click on a joint or on its part finds the joint', () => {
  assert.equal(jointOf(joints, 'hinge').name, 'hinge');
  assert.equal(jointOf(joints, 'wheel').name, 'late');      // the last joint that moves the part
  assert.equal(jointOf(joints, 'none'), null);
});

test('only couplings the two joints can have are offered, and the words say what to do next', () => {
  assert.deepEqual(relationsFor(joints[0], joints[1]).map(row => row.id), ['rack', 'screw']);
  assert.deepEqual(relationsFor(joints[1], joints[0]), []);
  assert.match(coupleWords(joints[1], joints[0]), /other way round/);
  assert.match(coupleWords(joints[0], joints[2]), /already follows/);
  assert.equal(coupleWords(joints[0], joints[1]), '');
});

test('a click on a wheel puts it in the list of the belt, once', () => {
  assert.deepEqual(mateSetClick('Geometry.Hardware.BeltDrive', 'at', { pulleys: '[]' }, 'p.solid'), { pulleys: '[p.solid]' });
  assert.deepEqual(mateSetClick('Geometry.Hardware.BeltDrive', 'at', { pulleys: '[p.solid]' }, 'q.solid'), { pulleys: '[p.solid, q.solid]' });
  assert.equal(mateSetClick('Geometry.Hardware.BeltDrive', 'at', { pulleys: '[p.solid]' }, 'p.solid'), null);
});
