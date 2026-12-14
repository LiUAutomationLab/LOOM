// The knowledge card: what a mark shows for a part, and the command an edit or a review becomes. Run: node test-knowledge-card.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { canReview, cardCommand, cardGroups, valueExpression } from './src/knowledgeMarks.js';

const PART = 'User Library/WingBeamAssy/library/AftBracket_P0023.mt';
const data = {
  objects: [{ id: 'FL-6', kind: 'flag', statement: 'Countersink the holes.', onto: ['part_a'], trust: 'written', links: {} }, { id: 'W-1', kind: 'warning', statement: 'Hot.', onto: ['other'], trust: 'written' }],
  issues: [{ object: 'FL-6', level: 'warning', message: 'selector matches nothing' }],
  inherited: [{ element: 'part_a', objects: [
    { id: 'MaterialStandard', kind: 'definition', statement: '', value: 'AL_3523', value_text: '"AL_3523"', links: { governedBy: ['STD 113523'] }, trust: 'unreviewed', review: 'extracted',
      source: { how: 'imported', author: 'CATIA harvest', recorded: '2026-11-23' }, unresolved: ['the issue of STD 113523 was not in the harvest'], defined_in: PART },
    { id: 'Length', kind: 'definition', statement: '', value: 3, value_text: '3', unit: 'mm', trust: 'reviewed', defined_in: PART }] }],
};

test('a mark lists what is written on the element, then what its part carries, grouped by the file', () => {
  const groups = cardGroups('part_a', data);
  assert.deepEqual(groups.map(group => [group.group, group.part, group.rows.length]), [['own', '', 1], ['part', 'AftBracket_P0023', 2]]);
  assert.deepEqual(groups[0].rows[0].warnings, ['selector matches nothing']);
  const standard = groups[1].rows[0];
  assert.equal(standard.text, 'AL_3523', 'a quoted value is shown without its quotes');
  assert.deepEqual([standard.governedBy, standard.trustWord, standard.how, standard.author], [['STD 113523'], 'not reviewed', 'imported', 'CATIA harvest']);
  assert.deepEqual(standard.warnings, ['the issue of STD 113523 was not in the harvest']);
  assert.equal(groups[1].rows[1].text, '3 mm');
  assert.deepEqual(cardGroups('nothing', data), []);
  assert.deepEqual(cardGroups('part_a', null), []);
});

test("an edit of a part's object goes to the part's file; an own object to the open model", () => {
  const [own, part] = cardGroups('part_a', data);
  assert.deepEqual(cardCommand(part.rows[0], { value: 'AL_3523-03' }), ['knowledge.edit_in', { file: PART, id: 'MaterialStandard', action: 'edit', changes: { value: '"AL_3523-03"' } }]);
  assert.deepEqual(cardCommand(part.rows[1], { value: '4 mm' }), ['knowledge.edit_in', { file: PART, id: 'Length', action: 'edit', changes: { value: '4 mm' } }]);
  assert.deepEqual(cardCommand(own.rows[0], { statement: 'Countersink them all.' }), ['knowledge.edit', { id: 'FL-6', statement: 'Countersink them all.' }]);
  assert.deepEqual(cardCommand(part.rows[0], { review: 'reviewed' })[1], { file: PART, id: 'MaterialStandard', action: 'review', state: 'reviewed' });   // no author: the harvest's author stays on the object
  assert.deepEqual(cardCommand(own.rows[0], { review: 'reviewed' }), ['knowledge.review', { id: 'FL-6', state: 'reviewed' }]);
  assert.equal(valueExpression('say "hi"', { isString: true }), '"say \\"hi\\""');
});

test('only an object nobody has reviewed offers Mark reviewed', () => {
  const [own, part] = cardGroups('part_a', data);
  assert.deepEqual([canReview(part.rows[0]), canReview(part.rows[1]), canReview(own.rows[0])], [true, false, false]);
});
