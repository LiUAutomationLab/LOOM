import assert from 'node:assert/strict';
import test from 'node:test';
import { DEFAULT_NAME_WIDTH, clampNameWidth, ghostFits, isFormula, rangeText, shortRange, validateDraft, groupParameters, isRowParameter, readNameWidth, saveNameWidth, widthFromPointer } from './src/inspectorColumns.js';

const store = (initial = {}) => { const data = { ...initial }; return { getItem: key => (key in data ? data[key] : null), setItem: (key, value) => { data[key] = String(value); }, removeItem: key => { delete data[key]; }, data }; };

test('the name column stays between 28 and 70 percent and a bad number gives the default', () => {
  assert.equal(clampNameWidth(10), 28); assert.equal(clampNameWidth(95), 70); assert.equal(clampNameWidth(50), 50);
  assert.equal(clampNameWidth(NaN), DEFAULT_NAME_WIDTH); assert.equal(clampNameWidth(undefined), DEFAULT_NAME_WIDTH);
});

test('the pointer position across the group becomes a percent, clamped', () => {
  assert.equal(widthFromPointer(200, 100, 200), 50);
  assert.equal(widthFromPointer(0, 100, 200), 28);
  assert.equal(widthFromPointer(900, 100, 200), 70);
  assert.equal(widthFromPointer(150, 100, 0), DEFAULT_NAME_WIDTH);
});

test('the width is remembered, and the default is not stored', () => {
  const storage = store();
  assert.equal(readNameWidth(storage), DEFAULT_NAME_WIDTH);
  saveNameWidth(storage, 38); assert.equal(readNameWidth(storage), 38);
  saveNameWidth(storage, DEFAULT_NAME_WIDTH); assert.equal(storage.getItem('mt-inspector-name-width'), null);
  assert.equal(readNameWidth(store({ 'mt-inspector-name-width': 'junk' })), DEFAULT_NAME_WIDTH);
  assert.equal(readNameWidth(undefined), DEFAULT_NAME_WIDTH);
});

test('only plain numbers and true/false choices take a line', () => {
  assert.equal(isRowParameter({ editor: 'number', number: 1.6 }), true);
  assert.equal(isRowParameter({ editor: 'boolean' }), true);
  assert.equal(isRowParameter({ editor: 'number' }), false);                       // no number to show
  assert.equal(isRowParameter({ editor: 'number', number: 1, required: true }), false);
  assert.equal(isRowParameter({ editor: 'number', number: 1, readonly: true }), false);
  assert.equal(isRowParameter({ editor: 'records' }), false);
  assert.equal(isRowParameter({ editor: 'method' }), false);
  assert.equal(isRowParameter(null), false);
});

test('neighbouring one-line parameters share a group; any other stands alone and splits them', () => {
  const n = name => ({ name, editor: 'number', number: 1 }), card = name => ({ name, editor: 'records' });
  const groups = groupParameters([n('a'), n('b'), card('c'), n('d')]);
  assert.deepEqual(groups.map(group => group.rows ? group.rows.map(row => row.name) : group.card.name), [['a', 'b'], 'c', ['d']]);
  assert.deepEqual(groupParameters([]), []);
});

import { withUnit } from './src/moduleCommands.js';
test('a bare number in a Length or Angle field gets its unit; expressions and units typed are left alone', () => {
  assert.equal(withUnit('0.1', 'Length', 'm'), '0.1 m');
  assert.equal(withUnit(' 25 ', 'Length', 'mm'), '25 mm');
  assert.equal(withUnit('-1e-3', 'Length', 'in'), '-1e-3 in');
  assert.equal(withUnit('45', 'Angle', 'mm'), '45 deg');
  assert.equal(withUnit('0.1 m', 'Length', 'mm'), '0.1 m');
  assert.equal(withUnit('width / 2', 'Length', 'm'), 'width / 2');
  assert.equal(withUnit('3', 'Real', 'm'), '3');
  assert.equal(withUnit('3', 'Integer', 'm'), '3');
  assert.equal(withUnit('', 'Length', 'm'), '');
  assert.equal(withUnit('sketch1.profile', 'ClosedProfile', 'm'), 'sketch1.profile');
});

test('the range reads as a short sentence and as a few characters', () => {
  assert.equal(rangeText({ min: 0.1, max: 10, unit: 'm' }), '0.1 to 10 m');
  assert.equal(rangeText({ min: 1, max: 12, integer: true }), '1 to 12, whole number');
  assert.equal(rangeText({ min: 0.1, unit: 'm' }), 'At least 0.1 m');
  assert.equal(rangeText({ max: 3, unit: 'm' }), 'At most 3 m');
  assert.equal(rangeText({ integer: true }), 'Whole number');
  assert.equal(rangeText({}), '');
  assert.equal(shortRange({ min: 0.1, max: 10 }), '0.1–10');
  assert.equal(shortRange({ min: 2 }), '≥ 2'); assert.equal(shortRange({ max: 2 }), '≤ 2'); assert.equal(shortRange({ integer: true }), 'whole'); assert.equal(shortRange({}), '');
});

test('a draft is checked against the range, with the reason and the few characters for the box', () => {
  const p = { min: 0.1, max: 10, unit: 'm' };
  assert.deepEqual(validateDraft({ ...p, draft: '1.6' }), { ok: true, kind: 'ok', msg: '0.1 to 10 m', ghost: '0.1–10' });
  const above = validateDraft({ ...p, draft: '12' });
  assert.equal(above.ok, false); assert.equal(above.msg, 'Above 10 m. Allowed 0.1 to 10 m.'); assert.equal(above.ghost, 'max 10');
  const below = validateDraft({ ...p, draft: '0.01' });
  assert.equal(below.msg, 'Below 0.1 m. Allowed 0.1 to 10 m.'); assert.equal(below.ghost, 'min 0.1');
  assert.equal(validateDraft({ ...p, draft: '' }).msg, 'Enter a value.');
  assert.equal(validateDraft({ ...p, draft: 'abc' }).msg, 'Enter a number.');
  const whole = validateDraft({ min: 1, max: 12, integer: true, draft: '3.5' });
  assert.equal(whole.msg, 'Whole numbers only. Allowed 1 to 12.'); assert.equal(whole.ghost, 'whole');
  assert.equal(validateDraft({ draft: '-5', unit: 'm' }).ok, true);   // no range: anything numeric
});

test('a formula is anything but one number with a unit', () => {
  for (const plain of ['true', 'false', 'True', '1.6', '0.04 m', '-2', ' 25 mm ', '1e-3 m', '.5', '45 deg']) assert.equal(isFormula(plain), false, plain);
  for (const formula of ['tableLength / 40', '2 * w', 'inputs.length', '0.1 m + width', 'sin(a)']) assert.equal(isFormula(formula), true, formula);
  assert.equal(isFormula(''), false); assert.equal(isFormula(undefined), false);
});

test('the ghost text hides when the box is narrow or the typed value would run into it', () => {
  assert.equal(ghostFits(160, '1.6', '0.1–10'), true);
  assert.equal(ghostFits(80, '1', '0.1–10'), false);                // under 84 px: never
  assert.equal(ghostFits(120, '1234.5678', '0.1–10'), false);      // the value reaches the ghost
});
