import assert from 'node:assert/strict';
import test from 'node:test';
import { CHECKS, changedSince, checksOf, forgetCheck, offered, onlyMarks, placeOf, recordCheck, sayCheck, stampOf } from './src/checks/checksModel.js';
import { ACTION_KINDS } from './src/analysisPanelModel.js';
import { COMMAND_TABS } from './src/commandMap.js';

const t = (text, values = {}) => text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
const say = (kind, result) => sayCheck(kind, result, { t });
const clash = { no: 1, a: 'seat', b: 'arm', problem: 'overlap', state: 'open', at_m: [1, 2, 3], reach_m: 0.1 };

test('no overlaps is said only when every pair was checked', () => {
  const coverage = { pairs_checked: 65, candidate_pairs: 245 };
  assert.deepEqual(say('interference', { rows: [], truncated: true, coverage }), { line: 'None so far, 65 of 245 pairs checked', mark: undefined, findings: [] });
  assert.deepEqual([say('interference', { rows: [], coverage }).line, say('interference', { rows: [], coverage }).mark], ['No overlaps', 'good']);
});

test('accepted overlaps are not findings; the others name both parts', () => {
  const said = say('interference', { rows: [clash, { ...clash, no: 2, state: 'accepted' }], coverage: {} });
  assert.equal(said.mark, 'bad');
  assert.deepEqual(said.findings.map(row => [row.label, row.parts, row.no]), [['seat / arm', ['seat', 'arm'], 1]]);
});

test('faults and warnings of one part are one row', () => {
  const rows = [{ body: 'a', test: 'Valid shape', status: 'ok' }, { body: 'b', test: 'Tiny edges', status: 'warn' }, { body: 'b', test: 'Self-intersection', status: 'fail' }];
  const said = say('geometry', { rows });
  assert.equal(said.line, '1 fault, 1 warning');
  assert.deepEqual(said.findings.map(row => [row.label, row.title]), [['b', 'Self-intersection, Tiny edges']]);
  assert.equal(say('sheet-check', { rows: [{ part: 'a', check: 'bend radius', status: 'ok' }] }).mark, 'good');
});

test('a check that only gives a number gives no verdict', () => {
  const said = say('thickness', { rows: [{ body: 'a', min_thickness_m: 0.004 }, { body: 'b', min_thickness_m: 0.002 }] });
  assert.equal(said.mark, undefined);
  assert.equal(said.findings[0].label, 'b');
  assert.equal(say('draft', { rows: [{ body: 'a', class: 'straight' }], summary: [['Minimum draft', 1, 'deg']] }).mark, undefined);
});

test('results are kept by model and check, and can be taken off', () => {
  recordCheck('a.mt', 'geometry', { result: { rows: [] } });
  recordCheck('a.mt', 'measure', { result: {} });      // not a check
  assert.deepEqual([...checksOf('a.mt').keys()], ['geometry']);
  assert.equal(checksOf('b.mt').size, 0);
  assert.equal(checksOf('b.mt'), checksOf('c.mt'));    // the same empty list, or React would draw for ever
  forgetCheck('a.mt', 'geometry');
  assert.equal(checksOf('a.mt').size, 0);
});

test('a change of the text or of the shapes makes a result old', () => {
  const then = stampOf('x', [{ id: 'a', box: [0, 0, 0, 1, 1, 1] }]);
  assert.equal(changedSince(then, stampOf('x', [{ id: 'a', box: [0, 0, 0, 1, 1, 1] }])), false);
  assert.equal(changedSince(then, stampOf('y', [{ id: 'a', box: [0, 0, 0, 1, 1, 1] }])), true);
  assert.equal(changedSince(then, stampOf('x', [{ id: 'a', box: [0, 0, 0, 2, 1, 1] }])), true);
  assert.equal(changedSince(then, stampOf('x', [])), false);      // the 3D view is not on screen: nothing known
});

test('the camera goes to the place of a finding, else to its parts', () => {
  assert.deepEqual(placeOf({ at: [1, 2, 3], reach: 0.1 }, [], new Map()), { at: [1, 2, 3], radius: 0.1 });
  assert.deepEqual(placeOf({}, ['a', 'b'], new Map([['a', [0, 0, 0, 1, 1, 1]], ['b', [1, 0, 0, 3, 1, 1]]])).at, [1.5, 0.5, 0.5]);
  assert.equal(placeOf({}, ['c'], new Map()), null);
});

test('a click on one part marks that part only', () => {
  const result = { overlay: { markers: [{ at: [0, 0, 0], label: 'seat 2: faces 1 x 2' }, { at: [1, 0, 0], label: 'seat 21: faces 1 x 2' }] } };
  assert.deepEqual(onlyMarks(result, { parts: ['seat 2'] }).overlay.markers, [{ at: [0, 0, 0], label: '' }]);
  assert.equal(onlyMarks(result, { parts: ['arm'] }), result);
});

test('every check of the tab has a button in Analysis > Check', () => {
  const kinds = new Set(COMMAND_TABS.find(tab => tab.id === 'an_check').panels.flatMap(panel => panel.commands).map(command => ACTION_KINDS[command.action]));
  for (const [kind] of CHECKS) if (kind !== 'stability') assert.ok(kinds.has(kind), kind);      // Stability is a button of Measure, with a window of its own
});

test('only the checks that fit are offered, and not those with a result', () => {
  const fit = { checks: [{ kind: 'sheet-check', why: 'w', ask: true, text: '4 mm plate' }, { kind: 'thickness', why: 'w' }, { kind: 'unknown', why: 'w' }] };
  assert.deepEqual(offered(fit).map(row => row.label), ['Sheet check', 'Thickness']);
  assert.deepEqual(offered(fit, new Map([['thickness', {}]])).map(row => row.kind), ['sheet-check']);
  assert.deepEqual(offered({ checks: [] }), []);
  assert.equal(offered(undefined).length, CHECKS.length);      // a server that does not say: every check, as before
});

test('a check that does not fit gives no verdict', () => {
  assert.deepEqual(say('interference', { rows: [], coverage: {}, cannot: 'Needs two or more parts' }), { line: 'Needs two or more parts', findings: [] });
  assert.equal(say('sheet-check', { rows: [], ask: [{ part: 'a', text: 'b' }] }).mark, undefined);
  assert.equal(say('sheet-check', { rows: [] }).line, 'No sheet-metal parts');
  assert.equal(say('stability', { supported: true, inside: true }).mark, 'good');
  assert.equal(say('stability', { supported: true, inside: false }).line, 'Unstable');
});
