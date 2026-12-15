// Sketch open items (2026-11-25): Break keeps what each piece's rules mean, Move/Rotate/Scale with Keep constraints land where they are put,
// and Override dimensions on drag keeps the sign of a dx or dy. The statements these write are solved in tests/test_sketch_open_items.py.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readSketch, writeSketch, trimEdge, extendEdge, mirrorEdges, patternEdges, trimBetween } from './src/sketch/sketchModel.js';
import { breakEdge, transformSelected } from './src/sketch/sketchTools.js';
import { suspendDims, restoreDims, measuredNow } from './src/sketch/sketchGaps.js';

const RECT = ['point p1 0mm 0mm', 'point p2 50mm 0mm', 'point p3 50mm 30mm', 'point p4 0mm 30mm', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1',
  'horizontal l1', 'vertical l2', 'horizontal l3', 'vertical l4', 'dim dx p1 p2 #0', 'dim dy p2 p3 #1', 'dim dx O p1 0mm', 'dim dy O p1 0mm'];
const rect = () => readSketch(RECT, ['50 mm', '30 mm']);
const lines = model => writeSketch(model).filter(text => !text.startsWith('point'));
const at = (model, name) => model.items.find(item => item.t === 'point' && item.name === name);

test('Break a level line: the second piece is level too, no collinear rule that repeats the shared point', () => {
  const out = breakEdge(rect(), 'l1', [0.02, 0]);
  assert.deepEqual(lines(out).slice(-2), ['line l5 p5 p2', 'horizontal l5']);
  assert.ok(!lines(out).some(text => text.startsWith('collinear')));
});

test('Break a slanted line: parallel pieces; its equal rule goes to a construction copy of the whole line, its middle to the old ends', () => {
  const m = readSketch(['point a 0mm 0mm', 'point b 40mm 30mm', 'point c 0mm 10mm', 'point d 50mm 10mm', 'point m 20mm 15mm', 'line l1 a b', 'line l2 c d', 'equal l1 l2', 'horizontal l2', 'midpoint m l1'], []);
  const out = lines(breakEdge(m, 'l1', [0.01, 0.0075]));
  assert.ok(out.includes('midpoint m a b'));
  assert.deepEqual(out.slice(-5), ['line l3 p1 b', 'parallel l1 l3', 'line lc1 a b', 'construction lc1', 'equal lc1 l2']);
});

test('Break an arc: its sweep stays on a construction copy, a tangent at the far end moves to the second piece', () => {
  const m = readSketch(['point c 0mm 0mm', 'point a 20mm 0mm', 'point b 0mm 20mm', 'point e -30mm 20mm', 'arc k1 c a b', 'line l1 b e', 'tangent k1 l1', 'dim radius k1 #0', 'dim arcangle k1 90'], ['20 mm']);
  const out = lines(breakEdge(m, 'k1', [0.0141, 0.0141]));
  assert.ok(out.includes('arc k1 c a p1') && out.includes('dim radius k1 #0'));
  assert.deepEqual(out.slice(-5), ['arc k2 c p1 b', 'arc kc1 c a b', 'construction kc1', 'tangent k2 l1', 'dim arcangle kc1 90']);
});

test('Break a construction line: both pieces stay construction; an offset of it runs along both pieces', () => {
  const cons = lines(breakEdge(readSketch(['point a 0mm 0mm', 'point b 40mm 0mm', 'line l1 a b', 'construction l1'], []), 'l1', [0.01, 0]));
  assert.ok(cons.includes('construction l2'));
  const chain = readSketch(['point a 0mm 0mm', 'point b 40mm 0mm', 'point c 40mm 20mm', 'line l1 a b', 'line l2 b c', 'offset of1 #0 l1 l2'], ['3 mm']);
  assert.ok(lines(breakEdge(chain, 'l1', [0.01, 0])).includes('offset of1 #0 l1 l3 l2'));
  const back = readSketch(['point a 0mm 0mm', 'point b 40mm 0mm', 'point c 0mm 20mm', 'line l2 c a', 'line l1 a b', 'offset of1 #0 l2 l1'], ['3 mm']);
  assert.ok(lines(breakEdge(back, 'l1', [0.01, 0])).includes('offset of1 #0 l2 l1 l3'));
});

test('Rotate with Keep constraints: level and upright lines get the angle they turn to, sizes become distances, the selection stays turned', () => {
  const turn = (u, v) => { const a = Math.PI / 6; return [u * Math.cos(a) - v * Math.sin(a), u * Math.sin(a) + v * Math.cos(a)]; };
  const out = transformSelected(rect(), new Set(['e:l1', 'e:l2', 'e:l3', 'e:l4']), turn, 1, { keep: true, turned: true });
  assert.deepEqual(lines(out).slice(4), ['dim angle l1 30', 'dim angle l2 120', 'dim angle l3 -150', 'dim angle l4 -60', 'dim distance p1 p2 #0', 'dim distance p2 p3 #1', 'dim dx O p1 0mm', 'dim dy O p1 0mm']);
  assert.deepEqual(out.dims, ['50 mm', '30 mm']);
});

test('Scale with Keep constraints: the lengths inside the selection and a scaled circle take the scaled values', () => {
  const sel = new Set(['e:l1', 'e:l2', 'e:l3', 'e:l4']);
  assert.deepEqual(transformSelected(rect(), sel, (u, v) => [u * 2, v * 2], 2, { keep: true }).dims, ['100 mm', '60 mm']);
  const circle = readSketch(['point c 20mm 10mm', 'circle c1 c 5mm', 'dim diameter c1 #0', 'dim dx O c #1', 'dim dy O c #2'], ['10 mm', '20 mm', '10 mm']);
  const scaled = transformSelected(circle, new Set(['e:c1']), (u, v) => [0.02 + (u - 0.02) * 3, 0.01 + (v - 0.01) * 3], 3, { keep: true });
  assert.deepEqual(scaled.dims, ['30 mm', '20 mm', '10 mm']);
});

test('Move with Keep constraints: the distances to the origin follow the move, with their sign', () => {
  const circle = readSketch(['point c 20mm 10mm', 'circle c1 c 5mm', 'dim diameter c1 #0', 'dim dx O c #1', 'dim dy O c #2'], ['10 mm', '20 mm', '10 mm']);
  assert.deepEqual(transformSelected(circle, new Set(['e:c1']), (u, v) => [u - 0.03, v - 0.03]).dims, ['10 mm', '-10 mm', '-20 mm']);
  const literal = transformSelected(rect(), new Set(['e:l1', 'e:l2', 'e:l3', 'e:l4']), (u, v) => [u + 0.01, v + 0.005]);
  assert.deepEqual(lines(literal).slice(-2), ['dim dx O p1 10mm', 'dim dy O p1 5mm']);
});

test('Override on drag keeps the sign of a dx or dy: a point below the origin stays below', () => {
  const m = readSketch(['point p1 10mm -20mm', 'dim dx O p1 #0', 'dim dy O p1 #1'], ['10 mm', '-20 mm']);
  const { model, held } = suspendDims(m, ['p1']);
  const dragged = { ...model, items: model.items.map(item => item.name === 'p1' ? { ...item, u: 0.012, v: -0.025 } : item) };
  assert.deepEqual(restoreDims(dragged, held).model.dims, ['12 mm', '-25 mm']);
  assert.equal(measuredNow(dragged, { kind: 'dy', a: 'O', b: 'p1' }), -25);
});

// A spline's outline as the solver draws it (a coarse copy is enough: the cut lands on it and `online P S` holds the point on the true curve).
const SPLINE = ['point s1 0mm 0mm', 'point s2 20mm 15mm', 'point s3 40mm 5mm', 'point s4 60mm 20mm', 'spline s s1 s2 s3 s4'];
const OUTLINE = { s: [[0, 0], [0.01, 0.0095], [0.02, 0.015], [0.03, 0.0108], [0.04, 0.005], [0.05, 0.0085], [0.06, 0.02]] };
test('Trim a line that crosses only a spline: the part clicked goes, the rest ends on the spline (before, the whole line went)', () => {
  const out = trimEdge(readSketch([...SPLINE, 'point a 25mm -20mm', 'point b 25mm 30mm', 'line l1 a b', 'vertical l1'], []), 'l1', 0.025, 0.025, OUTLINE);
  assert.deepEqual(lines(out).slice(-3), ['online p1 s', 'line l1 a p1', 'vertical l1']);
  assert.ok(Math.abs(at(out, 'p1').v - 0.0129) < 1e-9);
  assert.deepEqual(lines(trimEdge(readSketch([...SPLINE, 'point a 25mm -20mm', 'point b 25mm 30mm', 'line l1 a b'], []), 'l1', 0.025, 0.025, OUTLINE.s)).slice(-1), ['spline s s1 s2 s3 s4'], 'given only its own outline, the old way');
});
test('Extend a line onto a spline; a spline is not run on to its own neighbour', () => {
  const out = extendEdge(readSketch([...SPLINE, 'point a 25mm -20mm', 'point b 25mm 0mm', 'line l1 a b', 'vertical l1'], []), 'l1', 0.025, 0, OUTLINE);
  assert.deepEqual(lines(out).slice(-1), ['online b s']);
  const joined = readSketch([...SPLINE, 'point a 70mm -20mm', 'line l1 a s4'], []);
  assert.equal(extendEdge(joined, 'l1', 0.07, -0.02, OUTLINE), joined);
});
test('Trim a spline between two lines: both lines cut it', () => {
  const out = trimEdge(readSketch([...SPLINE, 'point a 25mm -20mm', 'point b 25mm 30mm', 'line l1 a b', 'point c 45mm -20mm', 'point d 45mm 30mm', 'line l2 c d'], []), 's', 0.035, 0.008, { s: OUTLINE.s });
  assert.deepEqual(lines(out).filter(text => text.startsWith('spline')), ['s5 s1 s2 p1', 's6 p2 s4'].map(kept => lines(out).find(text => text.startsWith('spline') && kept.split(' ').every(word => text.split(' ').includes(word)))));      // with points between to keep the curve
});
test('Trim a line back to a spline, then the spline at that line: they share the point (a second point 0.01 mm away left the profile open)', () => {
  // p1 sits where the solver put it, on the true spline, 0.005 mm off the drawn outline the spline is cut along
  const m = readSketch([...SPLINE, 'point a 25mm -20mm', 'point p1 25mm 12.905mm', 'online p1 s', 'line l1 a p1', 'vertical l1',
    'point c 45mm -20mm', 'point d 45mm 30mm', 'line l2 c d'], []);
  const out = lines(trimEdge(m, 's', 0.035, 0.008, OUTLINE));
  assert.ok(out.some(text => /^spline s5 s1 .*\bs2 .*\bp1$/.test(text)), out.join(' | '));
  assert.ok(!out.includes('online p1 s'), 'the rule on the old spline goes: p1 is the new spline\'s end');
  assert.ok(!out.some(text => /^online p\d+ l1$/.test(text)), 'no second point on l1');
});
test('Trim a spline at lines that end on it (held by online, off its drawn outline): it is cut there, not deleted whole', () => {
  // both arms end on the true spline, just under the outline, so the outline never crosses them
  const m = readSketch([...SPLINE, 'point a 25mm -20mm', 'point p1 25mm 12.85mm', 'online p1 s', 'line l1 a p1', 'point c 45mm -20mm', 'point p2 45mm 6.5mm', 'online p2 s', 'line l2 c p2'], []);
  const left = lines(trimEdge(m, 's', 0.005, 0.0045, OUTLINE));
  assert.ok(left.some(text => /^spline s5 p1 .*\bs3 .*\bs4$/.test(text)), left.join(' | '));
  const both = lines(trimEdge(readSketch(writeSketch(trimEdge(m, 's', 0.005, 0.0045, OUTLINE)), []), 's5', 0.055, 0.014, { s5: OUTLINE.s.slice(2) }));
  assert.ok(both.some(text => /^spline s\d+ p1 .*\bs3 .*p2$/.test(text)), both.join(' | '));
});
test('Trim a line: the rules that still hold stay on the piece they belong to (before, all but level and upright were lost)', () => {
  const m = readSketch(['point a 0mm 0mm', 'point b 100mm 0mm', 'line l1 a b', 'point c 30mm -20mm', 'point x 30mm 0mm', 'line l2 c x', 'online x l1', 'perpendicular l1 l2',
    'dim angle l1 #0', 'point d 60mm -20mm', 'point e 60mm 20mm', 'line l3 d e', 'equal l1 l3'], ['10']);
  assert.deepEqual(lines(trimEdge(m, 'l1', 0.08, 0)).slice(-4), ['line l1 a p1', 'online x l1', 'perpendicular l1 l2', 'dim angle l1 #0'], 'equal goes: the piece is shorter');
  const middle = lines(trimEdge(m, 'l1', 0.045, 0));
  assert.ok(middle.includes('perpendicular l1 l2') && !middle.includes('online x l1'), 'x is now an end of the piece: no hold needed');
});
test('Trim a spline: a point held on the part that stays is still held, on the new piece', () => {
  const m = readSketch([...SPLINE, 'point a 50mm -20mm', 'point q 50mm 8.5mm', 'online q s', 'line l9 a q', 'point c 25mm -20mm', 'point d 25mm 30mm', 'line l1 c d'], []);
  const out = lines(trimEdge(m, 's', 0.01, 0.0095, OUTLINE));
  assert.ok(out.includes('online q s5') && out.indexOf('online q s5') > out.findIndex(text => text.startsWith('spline s5')), out.join(' | '));
});
test('Mirror and Pattern copy a spline linked to it (solved in tests/test_sketch_open_items.py: the copies add no freedom)', () => {
  const m = readSketch(['point s1 10mm 0mm', 'point s2 20mm 15mm', 'point s3 40mm 5mm', 'spline s s1 s2 s3', 'point a 0mm -10mm', 'point b 0mm 30mm', 'line ax a b', 'vertical ax'], []);
  assert.deepEqual(lines(mirrorEdges(m, ['s'], 'ax', true)).slice(-4), ['spline s4 p1 p2 p3', 'symmetric s1 p1 ax', 'symmetric s2 p2 ax', 'symmetric s3 p3 ax']);
  assert.deepEqual(lines(patternEdges(m, ['s'], 2, 0.05, 0, true)).slice(-7), ['spline s4 p1 p2 p3', 'dim dx s1 p1 #0', 'horizontal s1 p1', 'dim dx s2 p2 #0', 'horizontal s2 p2', 'dim dx s3 p3 #0', 'horizontal s3 p3']);
});
test('Trim Outside on a line between two bounds keeps its rules on the pieces too', () => {
  const m = readSketch(['point a 0mm 0mm', 'point b 100mm 0mm', 'line l1 a b', 'point c 10mm -20mm', 'point x 10mm 0mm', 'line l2 c x', 'online x l1', 'perpendicular l1 l2',
    'point d 40mm -20mm', 'point e 40mm 20mm', 'line l3 d e', 'point f 60mm -20mm', 'point g 60mm 20mm', 'line l4 f g'], []);
  const out = lines(trimBetween(m, 'l3', 'l4', 'l1', 'outside', [0.05, 0]));
  assert.ok(out.includes('online x l1') && out.includes('perpendicular l1 l2'), out.join(' | '));
});

// Rule marks on a small shape as one chip (the user picked option A, 2026-11-25)
import { shapesOf, chipText, chippedShapes } from './src/sketch/sketchChips.js';
const SLOT = ['point a 0mm 0mm', 'point b 10mm 0mm', 'point c 10mm 4mm', 'point d 0mm 4mm', 'point e 30mm 30mm', 'point f 80mm 30mm', 'line l1 a b', 'line l2 b c', 'line l3 c d',
  'line l4 d a', 'line l5 e f', 'circle c1 e 3mm'];
test('Shapes: edges joined by a point are one shape, a lone line and a circle on its end make another', () => {
  const { shapeOf } = shapesOf(readSketch(SLOT, []));
  assert.equal(new Set(['l1', 'l2', 'l3', 'l4', 'a', 'c'].map(name => shapeOf.get(name))).size, 1);
  assert.equal(shapeOf.get('l5'), shapeOf.get('c1'));
  assert.notEqual(shapeOf.get('l1'), shapeOf.get('l5'));
});
test('The chip text names each mark once with its count', () => {
  assert.equal(chipText(['T', 'T', '=', 'T', 'H', '=', 'T']), 'T4 =2 H');
});
test('Only a small or thin shape with three or more plain marks gets a chip', () => {
  const model = readSketch(SLOT, []), screen = scale => ([u, v]) => [u * scale, -v * scale];
  const owners = ['l1', 'l2', 'l3', 'l5', 'c1', 'l5'];
  const at4 = chippedShapes(model, owners, screen(4000)), slot = at4.shapeOf.get('l1'), line = at4.shapeOf.get('l5');
  assert.ok(at4.chipped.has(slot), 'a 40 x 16 px slot');
  assert.ok(!at4.chipped.has(line), 'a 200 x 24 px line and circle: thin but long, its marks have room');
  assert.ok(!chippedShapes(model, owners, screen(12000)).chipped.has(slot), 'zoomed in, 120 x 48 px: the marks show one by one');
  assert.ok(!chippedShapes(model, ['l1', 'l2'], screen(4000)).chipped.has(slot), 'two marks are no crowd');
});

// Fully define's values in rows outside the outline (the user picked option C, 2026-11-25)
import { placeOutside } from './src/sketch/sketchFullDefine.js';
import { dimBase } from './src/sketch/sketchModel.js';
test('Fully define values go above (across) and right (up) of the outline, the shorter nearer, side by side when they fit', () => {
  const pts = ['point p1 10mm 0mm', 'point p2 60mm 0mm', 'point p3 60mm 30mm', 'point p4 10mm 30mm', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1'];
  const before = readSketch(pts, []);
  const after = readSketch([...pts, 'dim dx O p1 #0', 'dim dy O p1 #1', 'dim dx O p2 #2', 'dim dy O p3 #3', 'circle c1 p1 2mm'], ['10 mm', '0 mm', '60 mm', '30 mm']);
  const px = 0.0002;      // 5000 px a metre: the 50 mm rectangle is 250 px
  const out = placeOutside(before, after, px), spot = item => { const b = dimBase(out, item); return [b[0] + item.at[0], b[1] + item.at[1]]; };
  const dims = out.items.filter(item => item.t === 'dim'), [dx1, dy1, dx2, dy3] = dims;
  assert.ok(dims.every(item => item.at), 'every added value is placed');
  for (const item of [dx1, dx2]) assert.ok(spot(item)[1] > 0.03, 'across values above the top (30 mm)');
  for (const item of [dy1, dy3]) assert.ok(spot(item)[0] > 0.06, 'up values right of the right side (60 mm)');
  assert.ok(Math.abs(spot(dx1)[1] - spot(dx2)[1]) < 1e-9, '10 mm and 60 mm values are far enough apart to share the first row');
  assert.deepEqual([spot(dx1)[0], spot(dy3)[1]].map(n => Number(n.toFixed(6))), [0.005, 0.015], 'each stays in line with what it measures');
  assert.equal(placeOutside(after, after, px), after, 'nothing added: nothing moves');
});
test('Fully define values too close to share a row stack, the shorter nearer the shape', () => {
  const pts = ['point p1 2mm 0mm', 'point p2 6mm 5mm', 'line l1 p1 p2'];
  const out = placeOutside(readSketch(pts, []), readSketch([...pts, 'dim dx O p2 #0', 'dim dx O p1 #1'], ['6 mm', '2 mm']), 0.0002);
  const [far, near] = out.items.filter(item => item.t === 'dim');
  assert.ok(near.at[1] + dimBase(out, near)[1] < far.at[1] + dimBase(out, far)[1]);
});
