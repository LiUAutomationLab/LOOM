// Sketch faults of docs/audits/sketching-and-dimensioning-gaps-2026-12-13.xlsx, the editor's side of them: the sides of shapes kept as one
// statement (SK-031), the way an angle is measured (DM-006), offsets round fillets (SK-036), linked edges (SK-076, SK-078), region names (SK-101)
// and refused sketches asked for again (HS-012). The sketches are solved by the real solver.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { applySolved, edgesOf, editAngle, evalAngle, evalDimension, namedRegions, readSketch, removeSelected, setAngle,
  setDimension, trimEdge, writeSketch } from './src/sketch/sketchModel.js';
import { chainOrder, offsetStatement, transformSelected } from './src/sketch/sketchTools.js';
import { trimWithOptions } from './src/sketch/sketchGaps.js';
import { isLink, linkItems, linkRequest, writeLinked } from './src/sketch/linkedEdges.js';
import { solveOnce } from './src/sketch/solveOnce.js';

const root = resolve('..');
const PYTHON = [process.env.MT_PYTHON, process.env.PYTHON_PATH, resolve(root, '.venv/Scripts/python.exe'), resolve(root, '.venv/bin/python'), resolve(root, '../cadagent/.venv/Scripts/python.exe')].find(path => path && existsSync(path));
const solver = { skip: PYTHON ? false : 'no Python environment beside this checkout' };
// The answers for several sketches at once (starting Python is what takes the time); a refusal is { error }.
const PROGRAM = `import sys, json
from mtstudio.kernel.sketch import editor_state
out = []
for row in json.load(sys.stdin):
    try:
        out.append(editor_state(row["entities"], row["dims"], angles=row["angles"]))
    except Exception as failure:
        out.append({"error": str(failure)})
print(json.dumps(out))`;
function solveAll(models) {
  const rows = models.map(model => ({ entities: writeSketch(model), dims: model.dims.map(text => evalDimension(text)), angles: (model.angles || []).map(text => evalAngle(text)) }));
  const out = spawnSync(PYTHON, ['-c', PROGRAM], { input: JSON.stringify(rows), env: { ...process.env, PYTHONPATH: root }, encoding: 'utf8', timeout: 120000, maxBuffer: 1 << 28 });
  assert.equal(out.status, 0, out.stderr);
  return JSON.parse(out.stdout.trim().split('\n').pop());
}
const taken = (model, answer) => applySolved(model, answer.points, answer.radii, answer.ellipses, answer);
const near = (a, b, tol = 1e-6, text = '') => assert.ok(Math.abs(a - b) <= tol, `${text} ${a} is not ${b}`);
const open = (rows, dims = [], angles = []) => { const model = readSketch(rows, dims, angles), [answer] = solveAll([model]); assert.ok(answer.solved, JSON.stringify(answer.failed || answer.error)); return [taken(model, answer), answer]; };
const PLATE = ['line l1 O a', 'line l2 a b', 'line l3 b c', 'line l4 c O', 'horizontal l1', 'vertical l2', 'horizontal l3', 'vertical l4', 'dim distance O a 100mm', 'dim distance a b 60mm'];
const CORNERS = ['point a 100mm 0mm', 'point b 100mm 60mm', 'point c 0mm 60mm'];

test('SK-031: every side of a shape kept as one statement can be picked', solver, () => {
  const [model, answer] = open(['rectangle r O 60mm 30mm round 5mm', 'point p 100mm 0mm', 'point q 140mm 0mm', 'slot s p q 10mm']);
  const names = edgesOf(model).map(edge => edge.name);
  for (const name of Object.keys(answer.samples)) assert.ok(names.includes(name), `${name} is drawn and cannot be picked`);
  assert.ok(names.filter(name => name.startsWith('r.')).length >= 8);
  assert.deepEqual(writeSketch(model).filter(text => /^(rectangle|slot)/.test(text)).length, 2, 'the shapes stay one statement until a side is changed');
  assert.ok(!edgesOf({ ...model, items: model.items.filter(item => !/^rectangle/.test(item.text || '')) }).some(edge => edge.name.startsWith('r.')), 'a shape taken out takes its sides');
});

test('SK-031: a side trimmed, deleted or moved leaves the rest of the shape as it was', solver, () => {
  const [model] = open(['rectangle r O #0 30mm', 'point p 20mm -10mm', 'point q 20mm 40mm', 'line cut p q', 'fix p', 'fix q'], ['60 mm']);
  const cut = trimEdge(model, 'r.s1', 0.04, 0), gone = removeSelected(model, new Set(['e:r.s3'])), all = removeSelected(model, new Set(['e:r.s1', 'e:r.s2', 'e:r.s3', 'e:r.s4']));
  const kept = trimWithOptions(model, 'r.s1', 0.04, 0, null, { keepConstruction: true });
  assert.equal(trimWithOptions(model, 'nothing', 0, 0), model);
  assert.deepEqual(cut.dims, ['60 mm'], 'the width stays a size of the sketch');
  const moved = transformSelected(model, new Set(['e:r.s1', 'e:r.s2', 'e:r.s3', 'e:r.s4']), (u, v) => [u, v]);
  const [a, b, c, d, e] = solveAll([cut, gone, all, kept, moved]);
  for (const row of [a, b, c, d, e]) assert.ok(row.solved, JSON.stringify(row));
  const low = Object.entries(a.samples).filter(([, run]) => run.every(spot => Math.abs(spot[1]) < 1e-9)).flatMap(([, run]) => run.map(spot => spot[0]));
  near(Math.min(...low), 0); near(Math.max(...low), 0.02, 1e-6, 'the trimmed side ends at the cutter');
  near(a.points['r.p3'][0], 0.06); near(a.points['r.p3'][1], 0.03);
  assert.ok(!('r.s3' in b.samples) && 'r.s1' in b.samples && 'r.s2' in b.samples && 'r.s4' in b.samples);
  assert.deepEqual(Object.keys(c.samples), ['cut']); assert.deepEqual(all.dims, []);
  assert.ok(d.construction.length >= 1, 'what was cut stays as construction');
  assert.equal(Object.keys(e.samples).length, 5);
});

test('SK-031: deleting a side of a rounded rectangle takes the corners that were on it', solver, () => {
  const [model] = open(['rectangle r O 60mm 30mm round 5mm']), [answer] = solveAll([removeSelected(model, new Set(['e:r.s1']))]);
  assert.ok(answer.solved, JSON.stringify(answer)); assert.equal(Object.keys(answer.samples).length, 5);      // three sides, two corners
});

test('a size of a rectangle keeps its place when another dimension goes', () => {
  const model = readSketch(['line l O a', 'point a 10mm 0mm', 'dim distance O a #0', 'rectangle r O #1 #2', 'dim angle l @0', 'polar x @1'], ['10 mm', '60 mm', '30 mm'], ['5', '7']);
  const left = removeSelected(model, new Set(['e:l', 'r:2']));
  assert.deepEqual(left.dims, ['60 mm', '30 mm']); assert.ok(writeSketch(left).includes('rectangle r O #0 #1')); assert.deepEqual(left.angles, ['7']);
});

test('SK-036: an offset of a rounded plate follows its corners', solver, () => {
  const [model] = open([...CORNERS, ...PLATE, 'fillet f1 l1 l2 5mm', 'fillet f2 l2 l3 5mm', 'fillet f3 l3 l4 5mm', 'fillet f4 l4 l1 5mm']);
  assert.deepEqual(chainOrder(model, ['l2', 'f1', 'l1']).sort(), ['f1', 'l1', 'l2']);
  const made = offsetStatement(model, ['l1', 'l2', 'l3', 'l4'], '2 mm'), text = writeSketch(made).find(row => row.startsWith('offset'));
  for (const name of ['f1', 'f2', 'f3', 'f4']) assert.ok(text.split(' ').includes(name), text);
  const [answer] = solveAll([made]);
  assert.ok(answer.solved, JSON.stringify(answer.failed || answer.error));
  const run = Object.entries(answer.samples).filter(([name]) => name.startsWith('of1.')), xs = run.flatMap(([, spots]) => spots.map(spot => spot[0]));
  assert.equal(run.filter(([, spots]) => spots.length > 2).length, 4, 'four round corners');
  near(Math.abs(Math.max(...xs) - 0.1), 0.002, 1e-6);
});

test('DM-006: a line turns to the angle typed, from any angle to any angle', solver, () => {
  const starts = [10, 20, 45, 80, 100, 150, 170], ends = [5, 10, 45, 90, 120, 160, 175], jobs = [];
  for (const from of starts) for (const to of ends) for (const two of [false, true]) {
    const turn = from * Math.PI / 180;
    const rows = ['point a 60mm 0mm', 'line base O a', 'horizontal base', 'dim distance O a 60mm', `point p ${50 * Math.cos(turn)}mm ${50 * Math.sin(turn)}mm`, 'line l O p', 'dim distance O p 50mm', two ? `dim angle base l ${from}` : `dim angle l ${from}`];
    const model = readSketch(rows);
    const out = editAngle(model, model.items.findIndex(item => item.kind === 'angle'), String(to));
    assert.equal(writeSketch(readSketch(writeSketch(out))).join(), writeSketch(out).join());
    jobs.push({ from, to, two, out });
  }
  solveAll(jobs.map(job => job.out)).forEach((answer, index) => {
    const { from, to, two } = jobs[index], [u, v] = answer.points.p;
    assert.ok(answer.solved); near(Math.atan2(v, u) * 180 / Math.PI, to, 1e-4, `${from} to ${to}${two ? ' from a line' : ''}:`);
  });
});

test('DM-006: the way back is kept when the angle is typed again', solver, () => {
  let model = readSketch(['point p 47mm 17mm', 'point q 10mm 0mm', 'line l p q', 'fix p', 'dim distance p q 50mm']);      // runs back: 204 degrees, shown as 24
  model = setAngle(model, model.items.find(item => item.name === 'l'), null, '20');
  const again = editAngle(model, model.items.findIndex(item => item.kind === 'angle'), '130');
  assert.match(writeSketch(again).at(-1), /^dim angle l 130 back$/);
  const [one, two] = solveAll([model, again]);
  for (const [answer, degrees] of [[one, 20], [two, 130]]) { const [p, q] = [answer.points.p, answer.points.q]; near(Math.atan2(p[1] - q[1], p[0] - q[0]) * 180 / Math.PI, degrees, 1e-4); }
});

test('SK-101: the region statement takes the names of what is round it, and loses the ones that go', solver, () => {
  const rows = ['rectangle r O #0 60mm', 'point m 50mm -10mm', 'point n 50mm 70mm', 'line cut m n', 'fix m', 'fix n', 'region 80mm 30mm'];
  const [model] = open(rows, ['100 mm']), text = writeSketch(model).find(row => row.startsWith('region'));
  assert.match(text, /\b(left|right)\b.*\bcut\b/);
  const wide = setDimension(model, 0, '70 mm'), [small] = solveAll([wide]);
  assert.ok(small.solved && small.regions.length === 1, JSON.stringify(small.error || small.failed));      // the place (80, 30) is outside now
  const ring = small.regions[0][0], us = ring.map(spot => spot[0]);
  near(Math.min(...us), 0.05); near(Math.max(...us), 0.07);
  const gone = removeSelected(model, new Set(['e:cut'])), left = writeSketch(gone).find(row => row.startsWith('region'));
  assert.ok(left && !/\bcut\b/.test(left), left);
  assert.equal(namedRegions(model, { region_statements: [] }), model);
});

test('SK-076: every kind of linked statement is worked out before the sketch is solved', () => {
  for (const word of ['project', 'silhouette', 'intersect', 'include', 'face', 'spun']) assert.ok(isLink({ t: 'raw', text: `${word} r 1 ax` }), word);
  assert.ok(!isLink({ t: 'raw', text: 'rectangle r O 1 1' }));
  const { items } = readSketch(['point a 0 0', 'point b 0 0.1', 'axis ax a b', 'spun s 2 ax profile', 'project r 1', 'dim gap a r.e2 5mm', 'fix a']);
  assert.deepEqual(linkRequest(items, 'project r 1'), { statement: 'project r 0', names: ['r.e2'] });
  const spun = linkRequest(items, 'spun s 2 ax profile');
  assert.equal(spun.statement, 'spun s 0 ax profile'); assert.ok(spun.entities.includes('axis ax a b') && !spun.entities.some(text => /^(spun|project)/.test(text)));
});

test('SK-078: a linked statement is written with where its edges lie, when one of them is used', () => {
  const answer = { entities: ['point r.p1 0 0 fixed', 'point r.p2 0.1 0 fixed', 'line r.e1 r.p1 r.p2', 'construction r.e1'], statement: 'face r 0 was e1:line:p1:p2:0,0:50,0:100,0' };
  const linked = linkItems('face r 3', answer), circle = readSketch(['point c 50mm 30mm', 'circle k c 5mm']).items;
  assert.deepEqual(writeLinked([...linked, ...circle]).filter(text => text.startsWith('face')), ['face r 3']);
  const used = [...linked, ...circle, ...readSketch(['dim gap c r.e1 10mm']).items];
  assert.equal(writeLinked(used)[0], 'face r 3 was e1:line:p1:p2:0,0:50,0:100,0'); assert.equal(writeLinked(used).filter(text => /^(face|line|construction)/.test(text)).length, 1);
  assert.deepEqual(linkRequest(used, writeLinked(used)[0]), { statement: 'face r 0 was e1:line:p1:p2:0,0:50,0:100,0', names: ['r.e1'] });
});

test('HS-012: a refused sketch is not asked again until it changes; one the server never answered is, later', async () => {
  let clock = 0, asked = [];
  const ask = solveOnce(body => { asked.push(body); if (body === 'lost') throw new TypeError('Failed to fetch'); if (body === 'bad') return Promise.reject(new Error('too far')); return Promise.resolve(body); }, { now: () => clock, most: 3 });
  for (let i = 0; i < 500; i++) { assert.equal(await ask('bad'), null); clock += 60000; }
  assert.deepEqual(asked, ['bad']);
  assert.equal(await ask('good'), 'good'); assert.equal(await ask('lost'), null); assert.equal(await ask('lost'), null);
  assert.deepEqual(asked, ['bad', 'good', 'lost']);
  clock += 10000; await ask('lost'); assert.equal(asked.length, 4);
});
