import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fullyDefine } from './src/sketch/sketchFullDefine.js';
import { ORIGIN, readSketch } from './src/sketch/sketchModel.js';

// A stand-in solver: each point (but the origin) has two degrees of freedom, taken away one by one by a dx or dy dimension to the origin; a repeated dimension is redundant.
function fakeSolver(log = []) {
  return async model => {
    const points = model.items.filter(item => item.t === 'point' && item.name !== ORIGIN).map(item => item.name);
    const dims = model.items.filter(item => item.t === 'dim' && !item.driven);
    const held = new Map(points.map(name => [name, new Set()]));
    const redundant = [];
    for (const dim of dims) {
      const name = dim.a === ORIGIN ? dim.b : dim.b === ORIGIN ? dim.a : null;
      if (!name || !held.has(name)) continue;
      if (held.get(name).has(dim.kind)) redundant.push(`dim ${dim.kind} ${dim.a} ${dim.b}`); else held.get(name).add(dim.kind);
    }
    log.push(dims.length);
    const loose = points.filter(name => held.get(name).size < 2);
    return { solved: true, dof: points.reduce((sum, name) => sum + 2 - held.get(name).size, 0), loose_points: loose, loose_edges: [], redundant, failed: [], points: {}, radii: {} };
  };
}

test('every loose point gets its distance across and up from the origin until nothing is free', async () => {
  const sketch = readSketch(['point a 0.03 0.02', 'point b 0.1 0.02', 'point c 0.1 0.06', 'line l1 a b', 'line l2 b c']);
  const out = await fullyDefine(sketch, fakeSolver());
  assert.equal(out.dof, 0);
  assert.equal(out.added, 6);
  assert.equal(out.stopped, '');
  const dims = out.model.items.filter(item => item.t === 'dim');
  assert.equal(dims.length, 6);
  assert.deepEqual(out.model.dims.slice().sort(), ['100 mm', '100 mm', '20 mm', '20 mm', '30 mm', '60 mm']);
});

test('only the named points are dimensioned when the work is limited to new shapes', async () => {
  const sketch = readSketch(['point a 0.03 0.02', 'point b 0.1 0.02', 'line l1 a b']);
  const out = await fullyDefine(sketch, fakeSolver(), { only: new Set(['b']) });
  assert.equal(out.added, 2);
  assert.ok(out.dof > 0, 'a is still free');
  assert.ok(out.model.items.filter(item => item.t === 'dim').every(item => item.b === 'b' || item.a === 'b'));
});

test('a dimension that repeats what is held, or breaks the sketch, is taken back; an unsolved sketch is left alone', async () => {
  const sketch = readSketch(['point a 0.03 0.02', 'point b 0.1 0.02', 'line l1 a b']);
  const hold = async model => ({ solved: true, dof: 2, loose_points: ['a'], loose_edges: [], redundant: model.items.some(i => i.t === 'dim') ? ['dim dx O a'] : [], failed: [], points: {}, radii: {} });
  const out = await fullyDefine(sketch, hold);
  assert.equal(out.added, 0);
  assert.equal(out.model.items.some(item => item.t === 'dim'), false);
  const broken = await fullyDefine(sketch, async () => ({ solved: false, failed: ['x'], dof: 3 }));
  assert.equal(broken.added, 0);
  assert.match(broken.stopped, /does not solve/);
  assert.equal(broken.model, sketch);
});

test('a loose circle gets its diameter', async () => {
  const sketch = readSketch(['point c 0 0', 'circle k c 0.05']);
  let rounds = 0;
  const solver = async model => { rounds++; const has = model.items.some(i => i.t === 'dim'); return { solved: true, dof: has ? 0 : 1, loose_points: [], loose_edges: has ? [] : ['k'], redundant: [], failed: [], points: {}, radii: {} }; };
  const out = await fullyDefine(sketch, solver);
  assert.equal(out.added, 1);
  assert.equal(out.model.dims[0], '100 mm');
  assert.ok(rounds >= 2);
});

test('the proposal lists each added dimension, and the selection limits the points', async () => {
  const { addedDimensionLines, pointsOfEdges } = await import('./src/sketch/sketchFullDefine.js');
  const sketch = readSketch(['point a 0.03 0.02', 'point b 0.1 0.02', 'line l1 a b']);
  const out = await fullyDefine(sketch, fakeSolver(), { only: new Set(['b']) });
  const lines = addedDimensionLines(sketch, out.model);
  assert.equal(lines.length, out.added);
  assert.ok(lines.some(line => line.endsWith(': 100 mm')), lines.join('|'));
  assert.deepEqual(addedDimensionLines(sketch, sketch), []);
  assert.deepEqual([...pointsOfEdges(sketch, ['l1'])].sort(), ['a', 'b']);
  assert.equal(pointsOfEdges(sketch, []), null);
});
