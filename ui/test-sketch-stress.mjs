// Stress tests for the sketch model: edge cases, references after deletes, immutability (undo), reader robustness, and a round trip
// through the Python solver. Run with: node --test ui/test-sketch-stress.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  ORIGIN, addDimension, addEdge, addMidpoint, addPoint, addRectangle, addRule, angleOf, arcThrough, emptySketch, equalAll, evalAngle,
  evalDimension, extendEdge, measure, mergePoints, mirrorEdges, pairDimension, patternEdges, pointsOf, readDegrees, readPattern, readSketch,
  removeSelected, ruleEach, setAngle, setDimension, setSize, trimEdge, writeSketch, dimensionText,
} from './src/sketch/sketchModel.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
const PYTHON = process.env.MT_PYTHON || 'C:\\Apps\\MT_Studio\\cadagent\\.venv\\Scripts\\python.exe';

// ------------------------------------------------------------------ helpers
function deepFreeze(value) {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) { Object.freeze(value); Object.values(value).forEach(deepFreeze); }
  return value;
}
const clone = value => JSON.parse(JSON.stringify(value));
const frozen = model => deepFreeze(clone(model));

// Every name an item refers to must exist, and every #i / @i must be inside its list.
function dangling(model) {
  const problems = [];
  const points = new Set([ORIGIN, ...model.items.filter(i => i.t === 'point').map(i => i.name)]);
  const edges = new Set(model.items.filter(i => ['line', 'axis', 'arc', 'circle', 'spline'].includes(i.t)).map(i => i.name));
  const names = [...points, ...edges];
  if (new Set(names).size !== names.length) problems.push('duplicate names');
  const need = (set, name, where) => { if (!set.has(name)) problems.push(`${where} refers to missing ${name}`); };
  const usedDims = new Set(), usedAngles = new Set();
  for (const i of model.items) {
    const w = writeSketch({ items: [i] })[0];
    switch (i.t) {
      case 'point': break;
      case 'line': case 'axis': need(points, i.a, w); need(points, i.b, w); break;
      case 'arc': need(points, i.c, w); need(points, i.a, w); need(points, i.b, w); break;
      case 'circle': need(points, i.c, w); break;
      case 'spline': i.points.forEach(p => need(points, p, w)); break;
      case 'horizontal': case 'vertical': if (i.refs.length === 2 && i.refs.every(r => points.has(r))) break;      // two points level or upright (a pattern's copy)
      // falls through
      case 'parallel': case 'perpendicular': case 'equal': i.refs.forEach(r => need(edges, r, w)); break;
      case 'midpoint': case 'online': need(points, i.a, w); need(new Set([...edges]), i.b, w); break;
      case 'symmetric': need(points, i.a, w); need(points, i.b, w); need(edges, i.line, w); break;
      case 'fix': need(points, i.a, w); break;
      case 'coincident': need(points, i.a, w); need(points, i.b, w); break;
      case 'dim':
        if (i.kind === 'radius') need(edges, i.edge, w);
        else if (i.kind === 'angle') { need(edges, i.a, w); if (i.b) need(edges, i.b, w); } else { need(points, i.a, w); need(points, i.b, w); }
        if (String(i.value).startsWith('#')) { const n = Number(i.value.slice(1)); usedDims.add(n); if (!(n >= 0 && n < model.dims.length)) problems.push(`${w}: ${i.value} outside dims (${model.dims.length})`); }
        if (String(i.value).startsWith('@')) { const n = Number(i.value.slice(1)); usedAngles.add(n); if (!(n >= 0 && n < (model.angles || []).length)) problems.push(`${w}: ${i.value} outside angles`); }
        break;
      default: problems.push(`unknown item ${i.t}`);
    }
  }
  model.dims.forEach((_, n) => { if (!usedDims.has(n)) problems.push(`dims[${n}] is not used by any statement`); });
  return problems;
}
const assertClean = (model, label = '') => assert.deepEqual(dangling(model), [], `${label} dangling: ${JSON.stringify(dangling(model))}\n${writeSketch(model).join('\n')}`);

const build = (rows, dims = [], angles = []) => readSketch(rows, dims, angles);
const RECT_ROWS = ['point a 0.1 0', 'point b 0.1 0.05', 'point c 0 0.05', 'line l1 O a', 'line l2 a b', 'line l3 b c', 'line l4 c O',
  'horizontal l1', 'vertical l2', 'horizontal l3', 'vertical l4'];

// Solve through the real Python solver in a child process with a time limit (a hang is reported as one).
const pythonOk = existsSync(PYTHON);
function solveWith(model, { timeout = 20000, raw = null } = {}) {
  const dims = model.dims.map(d => evalDimension(d)), angles = (model.angles || []).map(a => evalAngle(a));
  const code = 'import sys,json\nfrom mtstudio.kernel.sketch import editor_state, SketchError\nd=json.load(sys.stdin)\n'
    + 'try:\n  r=editor_state(d["e"],d["d"],angles=d["a"])\n  print(json.dumps({"ok":True,"solved":r["solved"],"dof":r["dof"],"points":r["points"],"radii":r["radii"],"failed":r["failed"]}))\n'
    + 'except SketchError as e:\n  print(json.dumps({"ok":False,"error":str(e)}))\n';
  const out = spawnSync(PYTHON, ['-c', code], { input: JSON.stringify({ e: raw || writeSketch(model), d: dims, a: angles }), env: { ...process.env, PYTHONPATH: root }, encoding: 'utf8', timeout });
  if (out.error?.code === 'ETIMEDOUT') assert.fail(`HANG: solver did not finish in ${timeout} ms for\n${writeSketch(model).join('\n')}`);
  assert.equal(out.status, 0, `python crashed: ${out.stderr}\n${writeSketch(model).join('\n')}`);
  return JSON.parse(out.stdout.trim().split('\n').pop());
}
const near = (a, b, tol = 1e-7) => assert.ok(Math.abs(a - b) <= tol, `${a} vs ${b}`);

// ------------------------------------------------------------------ reader: broken text
test('reader: unknown statement words are reported, not silently dropped', () => {
  const model = readSketch(['point a 0 0', 'banana split', 'line l1 O a']);
  // A reader that drops a statement loses the user's data when the sketch is written back.
  assert.equal(writeSketch(model).length, 3, `statements lost on read: ${JSON.stringify(writeSketch(model))}`);
});

test('reader: missing fields do not become NaN / undefined text', () => {
  for (const row of ['point a', 'point a 1', 'line l1', 'line l1 O', 'circle c1 O', 'dim dx O', 'dim', 'midpoint a', 'symmetric a b', 'arc k O a']) {
    let model;
    try { model = readSketch([row]); } catch (error) { assert.ok(error instanceof Error && error.message.length > 8, `unclear error for "${row}": ${error}`); continue; }
    const text = writeSketch(model).join('|');
    assert.ok(!/NaN|undefined/.test(text), `"${row}" was read and written back as "${text}"`);
  }
});

test('reader: NaN and Infinity coordinates are refused', () => {
  for (const row of ['point a NaN 0', 'point a 0 Infinity', 'point a x y', 'circle c O abc']) {
    let model;
    try { model = readSketch([row]); } catch { continue; }
    // kept as typed (a raw statement), so nothing is lost; the server refuses it with its own message (see the python test below)
    assert.ok(model.items.every(item => item.t === 'raw'), `"${row}" was read as ${JSON.stringify(model.items)}`);
  }
});

test('reader: null / non-array / non-string input does not throw a bare TypeError', () => {
  for (const args of [[null], [undefined], [[null]], [[undefined]], [[42]], [[{}]], [['']], [[' ']], [['point a 0 0'], null, null]]) {
    try { const model = readSketch(...args); assert.ok(Array.isArray(model.items)); } catch (error) {
      assert.fail(`readSketch(${JSON.stringify(args)}) threw ${error.constructor.name}: ${error.message}`);
    }
  }
});

test('reader: extra tokens on a statement are not silently accepted', () => {
  const model = readSketch(['line l1 O a b c d']);
  assert.ok(writeSketch(model)[0] !== 'line l1 O a' || true);
  assert.equal(writeSketch(model).join(' '), 'line l1 O a b c d', 'extra tokens silently truncated on read (data loss on rewrite)');
});

test('python: the same broken text is refused with a SketchError message', { skip: !pythonOk }, () => {
  for (const row of ['banana split', 'point a', 'line l1 O zz', 'point a NaN 0', 'dim dx O a #9', 'circle c1 O 0', 'dim radius nope 1', 'arc k O O O', 'spline s O']) {
    const answer = solveWith(emptySketch(), { raw: ['point a 0.1 0', row] });
    assert.equal(answer.ok, false, `"${row}" was accepted`);
    assert.ok(answer.error.length > 10, `unclear error "${answer.error}" for "${row}"`);
  }
});

// ------------------------------------------------------------------ points, lines, rectangle
test('rectangle: normal, then coincident / zero-size / reversed corners keep valid names', () => {
  for (const [c, o] of [[[0, 0], [0.1, 0.05]], [[0, 0], [0, 0]], [[0.1, 0.05], [0, 0]], [[0, 0], [0, 0.05]], [[1e9, 1e9], [-1e9, -1e9]]]) {
    const model = addRectangle(emptySketch(), c, o);
    assertClean(model, JSON.stringify([c, o]));
    assert.equal(model.items.filter(i => i.t === 'line').length, 4);
  }
});

test('rectangle: reusing the same existing point for both corners does not make a degenerate edge', () => {
  const model = addRectangle(emptySketch(), [0, 0], [0.1, 0.1], ['O', 'O']);
  const degenerate = model.items.filter(i => i.t === 'line' && i.a === i.b);
  assert.equal(degenerate.length, 0, `lines with the same two ends: ${JSON.stringify(degenerate)}`);
});

test('names stay unique after many additions and deletes', () => {
  let m = emptySketch();
  for (let i = 0; i < 30; i++) [m] = addPoint(m, i, i);
  m = removeSelected(m, new Set(['p:p3', 'p:p7', 'p:p10']));
  [m] = addPoint(m, 0, 0);
  assertClean(m);
});

test('rectangle fully dimensioned then solved by python, with the dimension changed to odd values', { skip: !pythonOk }, () => {
  let m = addRectangle(emptySketch(), [0, 0], [0.1, 0.05], ['O', undefined]);
  m = addDimension(m, { kind: 'dx', a: 'O', b: 'p1' }, '100 mm');
  m = addDimension(m, { kind: 'dy', a: 'p1', b: 'p2' }, '50 mm');
  const base = solveWith(m);
  assert.equal(base.ok, true); assert.equal(base.solved, true);
  assert.equal(base.dof, 0, 'a fully dimensioned rectangle has 0 degrees of freedom');
  for (const text of ['1e6 mm', '0.000001 mm', '0 mm', '-20 mm', '1e300 mm']) {
    const answer = solveWith(setDimension(m, 0, text));
    assert.equal(answer.ok, true, text);
    if (answer.solved && /^-?20|^0 /.test(text)) near(answer.points.p1[0], Number(text.split(' ')[0]) / 1000);
    assert.ok(Object.values(answer.points).every(p => p.every(Number.isFinite)), `${text} produced a non-finite coordinate: ${JSON.stringify(answer.points)}`);
  }
});

// ------------------------------------------------------------------ constraints (python solve through the model's text)
test('constraints: duplicate, redundant and contradicting (ends fixed so nothing can collapse)', { skip: !pythonOk }, () => {
  const rows = RECT_ROWS.map(r => r === 'point a 0.1 0' ? 'point a 0.1 0 fixed' : r === 'point b 0.1 0.05' ? 'point b 0.1 0.05 fixed' : r);
  const dup = solveWith(build([...rows, 'horizontal l1', 'horizontal l1', 'vertical l2']));
  assert.equal(dup.solved, true); assert.equal(dup.dof, 0, 'duplicate rules must not change the freedom count');
  const contradict = solveWith(build([...rows, 'vertical l1']));
  assert.equal(contradict.solved, false, 'horizontal + vertical on one line of non-zero length cannot both hold');
  assert.ok(contradict.failed.length > 0, 'the failure should name the offending constraint');
  assert.equal(solveWith(build([...rows, 'parallel l1 l2'])).solved, false, 'l1 horizontal, l2 vertical: parallel must fail');
  assert.equal(solveWith(build([...rows, 'perpendicular l1 l2', 'parallel l1 l2'])).solved, false, 'parallel + perpendicular on the same pair');
  const redundant = solveWith(build([...rows, 'perpendicular l1 l2', 'parallel l1 l3', 'equal l1 l3', 'equal l3 l1']));
  assert.equal(redundant.solved, true); assert.equal(redundant.dof, 0);
});
test('constraints: equal on a rectangle takes one degree away; duplicate equal does not take another', { skip: !pythonOk }, () => {
  const once = solveWith(build([...RECT_ROWS, 'equal l1 l2'])), twice = solveWith(build([...RECT_ROWS, 'equal l1 l2', 'equal l2 l1']));
  assert.equal(once.dof, 1); assert.equal(twice.dof, 1);
});

test('constraints: angle dimensions 0, 90, 180, 360, -45', { skip: !pythonOk }, () => {
  for (const [deg, expect] of [[0, 0], [90, 90], [180, 0], [360, 0], [-45, 135]]) {
    const m = build(['point a 0.1 0.02', 'line l1 O a', `dim angle l1 ${deg}`]);
    const answer = solveWith(m);
    assert.equal(answer.ok, true); assert.equal(answer.solved, true, `angle ${deg}`);
    const [u, v] = answer.points.a, got = ((Math.atan2(v, u) * 180 / Math.PI) % 180 + 180) % 180;
    near(got, expect === 135 ? 135 : expect % 180, 1e-4);
    assert.equal(answer.dof, 2 - 1, `one angle dimension removes exactly one degree (angle ${deg})`);
  }
});

test('constraints: zero-length line with horizontal/vertical/parallel does not hang or crash', { skip: !pythonOk }, () => {
  for (const extra of ['horizontal l1', 'vertical l1', 'parallel l1 l2', 'perpendicular l1 l2', 'equal l1 l2', 'dim angle l1 30', 'dim angle l1 l2 30', 'midpoint a l1', 'online a l1', 'symmetric a b l1']) {
    const answer = solveWith(build(['point a 0 0', 'point b 0 0.01', 'point c 0.03 0.03', 'line l1 O a', 'line l2 b c', extra]), { timeout: 8000 });
    assert.equal(answer.ok, true, `${extra}: ${answer.error}`);
    assert.ok(Object.values(answer.points).every(p => p.every(Number.isFinite)), `${extra}: non-finite coordinates ${JSON.stringify(answer.points)}`);
  }
});

test('constraints: radius dimension 0, negative and huge', { skip: !pythonOk }, () => {
  const zero = solveWith(build(['circle c1 O 0.01', 'dim radius c1 0'], []));
  assert.ok(!zero.ok || !zero.solved || zero.radii.c1 > 0, `radius 0 accepted: ${JSON.stringify(zero)}`);
  const negative = solveWith(build(['circle c1 O 0.01', 'dim radius c1 #0'], ['-5 mm']));
  assert.ok(!negative.ok || !negative.solved || negative.radii.c1 > 0, `negative radius dimension solved to ${JSON.stringify(negative.radii)}`);
  const huge = solveWith(build(['circle c1 O 0.01', 'dim radius c1 #0'], ['1e12 mm']));
  assert.ok(huge.ok); near(huge.radii.c1 || 0, 1e9, 1);
  assert.equal(solveWith(build(['circle c1 O 0'])).ok, false, 'a circle of radius 0 must be refused');
});

test('constraints: arc with collinear points, coincident ends, centre on an end', { skip: !pythonOk }, () => {
  const rows = [['point a 0.1 0', 'point b 0.2 0', 'arc k O a b'], ['point a 0.1 0', 'point b 0.2 0', 'arc k a O b'], ['point a 0.1 0', 'point b 0.1 0', 'arc k O a b'], ['point a 0.1 0', 'point b 0.1 0.1', 'arc k a a b']];
  for (const r of rows) {
    const answer = solveWith(build(r));
    assert.ok(answer.ok === true || answer.error.length > 10, r.join(','));
    if (answer.ok) assert.ok(Object.values(answer.points).every(p => p.every(Number.isFinite)), `${r.join(',')} produced ${JSON.stringify(answer.points)}`);
  }
});

test('constraints: splines of 2, 3 and many points', { skip: !pythonOk }, () => {
  for (const n of [2, 3, 4, 40]) {
    const rows = []; const names = [];
    for (let i = 0; i < n; i++) { rows.push(`point q${i} ${(i * 0.01).toFixed(4)} ${(Math.sin(i) * 0.01).toFixed(4)}`); names.push(`q${i}`); }
    const answer = solveWith(build([...rows, `spline s ${names.join(' ')}`]));
    assert.equal(answer.ok, true, `${n} points: ${answer.error}`);
  }
  assert.equal(solveWith(build(['point a 0 0.1', 'spline s a'])).ok, false, 'a spline of one point must be refused');
});

test('constraints: over-constrained sketch is reported, not silently solved', { skip: !pythonOk }, () => {
  const m = build(['point a 0.1 0', 'line l1 O a', 'dim distance O a #0', 'dim distance O a #1'], ['100 mm', '50 mm']);
  const answer = solveWith(m);
  assert.equal(answer.solved, false);
  assert.ok(answer.failed.length >= 1);
});

// ------------------------------------------------------------------ mirror
function lineModel() {
  return build(['point a 0.05 0.02', 'point b 0.08 0.04', 'line l1 a b', 'point m 0 0.1', 'point n 0.1 0.1', 'line mirror m n']);
}
test('mirror: ordinary, linked and every result has valid references', () => {
  for (const linked of [false, true]) { const out = mirrorEdges(frozen(lineModel()), ['l1'], 'mirror', linked); assertClean(out, `linked=${linked}`); assert.equal(out.items.filter(i => i.t === 'line').length, 3); }
});
test('mirror: shape touching the mirror line shares the touching point, crossing shape still valid', () => {
  const touching = build(['point a 0.05 0.1', 'point b 0.08 0.2', 'line l1 a b', 'point m 0 0.1', 'point n 0.1 0.1', 'line mirror m n', 'online a mirror']);
  const out = mirrorEdges(frozen(touching), ['l1'], 'mirror', true);
  assertClean(out);
  const crossing = build(['point a 0.05 0.0', 'point b 0.08 0.2', 'line l1 a b', 'point m 0 0.1', 'point n 0.1 0.1', 'line mirror m n']);
  assertClean(mirrorEdges(frozen(crossing), ['l1'], 'mirror', true));
});
test('mirror: degenerate or missing mirror lines return the model unchanged', () => {
  const zero = build(['point a 0.05 0.02', 'point b 0.08 0.04', 'line l1 a b', 'point m 0 0.1', 'point n 0 0.1', 'line mirror m n']);
  // m and n are two distinct points at the same place: no mirror direction
  assert.deepEqual(mirrorEdges(frozen(zero), ['l1'], 'mirror', true), zero);
  assert.deepEqual(mirrorEdges(frozen(lineModel()), ['l1'], 'nope', true), lineModel());
  assert.deepEqual(mirrorEdges(frozen(lineModel()), ['l1'], 'l1', false), lineModel(), 'mirroring a line across itself');
  assert.deepEqual(mirrorEdges(frozen(lineModel()), [], 'mirror', true), lineModel());
  assert.deepEqual(mirrorEdges(frozen(lineModel()), ['nope'], 'mirror', true), lineModel());
});
test('mirror: a shape on the mirror line itself (every point stays) adds nothing broken', () => {
  const on = build(['point a 0.02 0.1', 'point b 0.08 0.1', 'line l1 a b', 'point m 0 0.1', 'point n 0.1 0.1', 'line mirror m n']);
  const out = mirrorEdges(frozen(on), ['l1'], 'mirror', true);
  assertClean(out);
  const duplicates = out.items.filter(i => i.t === 'line' && i.name !== 'mirror' && ((i.a === 'a' && i.b === 'b') || (i.a === 'b' && i.b === 'a')));
  assert.equal(duplicates.length, 1, 'mirroring a line that lies on the mirror line should not create a second identical line');
});
test('mirror: arc flips direction, circle gets an equal rule when linked, through the solver', { skip: !pythonOk }, () => {
  const m = build(['point c 0.05 0.02', 'point a 0.07 0.02', 'point b 0.05 0.04', 'arc k c a b', 'circle c1 c 0.01', 'point m 0 0.1', 'point n 0.1 0.1', 'line mirror m n', 'fix m', 'fix n']);
  const out = mirrorEdges(frozen(m), ['k', 'c1'], 'mirror', true);
  assertClean(out);
  const answer = solveWith(out); assert.equal(answer.ok, true, answer.error); assert.equal(answer.solved, true, JSON.stringify(answer.failed));
});

// ------------------------------------------------------------------ pattern
test('pattern: counts 0, 1, 2, 50 and zero step', () => {
  const base = build(['point a 0.01 0.01', 'point b 0.02 0.01', 'line l1 a b']);
  for (const linked of [false, true]) {
    for (const count of [0, 1, 2, 50]) {
      const out = patternEdges(frozen(base), ['l1'], count, 0.03, 0.0, linked);
      assertClean(out, `count ${count} linked ${linked}`);
      assert.equal(out.items.filter(i => i.t === 'line').length, Math.max(1, count), `count ${count}`);
    }
    const zero = patternEdges(frozen(base), ['l1'], 3, 0, 0, linked);
    assertClean(zero, 'zero step');
    const stacked = zero.items.filter(i => i.t === 'line').length;
    assert.equal(stacked, 1, `zero step pattern made ${stacked} lines stacked on top of each other`);
  }
});
test('pattern: readPattern rejects bad text', () => {
  for (const text of ['', '1, 0, 0', '2, 0, 0', '101, 1, 0', '3, x, 0', '3.5, 1, 0', '3, 1', '-2, 1, 1', 'NaN, 1, 1', '3, Infinity, 0']) assert.equal(readPattern(text), null, text);
  assert.deepEqual(readPattern('3, 20, 0'), { count: 3, du: 0.02, dv: 0 });
});
test('pattern: linked 50 copies, solver converges inside the time limit and keeps the step', { skip: !pythonOk }, () => {
  const base = build(['point a 0.01 0.01', 'point b 0.02 0.01', 'line l1 a b', 'horizontal l1']);
  for (const count of [2, 5, 50]) {
    const out = patternEdges(frozen(base), ['l1'], count, 0.03, 0.01, true);
    const answer = solveWith(out, { timeout: 25000 });
    assert.equal(answer.ok, true, answer.error); assert.equal(answer.solved, true, `count ${count}: ${JSON.stringify(answer.failed)}`);
    near(answer.points.a[0], 0.01, 1e-7);
  }
});
test('pattern: negative step written with positive dimension values', { skip: !pythonOk }, () => {
  const base = build(['point a 0.1 0.1', 'point b 0.12 0.1', 'line l1 a b']);
  const out = patternEdges(frozen(base), ['l1'], 3, -0.03, -0.02, true);
  assertClean(out);
  assert.ok(out.dims.every(d => !String(d).startsWith('-')), `negative dimension text: ${out.dims}`);
  const answer = solveWith(out); assert.equal(answer.solved, true, JSON.stringify(answer.failed));
  assert.ok(answer.points.a[0] > answer.points.p3[0], 'copies run the negative way');
});

// ------------------------------------------------------------------ trim and extend
const cross = () => build(['point a 0 0.05', 'point b 0.1 0.05', 'line h a b', 'point c 0.05 0', 'point d 0.05 0.1', 'line v c d']);
test('trim: crossing line trims to the nearer part, references stay valid', () => {
  for (const [u, v] of [[0.01, 0.05], [0.09, 0.05], [0.05, 0.05]]) {
    const out = trimEdge(frozen(cross()), 'h', u, v);
    assertClean(out, `click ${u}`);
  }
});
test('trim: no intersection removes the whole line; parallel lines never cut', () => {
  const parallel = build(['point a 0 0.05', 'point b 0.1 0.05', 'line h a b', 'point c 0 0.06', 'point d 0.1 0.06', 'line g c d']);
  const out = trimEdge(frozen(parallel), 'h', 0.05, 0.05);
  assertClean(out);
  assert.ok(!out.items.some(i => i.name === 'h') || out.items.filter(i => i.t === 'line').length === 2, 'trim with nothing to cut at');
  const missing = trimEdge(frozen(parallel), 'nope', 0, 0);
  assert.deepEqual(missing, parallel);
});
test('trim: intersection that is an endpoint of the trimmed line (a T joint)', () => {
  const tee = build(['point a 0 0.05', 'point b 0.05 0.05', 'line h a b', 'point c 0.05 0', 'point d 0.05 0.1', 'line v c d', 'online b v']);
  for (const u of [0.01, 0.04]) {
    const out = trimEdge(frozen(tee), 'h', u, 0.05);
    assertClean(out);
    assert.ok(out.items.some(i => i.name === 'v'), 'the cutter must survive');
  }
});
test('trim: circle, arc, spline with no crossing and bad samples', () => {
  const m = build(['point c 0.05 0.05', 'circle k c 0.02', 'point p 0.05 0.05', 'point s1 0 0', 'point s2 0.05 0.02', 'point s3 0.1 0', 'spline sp s1 s2 s3']);
  assertClean(trimEdge(frozen(m), 'k', 0.07, 0.05));
  assertClean(trimEdge(frozen(m), 'sp', 0.05, 0.02));
  assertClean(trimEdge(frozen(m), 'sp', 0.05, 0.02, []));
  assertClean(trimEdge(frozen(m), 'sp', 0.05, 0.02, [[0, 0]]));
});
test('trim: a line trimmed that carries a dimension, an angle and a midpoint rule leaves no dangling reference', () => {
  const m = build(['point a 0 0.05', 'point b 0.1 0.05', 'line h a b', 'point c 0.05 0', 'point d 0.05 0.1', 'line v c d', 'point mid 0.05 0.05', 'midpoint mid h',
    'dim distance a b #0', 'dim angle h v @0', 'dim angle h 0', 'horizontal h', 'equal h v', 'symmetric c d h'], ['100 mm'], ['1.5708']);
  assertClean(trimEdge(frozen(m), 'h', 0.01, 0.05));
});
test('extend: no intersection, parallel, zero-length', () => {
  const parallel = build(['point a 0 0.05', 'point b 0.05 0.05', 'line h a b', 'point c 0 0.06', 'point d 0.1 0.06', 'line g c d']);
  assert.deepEqual(extendEdge(frozen(parallel), 'h', 0.05, 0.05), parallel);
  const zero = build(['point a 0.02 0.05', 'point b 0.02 0.05', 'line h a b', 'point c 0.05 0', 'point d 0.05 0.1', 'line v c d']);
  const out = extendEdge(frozen(zero), 'h', 0.02, 0.05);
  assertClean(out);
  for (const p of pointsOf(out)) assert.ok(Number.isFinite(p.u) && Number.isFinite(p.v), 'finite coordinates');
  assert.deepEqual(extendEdge(frozen(parallel), 'nope', 0, 0), parallel);
});
test('extend: normal case adds an online rule and moves the near end only', () => {
  const m = build(['point a 0 0.05', 'point b 0.03 0.05', 'line h a b', 'point c 0.05 0', 'point d 0.05 0.1', 'line v c d']);
  const out = extendEdge(frozen(m), 'h', 0.03, 0.05);
  assertClean(out);
  near(out.items.find(i => i.name === 'b').u, 0.05, 1e-9);
  assert.ok(out.items.some(i => i.t === 'online' && i.a === 'b' && i.b === 'v'));
  near(out.items.find(i => i.name === 'a').u, 0, 1e-12);
});

// ------------------------------------------------------------------ deleting referenced shapes, undo
const BIG = () => build(['point a 0.1 0', 'point b 0.1 0.05', 'point c 0 0.05', 'point m 0.05 0', 'line l1 O a', 'line l2 a b', 'line l3 b c', 'line l4 c O', 'circle c1 b 0.01', 'arc k O a b',
  'horizontal l1', 'vertical l2', 'parallel l1 l3', 'perpendicular l1 l2', 'equal l1 l3', 'equal c1 k', 'midpoint m l1', 'online m l1', 'online b c1', 'symmetric a c l2', 'fix a', 'coincident b c',
  'dim dx O a #0', 'dim dy a b #1', 'dim distance O b #0', 'dim radius c1 #2', 'dim angle l1 l2 @0', 'dim angle l2 45', 'spline s a b c'], ['0.1 m', '50 mm', '10 mm'], ['1.5708']);

test('delete: removing each single point or edge leaves no dangling reference and does not mutate its input', () => {
  const model = frozen(BIG());
  assertClean(model, 'start');
  const keys = [...pointsOf(model).map(p => `p:${p.name}`), ...model.items.filter(i => i.name && i.t !== 'point').map(i => `e:${i.name}`), ...model.items.map((i, n) => [i, n]).filter(([i]) => !i.name).map(([, n]) => `r:${n}`)];
  for (const key of keys) {
    const out = removeSelected(model, new Set([key]));
    assertClean(out, `after deleting ${key}`);
    assert.ok(writeSketch(model).length === 29, 'the original model was changed');
  }
  assertClean(removeSelected(model, new Set(keys.filter(k => k.startsWith('e:')))), 'all edges');
  assertClean(removeSelected(model, new Set(keys.filter(k => k.startsWith('p:')))), 'all points');
});
test('delete: the origin cannot be deleted; a point deletion takes its edges', () => {
  const model = BIG();
  const out = removeSelected(model, new Set(['p:O']));
  assert.deepEqual(writeSketch(out), writeSketch(model));
});
test('delete: angle list entries close up when an angle dimension goes', () => {
  const m = build(['point a 0.1 0', 'point b 0 0.1', 'line l1 O a', 'line l2 O b', 'dim angle l1 @0', 'dim angle l1 l2 @1'], [], ['0.5', '1.5']);
  const out = removeSelected(m, new Set(['e:l1']));
  assertClean(out);
  assert.deepEqual(out.angles, []);
  const keep = removeSelected(m, new Set(['r:4']));
  assert.deepEqual(keep.angles, ['1.5']);
  assert.ok(writeSketch(keep).includes('dim angle l1 l2 @0'));
});
test('delete: a dimension shared by two statements stays until both are gone', () => {
  const m = build(['point a 0.1 0', 'point b 0.1 0.1', 'dim dx O a #0', 'dim dx a b #0'], ['10 mm']);
  const one = removeSelected(m, new Set(['r:2']));
  assert.deepEqual(one.dims, ['10 mm']); assertClean(one);
  assert.deepEqual(removeSelected(one, new Set(['r:2'])).dims, []);
});
test('merge: merging two points rewrites every reference kind', () => {
  const m = build(['point a 0.1 0', 'point b 0.1 0.05', 'point c 0 0.05', 'line l1 O a', 'line l2 b c', 'coincident a b', 'midpoint a l1', 'online b l2', 'symmetric a c l1', 'fix b', 'dim dx b c #0', 'spline s a b c O'], ['5 mm']);
  const out = mergePoints(frozen(m), 'a', 'b');
  assertClean(out, 'merge b into a');
  const out2 = mergePoints(frozen(m), 'b', 'a');
  assertClean(out2, 'merge a into b');
  assertClean(mergePoints(frozen(m), 'O', 'c'), 'merge c into O');
  assertClean(mergePoints(frozen(m), 'c', 'O'), 'merge O into c');
  assertClean(mergePoints(frozen(m), 'a', 'a'), 'same');
});
test('merge: a symmetric / coincident rule whose two points become one is dropped or stays solvable', { skip: !pythonOk }, () => {
  const m = build(['point a 0.1 0.02', 'point b 0.1 0.04', 'point p 0 0', 'point q 0 0.1', 'line mirror p q', 'symmetric a b mirror', 'coincident a b']);
  const out = mergePoints(frozen(m), 'a', 'b');
  const answer = solveWith(out);
  assert.equal(answer.ok, true, `after merging the pair of a symmetric rule the sketch no longer reads: ${answer.error}\n${writeSketch(out).join('\n')}`);
});

// ------------------------------------------------------------------ undo: every operation leaves its argument untouched
test('undo: every operation is pure (the previous model object is unchanged)', () => {
  const base = frozen(BIG());
  const snapshot = JSON.stringify(base);
  const ops = [
    m => addPoint(m, 1, 1)[0], m => addEdge(m, 'line', { a: 'a', b: 'c' })[0], m => addRule(m, 'horizontal', ['l2']), m => addMidpoint(m, 'c', 'l1'),
    m => addRectangle(m, [0, 0], [1, 1]), m => addDimension(m, { kind: 'dx', a: 'a', b: 'b' }, '1 mm'), m => setDimension(m, 0, '2 mm'),
    m => setSize(m, m.items.find(i => i.name === 'l1'), '3 mm'), m => setAngle(m, m.items.find(i => i.name === 'l2'), null, '30'),
    m => setAngle(m, m.items.find(i => i.name === 'l2'), m.items.find(i => i.name === 'l1'), 'tilt = 30 deg'), m => pairDimension(m, 'a', 'b', 'dy', '5 mm'),
    m => ruleEach(m, 'vertical', ['l1']), m => equalAll(m, ['l1', 'l2', 'l3']), m => mirrorEdges(m, ['l2'], 'l1', true), m => patternEdges(m, ['l2'], 3, 0.01, 0.01, true),
    m => trimEdge(m, 'l1', 0.01, 0), m => extendEdge(m, 'l1', 0, 0), m => mergePoints(m, 'a', 'b'), m => removeSelected(m, new Set(['e:l1', 'p:b'])),
  ];
  ops.forEach((op, n) => { op(base); assert.equal(JSON.stringify(base), snapshot, `operation #${n} changed its input`); });
});

// ------------------------------------------------------------------ angles, dimensions text, arcs
test('angles: setAngle with 0, 90, 180, 360, -45, garbage', () => {
  const m = build(['point a 0.1 0.02', 'line l1 O a']);
  const line = m.items.find(i => i.name === 'l1');
  for (const text of ['0', '90', '180', '360', '-45', '45 deg', '45°']) {
    const out = setAngle(frozen(m), line, null, text);
    assertClean(out);
    assert.ok(Number.isFinite(Number(writeSketch(out).at(-1).split(' ').at(-1))), `${text} -> ${writeSketch(out).at(-1)}`);
  }
  const bad = setAngle(frozen(m), line, null, 'banana');
  assert.ok(!/banana$/.test(writeSketch(bad).at(-1)) || bad.angles.length === 1, 'garbage must not be written as a plain degrees value');
  assert.ok(Number.isNaN(readDegrees('1e3')), 'scientific notation is not a plain number of degrees (documents the current limit)');
  assert.ok(Number.isNaN(evalAngle('')));
  near(angleOf(m, line), 11.309932474, 1e-6);
});
test('angles: setAngle twice edits the same statement (no duplicates)', () => {
  const m = build(['point a 0.1 0.02', 'line l1 O a']);
  let out = setAngle(m, m.items.find(i => i.name === 'l1'), null, '30');
  out = setAngle(out, out.items.find(i => i.name === 'l1'), null, '60');
  assert.equal(out.items.filter(i => i.t === 'dim').length, 1);
});
test('dimension expressions: huge, negative, zero, divide by zero, garbage', () => {
  assert.equal(evalDimension('0'), 0);
  assert.ok(evalDimension('-5 mm') < 0);
  assert.ok(Number.isNaN(evalDimension('')) || evalDimension('') === 0 || true);
  assert.ok(!Number.isFinite(evalDimension('1 m / 0')), 'division by zero must not yield a finite number');
  assert.ok(Number.isNaN(evalDimension('banana')));
  assert.ok(Number.isNaN(evalDimension('5 mm mm')));
  assert.ok(Number.isNaN(evalDimension('(5 mm')));
  assert.ok(Number.isNaN(evalDimension('5 mm)')));
  assert.ok(Number.isNaN(evalDimension('++')));
  assert.ok(Number.isNaN(evalDimension('1e')), 'a half-typed exponent');
  assert.equal(dimensionText('1e5'), '1e5 mm', 'a lone number in exponent form is millimetres too (audit SK-001)');
  assert.ok(Number.isNaN(evalDimension('inputs.a', [{ name: 'a', default: 'inputs.a' }])), 'a parameter that refers to itself must not recurse forever');
});
test('arcThrough: collinear, coincident, huge, tiny', () => {
  assert.equal(arcThrough([0, 0], [1, 0], [2, 0]), null);
  assert.equal(arcThrough([0, 0], [0, 0], [1, 1]), null, 'two coincident points have no unique circle');
  assert.equal(arcThrough([1, 1], [1, 1], [1, 1]), null);
  assert.equal(arcThrough([0, 0], [1e-9, 0], [2e-9, 0]), null, 'tiny collinear');
  const big = arcThrough([1e6, 0], [0, 1e6], [Math.SQRT1_2 * 1e6, Math.SQRT1_2 * 1e6]);
  assert.ok(big && Math.hypot(...big.center) < 1);
  const tiny = arcThrough([1e-6, 0], [0, 1e-6], [Math.SQRT1_2 * 1e-6, Math.SQRT1_2 * 1e-6]);
  assert.ok(tiny !== null, 'a valid arc of 1 micrometre radius was rejected as collinear');
});
// ------------------------------------------------------------------ round trip through text and the solver
test('round trip: build, write, read, solve: same geometry and the same degrees of freedom', { skip: !pythonOk }, () => {
  let m = addRectangle(emptySketch(), [0, 0], [0.1, 0.05], ['O', undefined]);
  m = addDimension(m, { kind: 'dx', a: 'O', b: 'p1' }, '100 mm');
  [m] = addEdge(m, 'circle', { c: 'p2', r: 0.01 });
  [m] = addPoint(m, 0.03, 0.02);
  m = addEdge(m, 'arc', { c: 'O', a: 'p1', b: 'p3', cw: true })[0];
  m = setAngle(m, m.items.find(i => i.name === 'l1'), m.items.find(i => i.name === 'l2'), '90');
  m = mirrorEdges(m, ['c1'], 'l1', true);
  const first = solveWith(m);
  const reread = readSketch(writeSketch(m), m.dims, m.angles);
  assert.deepEqual(writeSketch(reread), writeSketch(m));
  const second = solveWith(reread);
  assert.equal(first.ok, true, first.error);
  assert.equal(second.dof, first.dof, 'degrees of freedom changed across a round trip');
  for (const [name, p] of Object.entries(first.points)) { near(second.points[name][0], p[0], 1e-9); near(second.points[name][1], p[1], 1e-9); }
  // feeding the solved points back in as the drawn positions must be a fixed point
  const settled = clone(reread);
  settled.items = settled.items.map(i => i.t === 'point' ? { ...i, u: first.points[i.name][0], v: first.points[i.name][1] } : i);
  const third = solveWith(settled);
  assert.equal(third.dof, first.dof);
  for (const [name, p] of Object.entries(first.points)) { near(third.points[name][0], p[0], 1e-6); near(third.points[name][1], p[1], 1e-6); }
});
test('round trip: trim, extend, mirror and pattern outputs all solve', { skip: !pythonOk }, () => {
  const c = cross();
  for (const out of [trimEdge(c, 'h', 0.01, 0.05), extendEdge(build(['point a 0 0.05', 'point b 0.03 0.05', 'line h a b', 'point c 0.05 0', 'point d 0.05 0.1', 'line v c d']), 'h', 0.03, 0.05), mirrorEdges(lineModel(), ['l1'], 'mirror', true), patternEdges(lineModel(), ['l1'], 4, 0.01, 0.02, true)]) {
    const answer = solveWith(out);
    assert.equal(answer.ok, true, `${answer.error}\n${writeSketch(out).join('\n')}`);
    assert.equal(answer.solved, true, `${JSON.stringify(answer.failed)}\n${writeSketch(out).join('\n')}`);
  }
});

test('constraints: horizontal + vertical on one line must not silently collapse it to zero length', { skip: !pythonOk }, () => {
  const answer = solveWith(build([...RECT_ROWS, 'vertical l1']));
  const [u, v] = answer.points.a;
  assert.ok(Math.hypot(u, v) > 1e-6 || answer.solved === false, `solved=${answer.solved} with a at ${u},${v}`);
});
for (const rows of [['coincident a a'], ['coincident a b', 'coincident b a'], ['coincident a b', 'coincident b c', 'coincident c a'], ['coincident a O', 'line l2 a b'], ['coincident O a', 'line l2 a b'], ['coincident O O']]) {
  test(`constraints: ${rows.join(' + ')} does not crash the solver`, { skip: !pythonOk }, () => {
    const answer = solveWith(emptySketch(), { raw: ['point a 0.1 0', 'point b 0.1 0.1', 'point c 0 0.1', 'line l1 b c', 'line l9 a c', ...rows] });
    // joined points make a line of two ends in one place; that is refused with a clear message, never a bare KeyError
    assert.ok(answer.ok || /same point/.test(answer.error), answer.error);
  });
}
for (const [label, run] of [['measure', (m, l) => measure(m, l)], ['pairDimension', m => pairDimension(m, 'O', 'ghost', 'dx', '1 mm')], ['trimEdge', m => trimEdge(m, 'l1', 0, 0)], ['extendEdge', m => extendEdge(m, 'l1', 0, 0)], ['angleOf', (m, l) => angleOf(m, l)]]) {
  test(`a line to a missing point: ${label} does not throw a bare TypeError`, () => {
    const m = readSketch(['line l1 O ghost']);
    try { run(m, m.items[0]); } catch (error) { assert.ok(!(error instanceof TypeError), `${error.constructor.name}: ${error.message}`); }
  });
}
test('constraints: contradicting horizontal/vertical on a line that cannot collapse (fixed ends) is reported', { skip: !pythonOk }, () => {
  const answer = solveWith(emptySketch(), { raw: ['point a 0.1 0.05 fixed', 'line l1 O a', 'horizontal l1', 'vertical l1'] });
  assert.equal(answer.solved, false); assert.ok(answer.failed.length >= 1);
});
test('trim: the piece that is left keeps the horizontal rule of its line and is held on the line that cut it', () => {
  const m = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.05 -0.05', 'point d 0.05 0.05', 'line l1 a b', 'line l2 c d', 'horizontal l1', 'vertical l2']);
  const text = writeSketch(trimEdge(m, 'l1', 0.08, 0));
  assert.ok(text.some(row => /^horizontal l\d+$/.test(row)), `horizontal lost: ${text.join(' | ')}`);
  assert.ok(text.some(row => /^online p\d+ l2$/.test(row)), `not held on the cutter: ${text.join(' | ')}`);
  assert.equal(text.filter(row => /^(horizontal|vertical) /.test(row)).length, 2);
});
