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

// Optimise audit fixes (2026-12-18)
import { atRangeEnd, configurationOf, levels, margins, mergeRun, runTiming, shortlist, shownInput, startRange, inSi } from './src/optimize/optimizeModel.js';
assert.deepEqual(startRange({ minimum: 0.1, maximum: 100, default: 80, kind: 'real', declared: true }), [40, 100]);   // the search range stays inside the domain (OPT-010)
assert.deepEqual(startRange({ minimum: -1, maximum: 1, default: 0, kind: 'real', declared: false }), [-0.2, 0.2]);   // a default of 0 is not left out (OPT-011)
assert.ok(defaultStudy({ parameters: [{ id: 'z', label: 'z', default: 0, minimum: -1, maximum: 1, kind: 'real', declared: false }] }, 'a.mt').variables.length === 1);
assert.ok(studyProblems({ ...study, variables: [{ name: 'L', target: 'geometry_length', low: 0, high: 2000, kind: 'real' }] },
  { parameters: [{ ...info.parameters[0], declared: true }] }).some(p => p.includes('allowed')));
assert.deepEqual(levels({ kind: 'int', low: 2, high: 4 }), [2, 3, 4]);
assert.equal(doeCount({ variables: [{ kind: 'int', low: 2, high: 4 }, { kind: 'set', values: [1, 2] }], doe: { method: 'latin_hypercube', samples: 20 } }), 6);   // repeats are not built
assert.ok(studyProblems({ ...study, algorithm: { method: 'nsga2', budget: 6000 } }).some(p => p.includes('at most')));   // the budget cap (OPT-024)
const ch = { variables: [{ name: 'look', kind: 'choice', options: ['Light', 'Heavy'], target: 'configuration' }, { name: 's', kind: 'set', values: [3, 4] }], constraints: [{ response: 'h', op: '>=', value: 0.74, entered: 740, unit: 'mm' }], objectives: [{ response: 'f', goal: 'min' }] };
assert.equal(configurationOf(ch, { inputs: { look: 1 } }), 'Heavy');
assert.equal(shownInput(ch.variables[0], { inputs: { look: 0 } }), 'Light');
assert.deepEqual(designAssignments(ch, { inputs: { look: 1, s: 3 } }, { parameters: [] }), {});
const m = margins(ch, { outputs: { h: 0.70 } })[0];
assert.ok(m.broken && Math.abs(m.margin + 0.04) < 1e-12);                  // over the limit (OPT-051)
assert.equal(inSi(740, 'mm', 'm'), 0.74);
const two2 = { variables: [{ name: 'x', low: 0, high: 1 }], objectives: [{ response: 'a' }, { response: 'b' }] };
const dd = (id, a, b, x) => ({ id, status: 'ok', feasible: true, pareto_rank: 0, objectives: [a, b], outputs: { a, b }, inputs: { x } });
const front = [dd(1, 0, 10, 0.5), dd(2, 10, 0, 0.5), dd(3, 4, 4, 1)];
assert.equal(shortlist(front, two2)[0].design.id, 3);
assert.equal(shortlist(front, two2, { a: 3, b: 0.25 })[0].design.id, 1);     // weights move the pick (OPT-034)
assert.deepEqual(atRangeEnd(two2, front[2]), [{ name: 'x', end: 'upper' }]);   // OPT-033
const merged = mergeRun({ id: 'r', designs: [{ id: 1, pareto_rank: 0 }, { id: 2, pareto_rank: 0 }] }, { id: 'r', since: 2, designs: [{ id: 3, pareto_rank: 0 }], ranks: [1, 0, 0], feasible: [true, true, false] });
assert.deepEqual(merged.designs.map(x => [x.id, x.pareto_rank]), [[1, 1], [2, 0], [3, 0]]);   // OPT-022
assert.equal(runTiming({ budget: 10, count: 4, study: {}, designs: [1, 2, 3, 100].map(s => ({ status: 'ok', seconds: s })) }).each, 3);
console.log('audit fixes ok');

// OPT-040 / OPT-036: grouping, the map and the overlay's front
{
  const { clusters, frontOf, groupStrength, kmeans, scaled, silhouette, som } = await import('./src/optimize/groups.js');
  const blob = (cx, cy, n, seed) => Array.from({ length: n }, (_, i) => [cx + ((i * 7 + seed) % 5) * 0.01, cy + ((i * 3 + seed) % 5) * 0.01]);
  const rows = [...blob(0.1, 0.1, 10, 1), ...blob(0.9, 0.2, 10, 2), ...blob(0.5, 0.9, 10, 3)];
  const found = clusters(rows, 6, 7);
  assert.equal(found.k, 3);
  assert.ok(found.score > 0.8);
  for (const g of [0, 10, 20]) assert.ok(rows.slice(g, g + 10).every((_, i) => found.labels[g + i] === found.labels[g]));   // each blob is one group
  const even = Array.from({ length: 30 }, (_, i) => [(i % 6) / 5, Math.floor(i / 6) / 4]);
  assert.notEqual(groupStrength(clusters(even).score), 'clear');   // an even grid has no clear groups
  assert.equal(groupStrength(found.score), 'clear');
  assert.deepEqual(kmeans(rows, 3, 5).labels, kmeans(rows, 3, 5).labels);   // seeded
  assert.equal(silhouette(rows, rows.map(() => 0)), 0);
  const map = som(rows, { w: 4, h: 4, seed: 2 });
  assert.equal(map.hits.reduce((a, b) => a + b, 0), 30);
  assert.ok(new Set(map.best.slice(0, 10)).size <= 3 && map.best[0] !== map.best[20]);   // alike designs land together, unlike ones apart
  const sc = scaled([{ v: 2 }, { v: 4 }], ['v'], (d, k) => d[k]);
  assert.deepEqual(sc.rows, [[0], [1]]);
  const ds = [[1, 5], [2, 3], [3, 4], [4, 1]].map(([a, b], i) => ({ id: i, feasible: true, outputs: { m: a, s: b } }));
  assert.deepEqual(frontOf(ds, { response: 'm', goal: 'min' }, { response: 's', goal: 'min' }).map(d => d.id), [0, 1, 3]);
  assert.deepEqual(frontOf(ds, { response: 'm', goal: 'min' }, { response: 's', goal: 'max' }).map(d => d.id), [0]);
  console.log('groups, map and overlay front ok');
}

import { beforeRun, bestOf, designsCsv as csvOf, solvedBy } from './src/optimize/optimizeModel.js';
{ // the winner is named from Fitted only (optimization/fitted_check.py)
  const U = 'chk_structure_solid__max_displacement', study = { variables: [{ name: 'h' }], objectives: [{ response: 'm', goal: 'min' }], constraints: [{ response: U, op: '<=', value: 1 }], responses: ['m', U] };
  const designs = [1, 2, 3].map(id => ({ id, status: 'ok', feasible: true, violation: 0, objectives: [id], pareto_rank: id === 1 ? 0 : 1, inputs: { h: id }, outputs: { m: id, [U]: 0.5 } }));
  const row = (id, feasible) => ({ design: id, status: 'ok', feasible, violation: 0, objectives: [id], inputs: { h: id }, quick: { [U]: 0.5 }, fitted: { m: id, [U]: feasible ? 0.9 : 1.2 }, flags: [], broken: feasible ? [] : [U] });
  const run = { study, designs, fitted: { mode: 'best', state: 'done', winner: 2, order: [2, 1], rows: [row(1, false), row(2, true)], said: [] } };
  assert.deepEqual([bestOf(run).design.id, bestOf(run).by], [2, 'fitted']);
  assert.deepEqual([bestOf({ ...run, fitted: null }).design.id, bestOf({ ...run, fitted: null }).by], [1, 'quick']);
  assert.deepEqual(bestOf({ ...run, fitted: { ...run.fitted, winner: null } }), { design: null, by: 'none' });
  assert.deepEqual([1, 2, 3].map(id => solvedBy(run, id)), ['fitted', 'fitted', 'quick']);
  assert.match(csvOf(study, designs, run.fitted), /Quick only, not checked/);
  assert.equal(beforeRun({ mode: 'best', count: 3, coarse: [], minutes: 2, least: 1 }).ask, false);
  assert.equal(beforeRun({ mode: 'best', count: 3, coarse: [{ kind: 'wall', wall: 1, cube: 2 }], minutes: 2, least: 1 }).ask, true);
  assert.equal(beforeRun({ mode: 'best', count: 3, coarse: [], minutes: 20, least: 8, long: true }).ask, true);
  console.log('winner by Fitted ok');
}
