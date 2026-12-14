import assert from 'node:assert/strict';
import { patternEdges, readSketch, removeSelected, writeSketch } from './src/sketch/sketchModel.js';

const base = ['point a 0 0', 'point b 0.01 0', 'line l1 a b', 'horizontal l1'];
const linked = patternEdges(readSketch(base), ['l1'], 3, 0.02, 0.005, true);
const lines = writeSketch(linked);
// three lines in all, two new points per copy, and one shared dx and one shared dy entry
assert.equal(linked.items.filter(i => i.t === 'line').length, 3);
assert.deepEqual(linked.dims, ['20 mm', '5 mm']);
const dims = linked.items.filter(i => i.t === 'dim');
assert.equal(dims.length, 8, 'a dx and a dy for each of the four new points');
assert.ok(dims.every(i => i.value === (i.kind === 'dx' ? '#0' : '#1')));
// copy 2 hangs off copy 1, not off the original
const firstCopyPoints = new Set(dims.slice(0, 4).map(i => i.b));
assert.ok(dims.slice(4).every(i => firstCopyPoints.has(i.a)), 'the second copy is tied to the first');
// the copy's own rules are not repeated: the offsets hold its shape
assert.equal(linked.items.filter(i => i.t === 'horizontal').length, 1);
assert.deepEqual(writeSketch(readSketch(lines, linked.dims), linked.dims), lines);

// a negative step writes the pair the other way round so the value stays positive
const left = patternEdges(readSketch(base), ['l1'], 2, -0.02, 0, true);
assert.ok(writeSketch(left).some(line => /^dim dx p\d+ a #0$/.test(line)), writeSketch(left).join(' | '));
assert.deepEqual(left.dims, ['20 mm']);

// a step along one axis only has only that dimension
const across = patternEdges(readSketch(base), ['l1'], 2, 0.03, 0, true);
assert.deepEqual(across.dims, ['30 mm']);
assert.ok(across.items.filter(i => i.t === 'dim').every(i => i.kind === 'dx'));

// deleting one of the shared dimensions leaves the others sharing one entry (the list is tidied without splitting them)
const cut = removeSelected(linked, new Set([`r:${linked.items.indexOf(dims[0])}`]));
const left2 = cut.items.filter(i => i.t === 'dim' && i.value === '#0');
assert.ok(left2.length >= 1);
assert.equal(cut.dims.filter(text => text === '20 mm').length, 1, 'still one entry for the shared step');

// free copies still work as before
const free = patternEdges(readSketch(base), ['l1'], 3, 0.02, 0.005, false);
assert.equal(free.items.filter(i => i.t === 'dim').length, 0);
assert.equal(free.items.filter(i => i.t === 'line').length, 3);

console.log('linked pattern ok');
