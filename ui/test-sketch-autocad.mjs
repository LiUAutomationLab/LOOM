// The sketch tools added from the AutoCAD comparison (docs/sketching/AUTOCAD_SKETCH_COMPARISON_2026-12-05.md): their clicks become statements.
import assert from 'node:assert/strict';
import { CLICK_TOOLS } from './src/sketch/sketchTools.js';
import { writeSketch, readSketch } from './src/sketch/sketchModel.js';

const at = (u, v) => ({ world: [u, v] });
const rawTexts = model => model.items.filter(i => i.t === 'raw').map(i => i.text);
const empty = readSketch([]);

// Elliptical arc: centre at the origin, long axis 30 mm along u, 20 mm wide, from the top of the u axis round to the top of the v axis
const arc = CLICK_TOOLS.earc.make(empty, [{ point: 'O', world: [0, 0] }, at(0.03, 0), at(0.01, 0.02), at(0.05, 0), at(0, 0.05)]);
assert.deepEqual(rawTexts(arc), ['earc ea1 O 30mm 20mm 0 p1 p2'], 'a quarter of an ellipse, between two points of the sketch');
assert.deepEqual(writeSketch(arc).slice(0, 2), ['point p1 30mm 0mm', 'point p2 0mm 20mm'], 'its ends are on the ellipse');
// a turned axis: the angles are the ellipse's own, not the screen's
const turned = CLICK_TOOLS.earc.make(empty, [{ point: 'O', world: [0, 0] }, at(0, 0.03), at(-0.02, 0), at(0, 0.05), at(-0.05, 0)]);
assert.deepEqual(rawTexts(turned), ['earc ea1 O 30mm 20mm 90 p1 p2'], 'an ellipse turned a quarter');
assert.ok(CLICK_TOOLS.earc.make(empty, [{ point: 'O', world: [0, 0] }, at(0.03, 0), at(0.03, 0), at(0.05, 0), at(0, 0.05)]).error, 'no width');

// Chamfered rectangle
const box = CLICK_TOOLS['rect:chamfer'].make(empty, [{ point: 'O', world: [0, 0] }, at(0.04, 0.02)]);
assert.deepEqual(rawTexts(box), ['rectangle R1 O 40mm 20mm chamfer 4mm']);

// Divide by spacing (AutoCAD's MEASURE) or by count
const line = readSketch(['point a 0 0', 'point b 0.1 0', 'line l a b']);
const ask = CLICK_TOOLS.divide.make(line, [{ edge: 'l' }]);
assert.deepEqual(rawTexts(ask.finish(line, { count: '4', every: '30' })), ['divide dv1 l every 30mm']);
assert.deepEqual(rawTexts(ask.finish(line, { count: '4', every: '' })), ['divide dv1 l 4']);
assert.ok(ask.finish(line, { count: '4', every: 'abc' }).error);
console.log('sketch AutoCAD tools: ok');

// ---- path pattern, align, stretch, lengthen, join
import { pathPattern, alignSelected, stretchSelected, lengthenEdge, joinEdges } from './src/sketch/sketchTools.js';
import { pointAt, edgesOf } from './src/sketch/sketchModel.js';
const P = (m, n) => { const p = pointAt(m, n); return [Number(p.u.toFixed(9)), Number(p.v.toFixed(9))]; };
const near = (a, b) => Math.abs(a - b) < 1e-7;

// copies of a small circle along a 100 mm line: 3 in all, at 0, 50 and 100 mm
const rail = readSketch(['point a 0 0', 'point b 0.1 0', 'line l a b', 'point c 0 0.01', 'circle k c 0.002']);
const copied = pathPattern(rail, ['k'], 'l', 3, true);
const circles = edgesOf(copied).filter(e => e.t === 'circle').map(e => P(copied, e.c)).sort((x, y) => x[0] - y[0]);
assert.deepEqual(circles, [[0, 0.01], [0.05, 0.01], [0.1, 0.01]], 'three circles along the line');
// along a quarter arc and turned with it: the last copy has turned a quarter, so the circle 10 mm above the start sits 10 mm inside the end
const quarter = readSketch(['point o 0 0', 'point s 0.1 0', 'point e 0 0.1', 'arc q o s e', 'point c 0.09 0', 'circle k c 0.002']);
const round = pathPattern(quarter, ['k'], 'q', 2, true);
const last = edgesOf(round).filter(e => e.t === 'circle').map(e => P(round, e.c)).find(p => p[1] > 0.05);
assert.ok(near(last[0], 0) && near(last[1], 0.09), `turned with the arc: ${last}`);
assert.ok(pathPattern(rail, [], 'l', 3).error);

// align: a 10 mm line from the origin along u, moved to start at (20, 20) mm and point up v
const stick = readSketch(['point a 0 0', 'point b 0.01 0', 'line l a b']);
const aligned = alignSelected(stick, new Set(['e:l']), [0, 0], [0.02, 0.02], [0.01, 0], [0.02, 0.05]);
assert.deepEqual([P(aligned, 'a'), P(aligned, 'b')], [[0.02, 0.02], [0.02, 0.03]]);

// stretch: only the window's points move, the edges that leave it stretch
const frame = readSketch(['point a 0 0', 'point b 0.04 0', 'point c 0.04 0.02', 'point d 0 0.02', 'line s1 a b', 'line s2 b c', 'line s3 c d', 'line s4 d a']);
const longer = stretchSelected(frame, new Set(['p:b', 'p:c']), [0.04, 0], [0.05, 0]);
assert.deepEqual([P(longer, 'b'), P(longer, 'c'), P(longer, 'a')], [[0.05, 0], [0.05, 0.02], [0, 0]]);
assert.ok(stretchSelected(frame, new Set(['e:s1']), [0, 0], [0.01, 0]).error, 'a window of points, not whole edges');

// lengthen: by a change, to a total, by a percent; an arc by its length round
const single = readSketch(['point a 0 0', 'point b 0.03 0', 'line l a b']);
assert.deepEqual(P(lengthenEdge(single, 'l', [0.03, 0], { change: 0.005 }), 'b'), [0.035, 0]);
assert.deepEqual(P(lengthenEdge(single, 'l', [0, 0], { total: 0.05 }), 'a'), [-0.02, 0]);
assert.deepEqual(P(lengthenEdge(single, 'l', [0.03, 0], { percent: 50 }), 'b'), [0.015, 0]);
const bend = readSketch(['point o 0 0', 'point s 0.1 0', 'point e 0 0.1', 'arc q o s e']);
const halfRound = lengthenEdge(bend, 'q', [0, 0.1], { total: Math.PI * 0.1 });
assert.ok(near(P(halfRound, 'e')[0], -0.1) && near(P(halfRound, 'e')[1], 0), 'a quarter arc made a half');
assert.ok(lengthenEdge(frame, 's1', [0.04, 0], { change: 0.01 }).error, 'a shared corner is not pulled away');

// join: two lines in line become one; two arcs of one circle become one
const twoLines = readSketch(['point a 0 0', 'point m 0.02 0', 'point b 0.05 0', 'line l1 a m', 'line l2 m b']);
const one = joinEdges(twoLines, ['l1', 'l2']);
const lines = edgesOf(one).filter(e => e.t === 'line');
assert.equal(lines.length, 1); assert.deepEqual([lines[0].a, lines[0].b].sort(), ['a', 'b']);
assert.ok(!pointAt(one, 'm'), 'the middle point goes');
assert.ok(joinEdges(readSketch(['point a 0 0', 'point m 0.02 0.001', 'point b 0.05 0', 'line l1 a m', 'line l2 m b']), ['l1', 'l2']).error, 'a bent pair');
const twoArcs = readSketch(['point o 0 0', 'point s 0.1 0', 'point t 0 0.1', 'point e -0.1 0', 'arc k1 o s t', 'arc k2 o t e']);
const arc1 = joinEdges(twoArcs, ['k1', 'k2']), joined = edgesOf(arc1).filter(e => e.t === 'arc');
assert.equal(joined.length, 1); assert.deepEqual([joined[0].a, joined[0].b], ['s', 'e']);
console.log('sketch AutoCAD modify tools: ok');

// kink: a spline split at a fit point into two that share it
import { kinkSpline } from './src/sketch/sketchTools.js';
const wave = readSketch(['point a 0 0', 'point b 0.01 0.01', 'point c 0.02 0', 'point d 0.03 0.01', 'spline s a b c d']);
const kinked = kinkSpline(wave, 'c').items.filter(i => i.t === 'spline');
assert.deepEqual(kinked.map(i => i.points), [['a', 'b', 'c'], ['c', 'd']]);
assert.ok(kinkSpline(wave, 'a').error, 'not at an end');
console.log('sketch kink: ok');

// ray: a start point and a point it runs through
const ray = CLICK_TOOLS.ray.make(empty, [{ point: 'O', world: [0, 0] }, at(0.02, 0.01)]);
assert.ok(rawTexts(ray)[0].startsWith('ray ray1 O '), rawTexts(ray).join(' | '));
assert.ok(CLICK_TOOLS.ray.make(empty, [{ point: 'O', world: [0, 0] }, { point: 'O', world: [0, 0] }]).error, 'two different points');
console.log('sketch ray: ok');

// spline weight: asks for the weight (the one held, else 2), writes `weight E P W` once, and 1 takes it away
import { weightSpline } from './src/sketch/sketchTools.js';
import { removeSelected } from './src/sketch/sketchModel.js';
const cps = readSketch(['point a 0 0', 'point b 0.01 0.02', 'point c 0.03 0.02', 'point d 0.04 0', 'bspline s degree 3 a b c d']);
const weighed = weightSpline(cps, 'b');
assert.equal(weighed.ask[0].value, '2');
const once = weighed.finish(cps, { weight: '4' });
assert.deepEqual(rawTexts(once).filter(t => t.startsWith('weight')), ['weight s b 4']);
assert.equal(weightSpline(once, 'b').ask[0].value, '4', 'the held weight is offered');
const twice = weightSpline(once, 'b').finish(once, { weight: '0.5' });
assert.deepEqual(rawTexts(twice).filter(t => t.startsWith('weight')), ['weight s b 0.5'], 'replaced, not added');
assert.deepEqual(rawTexts(weightSpline(twice, 'b').finish(twice, { weight: '1' })).filter(t => t.startsWith('weight')), [], '1 is plain');
assert.ok(weighed.finish(cps, { weight: '0' }).error, 'above zero');
assert.ok(weightSpline(cps, 'O').error, 'not a control point');
// deleting the spline's point deletes the spline (a raw shorthand naming it) and the weight that names the spline
const gone = removeSelected(once, new Set(['p:b']));
assert.deepEqual(rawTexts(gone), [], rawTexts(gone).join(' | '));
// a statement that only names shapes goes with the shape it names (oneway L, concentric E F), not only a shorthand's points
const marked = readSketch(['point a 0 0', 'point b 0.01 0', 'line l a b', 'oneway l', 'point c 0 0.02', 'circle k c 0.002', 'circle m c 0.004', 'concentric k m']);
assert.deepEqual(rawTexts(removeSelected(marked, new Set(['e:l', 'e:k']))), [], 'oneway l and concentric k m go with l and k');
console.log('sketch spline weight: ok');

// elevate degree: one degree higher, the curve exactly the same (each inner knot repeated once more, written as the spline's own knots), a
// control point more per span; checked with a de Boor written here (not the tool's own basis)
import { elevateSpline, bsplineWords } from './src/sketch/sketchTools.js';
const flatOf = (n, p, knots) => { const inner = knots || Array.from({ length: n - p - 1 }, (_, i) => (i + 1) / (n - p)); return [...Array(p + 1).fill(0), ...inner, ...Array(p + 1).fill(1)]; };
const deBoor = (P, p, t, knots) => {
  const U = flatOf(P.length, p, knots); t = Math.min(t, 1 - 1e-12);
  let k = p; while (k < P.length - 1 && t >= U[k + 1]) k += 1;
  const d = P.slice(k - p, k + 1).map(q => [...q]);
  for (let r = 1; r <= p; r += 1) for (let j = p; j >= r; j -= 1) {
    const i = j + k - p, a = (t - U[i]) / (U[i + p - r + 1] - U[i]);
    d[j] = [0, 1].map(c => (1 - a) * d[j - 1][c] + a * d[j][c]);
  }
  return d[p];
};
const splineOf = model => {
  const { degree, knots, poles } = bsplineWords(rawTexts(model).find(t => t.startsWith('bspline')));
  return { degree, knots, names: poles, poles: poles.map(n => { const p = pointAt(model, n); return [p.u, p.v]; }) };
};
const worst = (a, b) => Math.max(...Array.from({ length: 401 }, (_, s) => { const x = deBoor(a.poles, a.degree, s / 400, a.knots), y = deBoor(b.poles, b.degree, s / 400, b.knots); return Math.hypot(x[0] - y[0], x[1] - y[1]); }));
// one span (3 poles, degree 2): raised exactly to 4 poles, degree 3
const arch = readSketch(['point a 0 0', 'point b 0.02 0.03', 'point c 0.04 0', 'bspline s degree 2 a b c']);
const raised = elevateSpline(arch, { edge: 's' });
const [before, after] = [splineOf(arch), splineOf(raised)];
assert.equal(after.degree, 3); assert.equal(after.poles.length, 4);
assert.ok(worst(before, after) < 1e-12, `exact: ${worst(before, after)}`);
assert.deepEqual([after.names[0], after.names[3]], ['a', 'c'], 'the ends keep their names');
assert.ok(!raised.items.some(i => i.t === 'point' && i.name === 'b'), 'the old inner pole goes when nothing names it');
// several spans (6 poles, degree 3, 3 spans): exact too, with its knots doubled; and raised again from those knots
const wave6 = readSketch(['point a 0 0', 'point b 0.01 0.02', 'point c 0.02 -0.01', 'point d 0.03 0.02', 'point e 0.04 -0.01', 'point f 0.05 0', 'bspline s a b c d e f', 'fix c']);
const up = elevateSpline(wave6, { point: 'd' });
const [six, seven] = [splineOf({ ...wave6, items: wave6.items.map(i => (i.t === 'raw' && i.text.startsWith('bspline') ? { t: 'raw', text: 'bspline s degree 3 a b c d e f' } : i)) }), splineOf(up)];
assert.equal(seven.degree, 4); assert.equal(seven.poles.length, 9);      // a pole more per span (3 spans), as an exact elevation has
assert.ok(worst(six, seven) < 1e-12, `exact: ${worst(six, seven)} m`);
console.log('  elevated curve off by', (worst(six, seven) * 1000).toFixed(4), 'mm');
assert.ok(up.items.some(i => i.t === 'point' && i.name === 'c'), 'a pole a rule names (fix c) stays');
assert.deepEqual(seven.knots, [1 / 3, 1 / 3, 2 / 3, 2 / 3].map(k => Number(k.toFixed(12))), 'each inner knot once more');
const up2 = elevateSpline(up, { edge: 's' }), eight = splineOf(up2);
assert.equal(eight.degree, 5); assert.equal(eight.poles.length, 12);
assert.ok(worst(six, eight) < 1e-11, `twice: ${worst(six, eight)} m`);
assert.ok(elevateSpline(readSketch([...['point a 0 0', 'point b 0.01 0.01', 'point c 0.02 0'], 'bspline s a b c', 'weight s b 2']), { edge: 's' }).error, 'weighted');
assert.ok(elevateSpline(arch, { point: 'O' }).error, 'not a spline');
console.log('sketch elevate degree: ok');
