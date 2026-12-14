import assert from 'node:assert/strict';
import test from 'node:test';
import { addEdge, addPoint, trimBetween } from './src/sketch/sketchModel.js';

const build = () => {
  let m = { items: [], dims: [] }, n = {};
  const P = (key, u, v) => { [m, n[key]] = addPoint(m, u, v); };
  P('c', 0, 0); P('a', 1, 0); P('b', -1, 0); P('l1', 0.5, -2); P('l2', 0.5, 2); P('r1', -0.5, -2); P('r2', -0.5, 2);
  [m, n.arc] = addEdge(m, 'arc', { c: n.c, a: n.a, b: n.b, cw: false });
  [m, n.left] = addEdge(m, 'line', { a: n.r1, b: n.r2 });
  [m, n.right] = addEdge(m, 'line', { a: n.l1, b: n.l2 });
  return [m, n];
};
const arcs = m => m.items.filter(item => item.t === 'arc');
test('an arc between two lines: outside keeps the two ends, inside keeps the middle', () => {
  const [m, n] = build();
  assert.equal(arcs(trimBetween(m, n.left, n.right, n.arc, 'outside')).length, 2);
  const inner = arcs(trimBetween(m, n.left, n.right, n.arc, 'inside'));
  assert.equal(inner.length, 1);
});

test('a circle between two lines becomes the one arc that is kept', () => {
  let [m, n] = build();
  m = { ...m, items: m.items.filter(item => item.name !== n.arc) };
  [m, n.circle] = addEdge(m, 'circle', { c: n.c, r: 1 });
  for (const keep of ['inside', 'outside']) assert.equal(arcs(trimBetween(m, n.left, n.right, n.circle, keep)).length, 1, keep);
});

test('a circle between two lines: the click picks which span between the bounds (21 Nov, in the app: the other side was kept)', () => {
  let [m, n] = build();
  m = { ...m, items: m.items.filter(item => item.name !== n.arc) };
  [m, n.circle] = addEdge(m, 'circle', { c: n.c, r: 1 });
  const at = (model, name) => model.items.find(item => item.t === 'point' && item.name === name);
  const middleOf = (model, arc) => { const a = at(model, arc.a), b = at(model, arc.b); let from = Math.atan2(a.v, a.u), to = Math.atan2(b.v, b.u); if (to <= from) to += 2 * Math.PI; const mid = (from + to) / 2; return [Math.cos(mid), Math.sin(mid)]; };
  for (const side of [1, -1]) {
    const kept = trimBetween(m, n.left, n.right, n.circle, 'inside', [0, side]);      // Outside trim: the span round the click stays
    const [arc] = arcs(kept);
    assert.ok(arc && Math.sign(middleOf(kept, arc)[1]) === side, `kept the span on the clicked side (${side})`);
    const cut = trimBetween(m, n.left, n.right, n.circle, 'outside', [0, side]);      // Inside trim: the span round the click goes
    const [rest] = arcs(cut);
    assert.ok(rest && Math.sign(middleOf(cut, rest)[1]) === -side, `took away the span on the clicked side (${side})`);
  }
});

test('an arc crossing each bound twice: the click picks the span too', () => {
  let m = { items: [], dims: [] }, n = {};
  const P = (key, u, v) => { [m, n[key]] = addPoint(m, u, v); };
  P('c', 0, 0); P('a', 0.9, 0.1); P('b', 0.9, -0.1); P('l1', 0.5, -2); P('l2', 0.5, 2); P('r1', -0.5, -2); P('r2', -0.5, 2);
  [m, n.arc] = addEdge(m, 'arc', { c: n.c, a: n.a, b: n.b, cw: false });      // nearly a whole circle, open on the right
  [m, n.left] = addEdge(m, 'line', { a: n.r1, b: n.r2 });
  [m, n.right] = addEdge(m, 'line', { a: n.l1, b: n.l2 });
  const kept = trimBetween(m, n.left, n.right, n.arc, 'inside', [0, -1]);
  const [arc] = arcs(kept), a = kept.items.find(item => item.name === arc.a), b = kept.items.find(item => item.name === arc.b);
  assert.ok(a.v < 0 && b.v < 0, 'the span below the centre was kept, not the one above');
});
