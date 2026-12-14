// Sketch pattern options (SolidCraft row SC256): a second direction (a grid), the original's place in the row, reversed steps.
import assert from 'node:assert/strict';
import { patternEdges, readPattern, readSketch, writeSketch } from './src/sketch/sketchModel.js';

const round6 = x => Math.round(x * 1e6) / 1e6;
const base = ['point a 0 0', 'point b 0.01 0', 'line l1 a b'];
const starts = model => model.items.filter(i => i.t === 'line').map(line => { const p = model.items.find(i => i.t === 'point' && i.name === line.a); return [round6(p.u), round6(p.v)]; }).sort((p, q) => p[0] - q[0] || p[1] - q[1]);

for (const linked of [false, true]) {
  const grid = patternEdges(readSketch(base), ['l1'], 3, 0.02, 0, linked, { count2: 2, du2: 0, dv2: 0.015 });
  assert.deepEqual(starts(grid), [[0, 0], [0, 0.015], [0.02, 0], [0.02, 0.015], [0.04, 0], [0.04, 0.015]], `grid linked=${linked}`);
  const centred = patternEdges(readSketch(base), ['l1'], 3, 0.02, 0, linked, { align: 'centre' });
  assert.deepEqual(starts(centred), [[-0.02, 0], [0, 0], [0.02, 0]], `centre linked=${linked}`);
  const right = patternEdges(readSketch(base), ['l1'], 3, 0.02, 0, linked, { align: 'right' });
  assert.deepEqual(starts(right), [[-0.04, 0], [-0.02, 0], [0, 0]], `right linked=${linked}`);
  const back = patternEdges(readSketch(base), ['l1'], 2, 0.02, 0, linked, { reversed: true });
  assert.deepEqual(starts(back), [[-0.02, 0], [0, 0]], `reversed linked=${linked}`);
  assert.deepEqual(writeSketch(readSketch(writeSketch(grid))), writeSketch(grid));
}
// linked, both directions share one dimension entry each: 2 entries for the whole grid's steps
const linked = patternEdges(readSketch(base), ['l1'], 3, 0.02, 0, true, { count2: 2, du2: 0, dv2: 0.015 });
assert.ok(linked.dims.length >= 2);
// the default stays as it was
assert.deepEqual(writeSketch(patternEdges(readSketch(base), ['l1'], 3, 0.02, 0, true, {})), writeSketch(patternEdges(readSketch(base), ['l1'], 3, 0.02, 0, true)));

assert.deepEqual(readPattern('3, 20, 0'), { count: 3, du: 0.02, dv: 0 });
assert.deepEqual(readPattern('3, 20, 0, 2, 0, 15'), { count: 3, du: 0.02, dv: 0, count2: 2, du2: 0, dv2: 0.015 });
assert.deepEqual(readPattern('3 20 0 centre reversed'), { count: 3, du: 0.02, dv: 0, align: 'centre', reversed: true });
for (const bad of ['3, 20, 0, 2', '3, 20, 0 sideways', '3, 20, 0, 2, 0, 0']) assert.equal(readPattern(bad), null, bad);
console.log('sketch pattern grid ok');
