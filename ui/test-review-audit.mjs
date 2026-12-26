// Review audit of 2026-12-19 (docs/audits/REVIEW_AUDIT_2026-12-19.md): the verdict line of Interference, Copy/Save CSV, the checklist profile, the ribbon.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { clashVerdict } from './src/clashReview.js';
import { analysisKindOf, readyToRun, requestOptions, resultCsv, resultTsv } from './src/analysisPanelModel.js';
import { profileRows, statusOf } from './src/reviewChecklist.js';
import { COMMAND_TABS } from './src/commandMap.js';

const cover = more => ({ coverage: { bodies: 4, pairs_checked: 6, candidate_pairs: 6, same_group_left_out: 0, reference_left_out: 0, clearance_m: 0, truncated: false, ...more } });

test('REV-004: green only when every pair was checked', () => {
  assert.equal(clashVerdict(cover(), 0, false).tone, 'clear');
  assert.match(clashVerdict(cover(), 0, false).text, /6 of 6 pairs.*Gaps were not looked at/);
  assert.equal(clashVerdict(cover({ truncated: true, pairs_checked: 40, candidate_pairs: 52 }), 0, false).tone, 'partial');
  assert.match(clashVerdict(cover({ same_group_left_out: 12 }), 0, false).text, /12 pairs inside one part not checked/);
  assert.equal(clashVerdict(cover({ bodies: 1 }), 0, false).tone, 'none');
  assert.equal(clashVerdict(cover({ clearance_m: 0.002 }), 0, false).text.includes('Gaps were not'), false);
  assert.equal(clashVerdict(cover(), 2, false), null);
});

test('REV-024: a result as CSV and as a pasteable table', () => {
  const result = { title: 'Proximity', summary: [['Pairs found', 2, ''], ['Note', 'a, b', '']], rows: [{ a: 'x', b: 'y', gap_m: 0.001, points_m: [[0, 0, 0]] }] };
  const csv = resultCsv(result);
  assert.match(csv, /^Proximity\nPairs found,2,\nNote,"a, b",\n\na,b,gap_m\nx,y,0.001\n$/);
  assert.equal(resultTsv({ title: 'T', summary: [['A', 1, 'm']] }).split('\n')[1], 'A\t1\tm');
});

test('REV-013/022: compare runs with nothing chosen; interference sends its sets', () => {
  assert.equal(readyToRun('compare', { against: 'bodies', a: '', b: '' }), true);
  assert.equal(readyToRun('compare', { against: 'bodies', a: 'x', b: '' }), false);
  const options = requestOptions('interference', { clearance_mm: 2, budget_seconds: 30, sets: true, setA: ['lid'], setB: [] });
  assert.deepEqual([options.sets, options.setA, options.setB, options.clearance], [true, ['lid'], [], 0.002]);
});

test('REV-020/021: the checklist opens from Inspect and its profile reads as rows', () => {
  assert.equal(analysisKindOf('inspect:checklist'), 'checklist');
  const rows = profileRows({ checks: { interference: { on: true, required: true, clearance_mm: 0.5 }, symmetry: { on: false, required: false } } });
  assert.deepEqual(rows[0], { name: 'interference', label: 'Interference', on: true, required: true, limit: { key: 'clearance_mm', label: 'mm clearance', value: 0.5 } });
  assert.equal(rows[1].limit, null);
  assert.equal(statusOf({ status: 'fail' }), 'open');
  assert.equal(statusOf({ status: 'skip' }), 'accepted');
});

test('REV-008/010/015/016: Review has one button per job', () => {
  const tab = id => COMMAND_TABS.find(item => item.id === id).panels.flatMap(panel => panel.commands);
  assert.ok(tab('model_check').some(command => command.action === 'inspect:checklist'));
  assert.ok(!['inspect', 'an_check', 'an_surface', 'model_check'].flatMap(tab).some(command => command.action === 'inspect:centre-of-mass'));
  assert.ok(!tab('drawing_check').some(command => command.action === 'export:geocheck'));
  assert.equal(tab('whatif').filter(command => command.action === 'parameters:table').length, 1);
  assert.equal(tab('view').filter(command => command.action === 'view:iso').length, 1);
});
