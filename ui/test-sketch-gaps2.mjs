// Second gap round (leftovers): trim options for Corner, Inside and Outside; pick-to-set pattern references; Vary sketch by a named dimension;
// the loupe that holds still for a click without Ctrl.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readSketch, edgesOf, isConstruction, pointAt, addDimension } from './src/sketch/sketchModel.js';
import { cornerTrimWith, trimBetweenWith, ignoredByTrim, patternRule, patternWithSkip, pickedReference, pickedDimension, namedDimensions, dimensionName,
  holdLoupe, loupeHoldAfter, loupeView } from './src/sketch/sketchGaps.js';

const lengthOf = (model, edge) => { const p = pointAt(model, edge.a), q = pointAt(model, edge.b); return Math.hypot(q.u - p.u, q.v - p.v); };
const construction = model => edgesOf(model).filter(e => isConstruction(model, e.name));
const mm = (model, edges) => edges.map(e => Number((lengthOf(model, e) * 1000).toFixed(3))).sort((x, y) => x - y);

// ---- trim options
const corner = () => readSketch(['point a 0 0', 'point b 0.04 0', 'point c 0.02 -0.02', 'point d 0.02 0.03', 'line h a b', 'line v c d']);
test('Corner trim keeps the cut halves as construction when asked', () => {
  const plain = cornerTrimWith(corner(), 'h', [0.005, 0], 'v', [0.02, 0.02], {});
  assert.equal(construction(plain).length, 0);
  const kept = cornerTrimWith(corner(), 'h', [0.005, 0], 'v', [0.02, 0.02], { keepConstruction: true });
  assert.deepEqual(mm(kept, construction(kept)), [20, 20], 'the cut half of each line');
  assert.equal(edgesOf(kept).length - construction(kept).length, 2);
});
test('Corner trim: ignore construction leaves it alone; a construction line stays construction', () => {
  const base = corner(), marked = { ...base, items: [...base.items, { t: 'construction', refs: ['h'] }] };
  assert.equal(cornerTrimWith(marked, 'h', [0.005, 0], 'v', [0.02, 0.02], { ignoreConstruction: true }), marked);
  assert.equal(ignoredByTrim(marked, ['v'], { ignoreConstruction: true }), false);
  const cut = cornerTrimWith(marked, 'h', [0.005, 0], 'v', [0.02, 0.02], {});
  assert.ok(isConstruction(cut, 'h'));
  assert.ok(!isConstruction(cut, 'v'));
});
const bounded = () => readSketch(['point a 0 0.02', 'point b 0.08 0.02', 'point c 0.03 0', 'point d 0.03 0.04', 'point e 0.05 0', 'point f 0.05 0.04', 'line h a b', 'line v1 c d', 'line v2 e f']);
test('Inside and Outside trim keep what they cut as construction', () => {
  const inside = trimBetweenWith(bounded(), 'v1', 'v2', 'h', 'inside', [0.01, 0.02], { keepConstruction: true });
  assert.deepEqual(mm(inside, construction(inside)), [30, 30], 'the two outer pieces (the span between stays)');
  const outside = trimBetweenWith(bounded(), 'v1', 'v2', 'h', 'outside', [0.04, 0.02], { keepConstruction: true });
  assert.deepEqual(mm(outside, construction(outside)), [20], 'the span between the bounds');
  const plain = trimBetweenWith(bounded(), 'v1', 'v2', 'h', 'outside', [0.04, 0.02], {});
  assert.equal(construction(plain).length, 0);
});
test('Inside trim of a circle keeps the cut arc as construction; ignore skips a construction circle', () => {
  const m = readSketch(['point c 0 0', 'circle k c 0.02', 'point a -0.01 -0.03', 'point b -0.01 0.03', 'point d 0.01 -0.03', 'point e 0.01 0.03', 'line l1 a b', 'line l2 d e']);
  const out = trimBetweenWith(m, 'l1', 'l2', 'k', 'inside', [0, 0.02], { keepConstruction: true });
  assert.ok(edgesOf(out).some(e => e.t === 'arc' && !isConstruction(out, e.name)), 'the kept arc');
  assert.ok(construction(out).some(e => e.t === 'arc'), 'the cut arc stays as construction');
  const marked = { ...m, items: [...m.items, { t: 'construction', refs: ['k'] }] };
  assert.equal(trimBetweenWith(marked, 'l1', 'l2', 'k', 'inside', [0, 0.02], { ignoreConstruction: true }), marked);
});

// ---- pattern: pick the reference
const seed = () => readSketch(['point a 0 0', 'point b 0.01 0', 'line seed a b', 'point p3 0.1 0']);
test('a picked reference rewrites the pattern text and keeps the spacing and options', () => {
  const m = seed();
  const one = pickedReference(m, ['seed'], '3, 20, 0', 'p3');
  assert.equal(one.text, 'to p3, 20');
  assert.equal(one.problem, '');
  assert.ok(patternRule(m, ['seed'], one.text).upTo);
  assert.equal(pickedReference(m, ['seed'], 'to p3, 25 centre vary 2', 'p3').text, 'to p3, 25 centre vary 2');
  assert.equal(pickedReference(m, ['seed'], '3, 15, 0 reversed', 'p3').text, 'to p3, 15 reversed');
  const again = pickedReference(m, ['seed'], 'to nowhere, 30', 'p3');
  assert.equal(again.text, 'to p3, 30');
  const far = pickedReference(m, ['seed'], '3, 400, 0', 'p3');
  assert.match(far.problem, /one step/);
  assert.equal(pickedReference(m, ['seed'], '3, 20, 0', 'ghost').problem.length > 0, true);
});

// ---- pattern: vary a named dimension
const widths = () => {
  let m = readSketch(['point a 0 0', 'point b 0.02 0', 'point c 0.02 0.01', 'point d 0 0.01', 'line l1 a b', 'line l2 b c', 'line l3 c d', 'line l4 d a']);
  m = addDimension(m, { kind: 'dx', a: 'a', b: 'b' }, 'w = 20 mm');
  return addDimension(m, { kind: 'dy', a: 'b', b: 'c' }, 'h = 10 mm');
};
test('dimension names are read from the text and found among the selection\'s dimensions', () => {
  assert.equal(dimensionName('w = 20 mm'), 'w');
  assert.equal(dimensionName('20 mm'), '');
  const m = widths();
  assert.equal(namedDimensions(m, ['l1', 'l2', 'l3', 'l4'], 'w').length, 1);
  assert.equal(namedDimensions(m, ['l1', 'l2', 'l3', 'l4'], 'nope').length, 0);
  assert.equal(namedDimensions(m, ['l3'], 'w').length, 0, 'a dimension of points outside the selection');
});
test('vary a named dimension: each copy changes only that dimension by the step', () => {
  const m = widths(), names = ['l1', 'l2', 'l3', 'l4'];
  const rule = patternRule(m, names, '3, 40, 0 vary w 5');
  assert.deepEqual(rule.varyDim, { name: 'w', step: 5 });
  assert.equal(rule.vary, undefined);
  const out = patternWithSkip(m, names, rule);
  const dims = out.items.filter(i => i.t === 'dim');
  assert.equal(dims.length, 2 + 2 * 1, 'one new dimension per copy, only for w');
  assert.deepEqual(out.dims.slice(2), ['25 mm', '30 mm']);
  const spans = out.items.filter(i => i.t === 'dim' && i.kind === 'dx').map(i => Math.abs(pointAt(out, i.b).u - pointAt(out, i.a).u) * 1000).sort((x, y) => x - y);
  assert.deepEqual(spans.map(v => Number(v.toFixed(3))), [20, 25, 30], 'the copies are drawn at the new width');
  const heights = out.items.filter(i => i.t === 'dy').length + out.items.filter(i => i.t === 'dim' && i.kind === 'dy').length;
  assert.equal(heights, 1, 'the height is not varied');
  assert.equal(patternRule(m, names, '3, 40, 0 vary nope 5'), null, 'a dimension that is not there makes no pattern');
  assert.equal(patternRule(m, names, '3, 40, 0 vary w -30') && edgesOf(patternWithSkip(m, names, patternRule(m, names, '3, 40, 0 vary w -30'))).length, 4, 'varied to nothing: no copies');
});
test('vary a named radius changes a circle per copy', () => {
  let m = readSketch(['point c 0 0', 'circle k c 0.005']);
  m = addDimension(m, { kind: 'radius', edge: 'k' }, 'r = 5 mm');
  const out = patternWithSkip(m, ['k'], patternRule(m, ['k'], '3, 20, 0 vary r 2'));
  assert.deepEqual(edgesOf(out).map(e => Number(e.r.toFixed(6))).sort(), [0.005, 0.007, 0.009]);
  assert.deepEqual(out.dims.slice(1), ['7 mm', '9 mm']);
});

test('a picked dimension puts its name in the vary part', () => {
  const m = widths(), names = ['l1', 'l2', 'l3', 'l4'], at = name => m.items.findIndex(i => i.t === 'dim' && m.dims[Number(i.value.slice(1))].startsWith(name));
  const one = pickedDimension(m, names, '3, 40, 0', at('w'));
  assert.equal(one.text, '3, 40, 0 vary w 5');
  assert.equal(one.problem, '');
  assert.ok(patternRule(m, names, one.text).varyDim);
  assert.equal(pickedDimension(m, names, '3, 40, 0 vary w 8', at('h')).text, '3, 40, 0 vary h 8', 'the step typed before is kept');
  assert.equal(pickedDimension(m, names, '3, 40, 0 vary 2', at('h')).text, '3, 40, 0 vary h 2');
  assert.match(pickedDimension(m, ['l3'], '3, 40, 0', at('w')).problem, /does not belong/);
  const plain = addDimension(m, { kind: 'dx', a: 'a', b: 'd' }, '4 mm');
  assert.match(pickedDimension(plain, names, '3, 40, 0', plain.items.length - 1).problem, /no name/);
  assert.match(pickedDimension(m, names, '3, 40, 0', 0).problem, /Click the value/);
});

// ---- the loupe that holds for a click
test('a still pointer holds the loupe; going in keeps it, going away lets it go', () => {
  const view = loupeView([400, 300], { w: 800, h: 600 }, { radius: 70, zoom: 3 });
  const hold = holdLoupe(view, [400, 300]);
  assert.deepEqual(hold.loupe, view.centre);
  const toward = loupeHoldAfter(hold, [380, 280], 70);
  assert.equal(toward.release, false);
  const inside = loupeHoldAfter(toward.hold, [view.centre[0] + 5, view.centre[1]], 70);
  assert.equal(inside.release, false, 'inside the loupe it stays');
  assert.equal(loupeHoldAfter(inside.hold, [view.centre[0] + 5, view.centre[1] + 60], 70).release, false, 'still inside');
  assert.equal(loupeHoldAfter(inside.hold, [view.centre[0] + 200, view.centre[1] + 200], 70).release, true, 'far away: it follows the pointer again');
  assert.equal(loupeHoldAfter(hold, [440, 340], 70).release, true, 'moving away from the loupe at once lets it go');
  assert.equal(loupeHoldAfter(hold, [401, 301], 70).release, false, 'a tremor is not a move');
});
