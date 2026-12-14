import assert from 'node:assert/strict';
import { readSketch, writeSketch, offsetRef, offsetsOf, setDimension, removeSelected, addDimension, emptySketch, addPoint, addEdge } from './src/sketch/sketchModel.js';
import { offsetStatement } from './src/sketch/sketchTools.js';

// S-l: the Offset distance is a dimension entry the statement refers to
let m = emptySketch();
for (const [u, v] of [[0, 0], [0.05, 0], [0.05, 0.05], [0, 0.05]]) [m] = addPoint(m, u, v);
for (const [a, b] of [['p1', 'p2'], ['p2', 'p3'], ['p3', 'p4'], ['p4', 'p1']]) [m] = addEdge(m, 'line', { a, b });
const names = m.items.filter(i => i.t === 'line').map(i => i.name);
const out = offsetStatement(m, names, '3 mm');
assert.deepEqual(out.dims, ['3 mm']);
const [row] = offsetsOf(out);
assert.equal(row.index, 0); assert.equal(row.minus, false); assert.equal(row.name, 'of1');
assert.deepEqual([...row.edges].sort(), [...names].sort());

// the other side keeps its sign in the statement; the entry stays positive
const back = offsetStatement(m, names, '-3mm');
assert.deepEqual(back.dims, ['3 mm']);
assert.equal(offsetsOf(back)[0].minus, true);

// editing the entry changes the distance the solver is asked for; the statement is unchanged and round-trips
const edited = setDimension(out, 0, '5 mm');
assert.deepEqual(edited.dims, ['5 mm']);
const text = writeSketch(edited);
const lines = Array.isArray(text) ? text : text.entities;
assert.ok(lines.some(line => line.startsWith('offset of1 #0 ')));
assert.equal(offsetsOf(readSketch(lines, edited.dims)).length, 1);

// a distance written by hand in the statement is not a dimension entry
assert.equal(offsetRef({ t: 'raw', text: 'offset of1 2mm l1' }), null);
assert.equal(offsetRef({ t: 'raw', text: 'rectangle R p q' }), null);
assert.deepEqual(offsetRef({ t: 'raw', text: 'offset of1 -#2*3 l1 l2 count 3' }), { index: 2, minus: true, scale: '*3', name: 'of1', edges: ['l1', 'l2'] });

// an unreadable distance is still written as typed
assert.equal(offsetStatement(m, names, 'w').dims.length, 0);

// tidying after a delete keeps the #i of each offset pointing at its own entry
let two = addDimension(out, { kind: 'distance', a: 'p1', b: 'p2' }, '50 mm');        // entry 1
two = offsetStatement(two, ['l1'], '7 mm');                                          // entry 2
const dimRow = two.items.findIndex(i => i.t === 'dim');
const dead = removeSelected(two, new Set([`r:${dimRow}`]));
assert.deepEqual(offsetsOf(dead).map(o => dead.dims[o.index]).sort(), ['3 mm', '7 mm'], 'each offset still reads its own distance after the list closes up');
assert.equal(dead.dims.length, 2);
console.log('ok');
