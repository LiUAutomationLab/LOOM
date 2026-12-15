import assert from 'node:assert/strict';
import test from 'node:test';
import { applicableRelations, chainOf, contextItems } from './src/sketch/sketchMenus.js';

const line = (name, a, b) => ({ name, t: 'line', a, b });
const circle = name => ({ name, t: 'circle', c: `${name}c` });
const arc = (name, a, b) => ({ name, t: 'arc', a, b, c: `${name}c` });

test('which relations fit a selection', () => {
  assert.deepEqual(applicableRelations([], []), []);
  assert.deepEqual(applicableRelations([], [line('l1', 'p1', 'p2')]), ['horizontal', 'vertical']);
  assert.deepEqual(applicableRelations([], [line('l1', 'p1', 'p2'), line('l2', 'p2', 'p3')]), ['horizontal', 'vertical', 'parallel', 'perpendicular', 'equal']);
  assert.deepEqual(applicableRelations(['p1', 'p2'], []), ['horizontal', 'vertical', 'coincident']);
  assert.ok(applicableRelations([], [line('l1', 'p1', 'p2'), circle('c1')]).includes('tangent'));
  assert.ok(applicableRelations([], [circle('c1'), circle('c2')]).includes('equal'));
  assert.ok(!applicableRelations([], [circle('c1'), circle('c2')]).includes('parallel'));
  assert.ok(applicableRelations(['p9'], [line('l1', 'p1', 'p2')]).includes('midpoint'));
  assert.deepEqual(applicableRelations(['p1'], []), []);
});

test('a chain is everything joined end to end, and a circle is its own chain', () => {
  const edges = [line('l1', 'p1', 'p2'), line('l2', 'p2', 'p3'), arc('a1', 'p3', 'p4'), line('far', 'q1', 'q2'), circle('c1')];
  const chain = chainOf(edges, 'l2');
  assert.deepEqual(chain.edges.sort(), ['a1', 'l1', 'l2']);
  assert.deepEqual(chain.points.sort(), ['p1', 'p2', 'p3', 'p4']);
  assert.deepEqual(chainOf(edges, 'far').edges, ['far']);
  assert.deepEqual(chainOf(edges, 'c1'), { edges: ['c1'], points: [] });
  assert.deepEqual(chainOf(edges, 'nothing'), { edges: [], points: [] });
  const closed = [line('l1', 'p1', 'p2'), line('l2', 'p2', 'p3'), line('l3', 'p3', 'p1')];
  assert.equal(chainOf(closed, 'l1').edges.length, 3);                        // a closed loop ends, it does not run round for ever
});

const ids = items => items.filter(item => !item.rule).map(item => item.id);

test('the menu on a line offers what a line can do, then the sketch', () => {
  const l1 = line('l1', 'p1', 'p2');
  const items = contextItems({ target: { kind: 'edge', name: 'l1' }, points: [], edges: [l1], rules: [{ index: 3, label: 'horizontal' }], canUndo: true, tool: 'select' });
  assert.deepEqual(ids(items), ['quick-row', 'chain', 'construction', 'add-relation', 'relations', 'delete', 'properties', 'select', 'undo', 'redo', 'fit', 'snap', 'finish', 'cancel']);   // audit SK-042: the icon row on top, Properties
  assert.deepEqual(items.find(item => item.id === 'add-relation').children.map(child => child.run.name), ['horizontal', 'vertical']);
  assert.deepEqual(items.find(item => item.id === 'relations').children[0].run, { type: 'action', name: 'removeRule', arg: 3 });
  assert.equal(items.find(item => item.id === 'select').disabled, true);          // Select is already the tool
  assert.equal(items.find(item => item.id === 'redo').disabled, true);
  assert.equal(items.find(item => item.id === 'construction').label, 'Make construction');
  assert.equal(contextItems({ target: { kind: 'edge', name: 'l1' }, edges: [l1], construction: true }).find(item => item.id === 'construction').label, 'Make normal geometry');
});

test('a point can be fixed, the origin cannot be changed, and empty paper has only the sketch items', () => {
  const point = contextItems({ target: { kind: 'point', name: 'p1' }, points: ['p1'], edges: [], fixed: false });
  assert.equal(point.find(item => item.id === 'fix').label, 'Fix');
  assert.equal(contextItems({ target: { kind: 'point', name: 'p1' }, points: ['p1'], fixed: true }).find(item => item.id === 'fix').label, 'Unfix');
  const origin = contextItems({ target: { kind: 'point', name: 'O' }, points: ['O'], origin: true });
  assert.ok(!ids(origin).includes('fix') && !ids(origin).includes('delete'));
  const empty = contextItems({ tool: 'line' });
  assert.deepEqual(ids(empty), ['select', 'undo', 'redo', 'fit', 'snap', 'finish', 'cancel']);
  assert.equal(empty.find(item => item.id === 'select').disabled, false);
  assert.equal(empty[0].rule, undefined);                                         // no rule line before the first item
});

test('several selected items say so, and offer the relations that fit all of them', () => {
  const l1 = line('l1', 'p1', 'p2'), l2 = line('l2', 'p2', 'p3');
  const items = contextItems({ target: { kind: 'edge', name: 'l1' }, points: [], edges: [l1, l2] });
  assert.equal(items.find(item => item.id === 'add-relation').label, 'Add relation (2 selected)');
  assert.equal(items.find(item => item.id === 'delete').label, 'Delete 2 items');
});

test('SK-054: a chain runs through a fillet and a chamfer, from a line or from the fillet itself', () => {
  const edges = [{ t: 'line', name: 'l', a: 'a', b: 'b' }, { t: 'line', name: 'm', a: 'b', b: 'c' }, { t: 'arc', name: 'f', made: 'f', corner: true, a: 'f.t1', b: 'f.t2', c: 'f.c' }];
  const parts = { l: { points: ['a', 'f.t1'] }, f: { points: ['f.t1', 'f.t2'] }, m: { points: ['f.t2', 'c'] } };
  assert.deepEqual(chainOf(edges, 'l', parts).edges, ['l', 'f', 'm']); assert.deepEqual(chainOf(edges, 'f', parts).edges.sort(), ['f', 'l', 'm']);
  assert.ok(chainOf(edges, 'l', parts).points.includes('b'), 'the corner that was cut off moves along');
  assert.deepEqual(chainOf(edges, 'l').edges, ['l', 'm'], 'before the first answer of the solver the drawn ends are used');
});
