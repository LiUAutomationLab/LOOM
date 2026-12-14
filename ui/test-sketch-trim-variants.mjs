import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cornerTrim, readSketch, trimBetween, writeSketch } from './src/sketch/sketchModel.js';

const lines = model => model.items.filter(item => item.t === 'line');
const at = (model, name) => { const p = model.items.find(i => i.t === 'point' && i.name === name); return [Math.round(p.u * 1e6) / 1e6, Math.round(p.v * 1e6) / 1e6]; };
const ends = (model, name) => { const l = model.items.find(i => i.name === name); return [at(model, l.a), at(model, l.b)]; };

test('corner trim: two lines that cross are cut back to the corner on the clicked sides and joined', () => {
  const cross = readSketch(['point a -0.1 0', 'point b 0.1 0', 'point c 0 -0.1', 'point d 0 0.1', 'line h a b', 'line v c d']);
  const out = cornerTrim(cross, 'h', [-0.06, 0], 'v', [0, 0.06]);
  assert.deepEqual(ends(out, 'h'), [[-0.1, 0], [0, 0]]);
  assert.deepEqual(ends(out, 'v'), [[0, 0], [0, 0.1]]);
  const h = out.items.find(i => i.name === 'h'), v = out.items.find(i => i.name === 'v');
  assert.ok([h.a, h.b].some(name => [v.a, v.b].includes(name)), 'the lines share the corner point');
  assert.deepEqual(writeSketch(readSketch(writeSketch(out))), writeSketch(out));
});

test('corner trim: lines that stop short are lengthened to the corner', () => {
  const apart = readSketch(['point a 0 0', 'point b 0.05 0', 'point c 0.1 0.02', 'point d 0.1 0.1', 'line h a b', 'line v c d']);
  const out = cornerTrim(apart, 'h', [0.02, 0], 'v', [0.1, 0.06]);
  assert.deepEqual(ends(out, 'h'), [[0, 0], [0.1, 0]]);
  assert.deepEqual(ends(out, 'v'), [[0.1, 0], [0.1, 0.1]]);
});

test('corner trim: a shared corner point stays for the other line', () => {
  const frame = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.1 0.1', 'point e 0.05 -0.05', 'point f 0.05 0.05', 'line h a b', 'line g b c', 'line k e f']);
  const out = cornerTrim(frame, 'h', [0.02, 0], 'k', [0.05, 0.03]);
  assert.deepEqual(ends(out, 'g'), [[0.1, 0], [0.1, 0.1]], 'the other line at b is untouched');
  assert.deepEqual(ends(out, 'h'), [[0, 0], [0.05, 0]]);
});

test('corner trim: parallel lines, one line, and a non-line change nothing', () => {
  const par = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0 0.1', 'point d 0.1 0.1', 'line h a b', 'line g c d']);
  assert.equal(cornerTrim(par, 'h', [0.02, 0], 'g', [0.02, 0.1]), par);
  assert.equal(cornerTrim(par, 'h', [0.02, 0], 'h', [0.05, 0]), par);
  assert.equal(cornerTrim(par, 'h', [0.02, 0], 'nope', [0, 0]), par);
});

const bounded = () => readSketch(['point a 0 0', 'point b 0.3 0', 'point c 0.1 -0.1', 'point d 0.1 0.1', 'point e 0.2 -0.1', 'point f 0.2 0.1', 'line h a b', 'line v1 c d', 'line v2 e f', 'horizontal h']);

test('trim outside: between two bounds, the line outside them goes', () => {
  const out = trimBetween(bounded(), 'v1', 'v2', 'h', 'inside');
  const rest = lines(out).filter(l => !['v1', 'v2'].includes(l.name));
  assert.equal(rest.length, 1);
  assert.deepEqual(ends(out, rest[0].name), [[0.1, 0], [0.2, 0]]);
  assert.ok(out.items.some(i => i.t === 'horizontal' && i.refs[0] === rest[0].name), 'the level rule comes along');
});

test('trim inside: the span between the bounds goes, two pieces are left', () => {
  const out = trimBetween(bounded(), 'v1', 'v2', 'h', 'outside');
  const rest = lines(out).filter(l => !['v1', 'v2'].includes(l.name)).map(l => ends(out, l.name).flat().join()).sort();
  assert.deepEqual(rest, ['0,0,0.1,0', '0.2,0,0.3,0']);
});

test('trim between: a line that misses a bound, the bounds the same, or the edge as a bound change nothing', () => {
  const m = bounded();
  assert.equal(trimBetween(m, 'v1', 'v1', 'h', 'inside'), m);
  assert.equal(trimBetween(m, 'v1', 'h', 'h', 'inside'), m);
  const flat = readSketch(['point a 0 0', 'point b 0.3 0', 'point c 0 0.1', 'point d 0.3 0.1', 'point e 0.1 -0.1', 'point f 0.1 0.2', 'line h a b', 'line p c d', 'line v e f']);
  assert.equal(trimBetween(flat, 'p', 'v', 'h', 'inside'), flat);       // h is parallel to p: no crossing
});

const near = (got, want) => assert.ok(Math.hypot(got[0] - want[0], got[1] - want[1]) < 1e-6, `${got} vs ${want}`);
const arcEnds = (model, name) => { const k = model.items.find(i => i.name === name); return [at(model, k.a), at(model, k.b)]; };
const lineArc = () => readSketch(['point o 0 0', 'point a 0.05 0', 'point b 0 0.05', 'point p 0 0.03', 'point q 0.03 0.03', 'arc k o a b', 'line h p q']);

test('corner trim: a line and an arc meet at the corner nearer the clicks, on the clicked sides', () => {
  const out = cornerTrim(lineArc(), 'h', [0.01, 0.03], 'k', [0.025, 0.0433]);
  near(ends(out, 'h')[0], [0, 0.03]); near(ends(out, 'h')[1], [0.04, 0.03]);      // the line is lengthened to the arc
  near(arcEnds(out, 'k')[0], [0.04, 0.03]); near(arcEnds(out, 'k')[1], [0, 0.05]);      // the arc loses the part before the corner
  const h = out.items.find(i => i.name === 'h'), k = out.items.find(i => i.name === 'k');
  assert.ok([h.a, h.b].some(name => [k.a, k.b].includes(name)), 'joined at the corner');
  assert.deepEqual(writeSketch(readSketch(writeSketch(out))), writeSketch(out));
});

test('corner trim: clicking the other side of the arc keeps the other part', () => {
  const out = cornerTrim(lineArc(), 'h', [0.01, 0.03], 'k', [0.0495, 0.007]);
  near(arcEnds(out, 'k')[0], [0.05, 0]); near(arcEnds(out, 'k')[1], [0.04, 0.03]);
});

test('corner trim: two arcs share the corner; a circle changes nothing', () => {
  const two = readSketch(['point o 0 0', 'point a 0.05 0', 'point b 0 0.05', 'point o2 0.06 0', 'point a2 0.06 0.05', 'point b2 0.11 0', 'arc k o a b', 'arc m o2 b2 a2']);
  const out = cornerTrim(two, 'k', [0.045, 0.02], 'm', [0.015, 0.045]);
  assert.notEqual(out, two);
  const k = out.items.find(i => i.name === 'k'), m = out.items.find(i => i.name === 'm');
  assert.ok([k.a, k.b].some(name => [m.a, m.b].includes(name)), 'the arcs share the corner');
  const circle = readSketch(['point o 0 0', 'point a 0.05 0', 'point b 0 0.05', 'point c 0.01 0', 'circle k2 c 0.02', 'arc k o a b']);
  assert.equal(cornerTrim(circle, 'k2', [0.03, 0], 'k', [0.04, 0.03]), circle);
});

test('corner trim: an end that only a rule held leaves no stray point behind (21 Nov, in the app)', () => {
  // after Inside trim of a circle between a line and an upright: the arc starts on the line at p6, held there by `online p6 l1`
  const sketch = readSketch(['point p1 -60mm -50mm', 'point p2 30mm -50mm', 'line l1 p1 p2', 'horizontal l1', 'point p4 4mm -50mm', 'online p4 l1',
    'point p5 30mm -19.602632mm', 'point p6 -36mm -50mm', 'online p6 l1', 'arc k1 p4 p6 p5', 'line l2 p5 p2', 'vertical l2']);
  const out = cornerTrim(sketch, 'l1', [0.0, -0.05], 'k1', [-0.025, -0.08]);
  assert.notEqual(out, sketch);
  const l1 = out.items.find(i => i.name === 'l1'), k1 = out.items.find(i => i.name === 'k1');
  assert.deepEqual(at(out, l1.a), [-0.036, -0.05], 'the line is cut back to the corner');
  assert.equal(k1.a, l1.a, 'the arc starts at the line\'s new end');
  const text = writeSketch(out).join('\n');
  assert.ok(!/\bp6\b/.test(text), `no stray p6 or its online rule:\n${text}`);
  assert.ok(/online p4 l1/.test(text), 'the arc centre stays on the line');
});

test('corner trim of two arcs keeps the dimensions of an ellipse and a circle elsewhere in the sketch (a merge dropped major and minor)', () => {
  const model = readSketch([
    'point o 0mm 0mm', 'circle c1 o 25mm', 'dim diameter c1 #0',
    'point ec 100mm 0mm', 'ellipse e ec 40mm 15mm', 'dim major e #1', 'dim minor e #2',
    'point a1 0mm 100mm', 'point a2 90mm 100mm', 'point ac 45mm 70mm', 'arc k1 ac a1 a2',
    'point b1 50mm 120mm', 'point b2 60mm 60mm', 'point bc 20mm 90mm', 'arc k2 bc b1 b2',
  ], ['50 mm', '40 mm', '15 mm']);
  const out = cornerTrim(model, 'k1', [0.01, 0.1], 'k2', [0.05, 0.118]);
  assert.notEqual(out, model, 'the arcs were trimmed');
  assert.deepEqual(out.items.filter(i => i.t === 'dim').map(i => `${i.kind} ${i.edge}`), ['diameter c1', 'major e', 'minor e']);
  assert.deepEqual(out.dims, ['50 mm', '40 mm', '15 mm']);
});

test('extend by drag: an end shared with another line is detached, so the neighbour keeps its end', async () => {
  const { dragExtend } = await import('./src/sketch/sketchModel.js');
  const m = readSketch(['point a 0 0', 'point b 0.05 0', 'point c 0.05 0.1', 'point d 0.1 -0.05', 'point e 0.1 0.05', 'line h a b', 'line g b c', 'line w d e']);
  const out = dragExtend(m, 'h', [0.045, 0], [0.08, 0]);
  assert.notEqual(out, m);
  assert.deepEqual(ends(out, 'h'), [[0, 0], [0.1, 0]], 'the dragged line reaches the next shape');
  assert.deepEqual(ends(out, 'g'), [[0.05, 0], [0.05, 0.1]], 'the neighbour keeps its end');
  assert.deepEqual(writeSketch(readSketch(writeSketch(out))), writeSketch(out));
});
