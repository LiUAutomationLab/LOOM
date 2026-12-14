import assert from 'node:assert/strict';
import test from 'node:test';
import { knowledgeMarks } from './src/knowledgeMarks.js';

const data = {
  objects: [
    { id: 'FL-6', kind: 'flag', onto: ['drilled'] },
    { id: 'W-1', kind: 'warning', onto: ['drilled.solid[top]', 'b.Mating'] },
    { id: 'PN-8', kind: 'note', onto: [] },
    { id: 'SD-1', kind: 'process', onto: ['b.Mating'] },
  ],
  issues: [
    { object: 'W-1', level: 'warning', code: 'reference_missing' },
    { object: 'FL-6', level: 'info', code: 'unreviewed' },
    { object: null, level: 'error', code: 'syntax' },
  ],
};

test('a row is the first word of each onto', () => {
  const marks = knowledgeMarks(data);
  assert.deepEqual([...marks.keys()].sort(), ['b', 'drilled']);
  assert.deepEqual(marks.get('drilled').objects.map(object => object.id), ['FL-6', 'W-1']);   // drilled.solid[top] marks drilled
  assert.deepEqual(marks.get('b').objects.map(object => object.id), ['W-1', 'SD-1']);
});

test('an object on the whole model marks no row', () => {
  assert.equal([...knowledgeMarks(data).values()].some(mark => mark.objects.some(object => object.id === 'PN-8')), false);
});

test('a row is amber only for a problem that is more than an unreviewed note', () => {
  const marks = knowledgeMarks(data);
  assert.equal(marks.get('drilled').trouble, true);   // W-1 has a reference that is not held
  assert.equal(marks.get('b').trouble, true);
  const calm = knowledgeMarks({ ...data, issues: [{ object: 'FL-6', level: 'info', code: 'unreviewed' }] });
  assert.equal(calm.get('drilled').trouble, false);
});

test('no data, no marks', () => {
  assert.equal(knowledgeMarks(null).size, 0);
  assert.equal(knowledgeMarks({}).size, 0);
});
