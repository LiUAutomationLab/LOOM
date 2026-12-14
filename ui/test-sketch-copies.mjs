import assert from 'node:assert/strict';
import { mirrorEdges, patternEdges, readPattern, readSketch, writeSketch } from './src/sketch/sketchModel.js';

const round6 = p => p.map(x => Math.round(x * 1e6) / 1e6);
const pointOf = (model, name) => { const p = model.items.find(i => i.t === 'point' && i.name === name); return [p.u, p.v]; };

// a triangle to the right of an upright centre line, mirrored in it
const tri = readSketch(['point a 0.05 0.02', 'point b 0.05 0.06', 'point c 0.08 0.04', 'line l1 a b', 'line l2 b c', 'line l3 c a',
  'point m 0 -0.1', 'point n 0 0.1', 'axis ax m n', 'vertical ax', 'vertical l1']);
const mirrored = mirrorEdges(tri, ['l1', 'l2', 'l3'], 'ax');
const lines = mirrored.items.filter(i => i.t === 'line');
assert.equal(lines.length, 6);
const copy = lines[3];
assert.deepEqual([pointOf(mirrored, copy.a), pointOf(mirrored, copy.b)].map(round6), [[-0.05, 0.02], [-0.05, 0.06]]);
assert.ok(mirrored.items.some(i => i.t === 'vertical' && i.refs.join() === copy.name), 'an upright edge stays upright in an upright mirror');
assert.deepEqual(writeSketch(readSketch(writeSketch(mirrored))), writeSketch(mirrored));

// a point on the mirror line is shared, not doubled
const onLine = readSketch(['point a 0 0.02', 'point b 0.05 0.06', 'line l1 a b', 'point m 0 -0.1', 'point n 0 0.1', 'axis ax m n']);
const joined = mirrorEdges(onLine, ['l1'], 'ax');
assert.equal(joined.items.filter(i => i.t === 'point').length, 5, 'one new point: the shared one is reused');
assert.equal(joined.items.filter(i => i.t === 'line' && (i.a === 'a' || i.b === 'a')).length, 2);

// a mirrored arc turns the other way; a circle keeps its radius
const round = mirrorEdges(readSketch(['point c 0.05 0.05', 'point a 0.07 0.05', 'point b 0.05 0.07', 'arc k1 c a b', 'circle c1 c 0.01',
  'point m 0 -0.1', 'point n 0 0.1', 'axis ax m n']), ['k1', 'c1'], 'ax');
assert.equal(round.items.filter(i => i.t === 'arc').pop().cw, true);
assert.equal(round.items.filter(i => i.t === 'circle').pop().r, 0.01);

// a mirror line at an angle turns horizontal rules off: they would no longer hold
const slanted = readSketch(['point a 0.05 0 ', 'point b 0.1 0', 'line l1 a b', 'horizontal l1', 'point m 0 0', 'point n 0.1 0.1', 'axis ax m n']);
const turned = mirrorEdges(slanted, ['l1'], 'ax');
assert.equal(turned.items.filter(i => i.t === 'horizontal').length, 1);

// the mirror line cannot be among the shapes, and an unknown line does nothing
assert.equal(mirrorEdges(tri, ['ax'], 'ax'), tri);
assert.equal(mirrorEdges(tri, ['l1'], 'nothing'), tri);

// a pattern: three in all, a step apart, rules copied, and it reads back
const row = patternEdges(readSketch(['point a 0 0', 'point b 0.01 0', 'line l1 a b', 'horizontal l1']), ['l1'], 3, 0.02, 0.005);
assert.equal(row.items.filter(i => i.t === 'line').length, 3);
assert.equal(row.items.filter(i => i.t === 'horizontal').length, 3);
const last = row.items.filter(i => i.t === 'line').pop();
assert.deepEqual([pointOf(row, last.a), pointOf(row, last.b)].map(round6), [[0.04, 0.01], [0.05, 0.01]]);
assert.deepEqual(writeSketch(readSketch(writeSketch(row))), writeSketch(row));

assert.deepEqual(readPattern('3, 20, 0'), { count: 3, du: 0.02, dv: 0 });
assert.deepEqual(readPattern('4 0 -15'), { count: 4, du: 0, dv: -0.015 });
for (const bad of ['', '1, 20, 0', '3, 0, 0', '3, 20', 'x, 1, 2', '2.5, 1, 1', '101, 1, 1']) assert.equal(readPattern(bad), null, bad);

console.log('sketch copies ok');
