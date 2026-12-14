import assert from 'node:assert/strict';
import { bestSoFar, defaultStudy, designClass, niceTicks, pearson, studyProblems } from './src/optimize/optimizeModel.js';

const info = { parameters: [
  { id: 'geometry_length', label: 'length', default: 8, minimum: 0.001, maximum: 1000, kind: 'real' },
  { id: 'geometry_run_count', label: 'run count', default: 8, minimum: 2, maximum: 64, kind: 'int' }] };
const study = defaultStudy(info, 'a.mt');
assert.equal(study.variables[0].low, 4);                    // a huge declared domain is narrowed around the default
assert.equal(study.variables[0].high, 12);
assert.equal(study.variables[1].name, 'run_count');         // names become identifiers
assert.equal(study.variables[1].kind, 'int');
assert.deepEqual(studyProblems(study), []);
assert.ok(studyProblems({ ...study, variables: [{ name: '1x', low: 2, high: 1 }] }).length >= 2);
assert.ok(studyProblems({ ...study, objectives: [] }).some(p => p.includes('objective')));

assert.equal(pearson([1, 2, 3, 4], [2, 4, 6, 8]), 1);
assert.ok(Math.abs(pearson([1, 2, 3, 4], [8, 6, 4, 2]) + 1) < 1e-12);
assert.equal(pearson([1, 1, 1], [1, 2, 3]), null);          // constant column has no correlation
assert.deepEqual(niceTicks(0, 10, 5), [0, 2, 4, 6, 8, 10]);

const ok = (v, feasible = true) => ({ status: 'ok', feasible, outputs: { f: v }, pareto_rank: 0 });
assert.deepEqual(bestSoFar([ok(5), ok(3, false), ok(4), ok(9)], 'f', 'min'), [5, 5, 4, 4]);
assert.deepEqual(bestSoFar([ok(5), ok(7)], 'f', 'max'), [5, 7]);
assert.equal(designClass({ status: 'error' }), 'failed');
assert.equal(designClass(ok(1, false)), 'infeasible');
assert.equal(designClass(ok(1)), 'front');
console.log('optimize model ok');

import { designAssignments } from './src/optimize/optimizeModel.js';
const s2 = { variables: [{ name: 'L', target: 'geometry_length', kind: 'real' }, { name: 'n', target: 'geometry_run_count', kind: 'int' }] };
const i2 = { parameters: [{ id: 'geometry_length', label: 'length', unit: 'm' }, { id: 'geometry_run_count', label: 'runCount', unit: '' }] };
assert.deepEqual(designAssignments(s2, { inputs: { L: 2.123456789, n: 7.4 } }, i2), { length: '2.12346 m', runCount: '7' });
console.log('assignments ok');

import { bestDesign } from './src/optimize/optimizeModel.js';
const d = (id, objectives, feasible = true) => ({ id, status: 'ok', feasible, objectives });
const one = { objectives: [{}] }, two = { objectives: [{}, {}] };
assert.equal(bestDesign([d(1, [5]), d(2, [3]), d(3, [1], false)], one).id, 2);          // an infeasible design never wins
assert.equal(bestDesign([d(1, [0, 10]), d(2, [10, 0]), d(3, [3, 3])], two).id, 3);      // a balanced trade-off beats the extremes
assert.equal(bestDesign([d(1, [1], false)], one), null);
console.log('best design ok');

import { trendText } from './src/optimize/optimizeModel.js';
import { designsCsv, doeCount, exportName, responseNames, sensitivity, sourceLabel, totalDesigns } from './src/optimize/optimizeModel.js';
import { runReport } from './src/optimize/report.js';
const st = { name: 'Light <table>', variables: [{ name: 'a', low: 0, high: 1, kind: 'real', target: 'pa' }, { name: 'b', low: 0, high: 1, kind: 'real', target: 'pb' }, { name: 'c', low: 0, high: 1, kind: 'real', target: 'pc' }],
  responses: ['f'], derived: [], objectives: [{ response: 'f', goal: 'min' }], constraints: [{ response: 'f', op: '>=', value: 0.2 }],
  doe: { method: 'central_composite', samples: 5, seed: 1 }, algorithm: { method: 'none', budget: 50, population: 8, seed: 1 } };
assert.equal(doeCount(st), 15);                                             // 8 corners + 6 face centres + the centre
assert.equal(totalDesigns(st), 15);                                         // a DOE-only study adds nothing
assert.equal(doeCount({ ...st, doe: { method: 'full_factorial', samples: 30 } }), 27);
assert.equal(totalDesigns({ ...st, doe: { method: 'sobol', samples: 16 }, algorithm: { method: 'simplex', budget: 50 } }), 66);
assert.ok(studyProblems({ ...st, algorithm: { method: 'simplex' }, objectives: [{}, {}] }).some(p => p.includes('one objective')));
assert.deepEqual(['doe', 'verify', 'optimiser'].map(kind => sourceLabel({ kind, generation: 3 })), ['DOE', 'Check', 'Gen 3']);

// f depends strongly on a, weakly on b, not at all on c (a deterministic space-filling sample)
const pts = Array.from({ length: 60 }, (_, i) => ({ a: (i * 0.618034) % 1, b: (i * 0.414214) % 1, c: (i * 0.732051) % 1 }));
const run = { id: '20260101-120000', state: 'done', started: 10, finished: 52, study: st,
  designs: pts.map((p, i) => { const f = 4 * p.a - 0.6 * p.b; return { id: i + 1, kind: i < 40 ? 'doe' : 'optimiser', generation: i < 40 ? 0 : 1, status: 'ok', feasible: f >= 0.2, pareto_rank: i === 7 ? 0 : 2, inputs: p, outputs: { f, out_load: 2 }, objectives: [f], violation: Math.max(0, 0.2 - f) }; }) };
run.designs.push({ id: 61, kind: 'verify', generation: 0, status: 'error', feasible: false, pareto_rank: null, inputs: { a: 1, b: 1, c: 1 }, outputs: {}, objectives: [null], error: 'no "geometry", sorry' });
const sens = sensitivity(st, run.designs, 'f');
assert.deepEqual(sens.rows.map(r => r.name), ['a', 'b', 'c']);                // ranked strongest first
assert.ok(sens.rows[0].share > 0.85 && sens.rows[0].change > 3);            // a explains nearly everything, and f rises with it
assert.ok(sens.rows[1].change < 0);                                         // f falls as b rises
assert.ok(sens.rows[2].share < 0.05);                                       // an input with no effect scores about zero
assert.equal(sens.count, 60);
assert.ok(trendText(sens.rows[0]).startsWith('rises by about'));
assert.equal(trendText(sens.rows[2]), 'no clear effect');
assert.equal(trendText({ share: 0.4, steady: false, change: 1 }), 'goes up and down (see the curve)');   // no direction is claimed for a wavering effect
assert.equal(sensitivity(st, run.designs.slice(0, 4), 'f'), null);          // too few designs to say anything
assert.ok(responseNames(st, { responses: [{ name: 'mass_kg' }] }, run.designs).includes('out_load'));   // a number from a model output port

const csv = designsCsv(st, run.designs).split('\r\n');
assert.equal(csv[0], 'design,source,generation,status,class,feasible,pareto_rank,a,b,c,f,out_load,error');
assert.equal(csv.length, 63);                                               // header, 61 designs, final newline
assert.ok(csv[1].startsWith('1,DOE,0,ok,'));
assert.ok(csv[61].endsWith(',1,1,1,,,"no ""geometry"", sorry"'));           // empty cells for missing numbers; quotes doubled
assert.equal(exportName('User Library/Table/SimpleTable.mt', st, run.id), 'SimpleTable-Light_table-20260101-120000');

const html = runReport({ run, info: { parameters: [{ id: 'pa', label: 'length', unit: 'm' }] }, modelName: 'Table.mt', now: new Date(Date.UTC(2026, 0, 2, 3, 4)) });
assert.ok(html.startsWith('<!doctype html>'));
assert.ok(html.includes('Light &lt;table&gt;') && !html.includes('Light <table>'));   // names are escaped
for (const text of ['Central composite', 'none (DOE only)', 'Minimise f', 'f ≥ 0.2', 'Best design', 'Sensitivity', 'what-if design(s)', '2026-01-02 03:04', 'The run took 42 s'])
  assert.ok(html.includes(text), text);
assert.ok(!/NaN|undefined/.test(html));
console.log('sensitivity, csv and report ok');
