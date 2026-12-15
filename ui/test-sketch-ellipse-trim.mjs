// Trim an ellipse and an elliptical arc (audit SK-033), and a cut spline that stays where it was.
import assert from 'node:assert/strict';
import test from 'node:test';
import { cornerTrim, derivedPointsOf, edgesOf, pointAt, readSketch, strayOf, trimBetween, trimEdge, writeSketch } from './src/sketch/sketchModel.js';
import { trimNote, trimWithOptions } from './src/sketch/sketchGaps.js';
import { finer, splineThrough } from './src/sketch/sketchSplineFit.js';

const OVAL = ['point c 0 0', 'ellipse e c 30mm 10mm 0', 'dim major e 30mm', 'dim minor e 10mm'], rows = model => writeSketch(model), at = (model, name) => { const p = pointAt(model, name); return [p.u, p.v].map(x => Number((x * 1000).toFixed(3))); };
const earcs = model => rows(model).filter(row => row.startsWith('earc')), ends = (model, row) => row.split(' ').slice(6).map(name => at(model, name));

test('an ellipse cut by a line becomes the arc that is left; its sizes stay on it', () => {
  const made = trimEdge(readSketch([...OVAL, 'point p -40mm 5mm', 'point q 40mm 5mm', 'line l p q'], ['30 mm', '10 mm']), 'e', 0, 0.01), text = rows(made);
  assert.equal(earcs(made).length, 1);
  assert.deepEqual(ends(made, earcs(made)[0]), [[-25.981, 5], [25.981, 5]]);      // counter-clockwise: round below
  assert.ok(text.some(row => /^dim major e\.e /.test(row)) && text.some(row => /^dim minor e\.e /.test(row)), text.join(' | '));
  assert.equal(text.filter(row => / l$/.test(row) && row.startsWith('online')).length, 2, 'both ends are held on the line');
  assert.ok(text.findIndex(row => row.startsWith('earc')) < text.findIndex(row => row.startsWith('dim major')));
});
test('a turned ellipse between two lines, Inside and Outside; nothing crosses it: it goes', () => {
  const start = readSketch(['point c 0 0', 'ellipse e c 30mm 10mm 90', 'point p -20mm 5mm', 'point q 20mm 5mm', 'line l p q', 'point r -20mm -5mm', 'point s 20mm -5mm', 'line k r s']);
  const taken = trimBetween(start, 'l', 'k', 'e', 'outside', [0.01, 0]), kept = trimBetween(start, 'l', 'k', 'e', 'inside', [0.01, 0]);
  assert.deepEqual(ends(taken, earcs(taken)[0]), [[9.86, 5], [9.86, -5]]);
  assert.deepEqual(ends(kept, earcs(kept)[0]), [[9.86, -5], [9.86, 5]]);
  assert.equal(earcs(trimEdge(readSketch(OVAL), 'e', 0, 0.01)).length + rows(trimEdge(readSketch(OVAL), 'e', 0, 0.01)).filter(row => row.startsWith('ellipse')).length, 0);
});
test('an elliptical arc is cut again: two arcs of one ellipse, held equal', () => {
  const start = { ...readSketch(['point c 0 0', 'point a 30mm 0', 'point b -30mm 0', 'earc e c 30mm 10mm 0 a b', 'point p -10mm -20mm', 'point q -10mm 20mm', 'line l p q', 'point r 10mm -20mm', 'point s 10mm 20mm', 'line k r s']) };
  start.made = { edges: [{ t: 'ellipse', name: 'e.e', made: 'e', c: 'c', rx: 0.03, ry: 0.01, construction: true }, ...[1, 2, 3, 4].map(i => ({ t: 'spline', name: `e.k${i}`, made: 'e', points: [] }))], written: {}, parts: {} };
  const made = trimEdge(start, 'e.k2', 0, 0.01);
  assert.deepEqual(earcs(made).map(row => ends(made, row)), [[[30, 0], [10, 9.428]], [[-10, 9.428], [-30, 0]]]);
  assert.ok(rows(made).some(row => /^equal e\.e ea\d+\.e$/.test(row)));
  assert.equal(trimEdge(start, 'e.k2', 0, -0.01), start, 'the part that is not there is not cut');
});
test('Keep cut leaves the rest of the ellipse as construction', () => {
  const made = trimWithOptions(readSketch([...OVAL, 'point p -40mm 5mm', 'point q 40mm 5mm', 'line l p q'], []), 'e', 0, 0.01, null, { keepConstruction: true });
  assert.equal(earcs(made).length, 2);
  assert.ok(rows(made).some(row => /^construction ea\d+\.k1 /.test(row)));
});

test('the points beside the curve that its pieces are written with are not shown', () => {
  const spot = name => [name, { t: 'point', name, u: 0, v: 0 }];
  assert.deepEqual(derivedPointsOf({ ...readSketch(['earc e c 30mm 10mm 0 a b']), derived: Object.fromEntries(['e.p1', 'e.t1', 'r.t1'].map(spot)) }).map(p => p.name), ['e.p1', 'r.t1']);
});

// the kernel's own samples of a spline through these points (mm)
const FIT = [[0.83, -6.29], [10.81, 6.62], [20.14, 4.34], [31.03, -7.85], [41.55, 1.64]];
const DRAWN = [[0.83, -6.29], [1.7330243, -1.2474786], [3.4457311, 2.4168351], [5.8334364, 4.8585218], [8.761456, 6.2331618], [12.0935174, 6.6944052], [15.6208619, 6.3077973], [19.033836, 5.0162493], [22.036649, 2.7795222], [24.5962282, -0.1232983], [26.8562865, -3.1982495], [28.9638288, -5.9473674], [31.06586, -7.8726884], [33.296266, -8.492194], [35.7390207, -7.3845323], [38.46623, -4.1427766], [41.55, 1.64]];
const curve = splineThrough(FIT), outline = Array.from({ length: 65 }, (_, i) => curve.at(curve.ends.at(-1) * i / 64).map(x => x / 1000));
test('the curve the trim works with is the one the kernel draws', () => {
  DRAWN.forEach((spot, i) => { const [u, v] = curve.at(curve.ends.at(-1) * i / 16); assert.ok(Math.hypot(u - spot[0], v - spot[1]) < 1e-6, `${i}: ${u} ${v}`); });
  const fine = finer(outline); assert.equal(fine.length, 64 * 8 + 1);
});
test('a spline cut anywhere stays within 0.01 mm of where it was', () => {
  const base = [...FIT.map(([u, v], i) => `point f${i} ${u}mm ${v}mm`), 'spline s f0 f1 f2 f3 f4'];
  for (const x of [5, 15, 25, 36]) for (const side of [-1, 1]) {
    const start = readSketch([...base, `point p ${x}mm -20mm`, `point q ${x}mm 20mm`, 'line l p q']), spot = outline.find(p => (p[0] * 1000 - x) * side > 3) || outline.at(-1), samples = { s: outline };
    const made = trimEdge(start, 's', ...spot, samples), left = edgesOf(made).filter(row => row.t === 'spline');
    assert.equal(left.length, 1); assert.ok(strayOf(start, made, samples) <= 1e-5, `${x} ${side}: ${strayOf(start, made, samples)}`); assert.ok(left[0].points.length <= 16, String(left[0].points.length));
    assert.equal(trimNote(start, made, samples), '');
  }
  const start = readSketch([...base, 'point p 15mm -20mm', 'point q 15mm 0', 'line l p q']), made = cornerTrim(start, 's', [0.02, 0.0043], 'l', [0.015, -0.01], { s: outline });
  assert.ok(strayOf(start, made, { s: outline }) <= 1e-5);
  const handled = readSketch([...base.slice(0, -1), `${base.at(-1)} handle f2 -40`, 'point p 25mm -20mm', 'point q 25mm 20mm', 'line l p q']);
  assert.match(trimNote(handled, trimEdge(handled, 's', 0.035, -0.0077, { s: outline }), { s: outline }), /handles are gone/);
});

// ---- Corner trim with an elliptical arc (2026-12-14)
const ARC = ['point c 0 0', 'point a 30mm 0', 'point b -30mm 0', 'earc e c 30mm 10mm 0 a b'];      // the upper half
const withArc = rows => ({ ...readSketch([...ARC, ...rows]), made: { edges: [{ t: 'ellipse', name: 'e.e', made: 'e', c: 'c', rx: 0.03, ry: 0.01, construction: true }, ...[1, 2, 3, 4].map(i => ({ t: 'spline', name: `e.k${i}`, made: 'e', points: [] }))], written: {}, parts: {} } });
const spots = (model, ...names) => names.map(name => at(model, name));
test('corner trim: an elliptical arc and a line are cut back to where they meet, and share that point', () => {
  const made = cornerTrim(withArc(['point p 10mm -5mm', 'point q 10mm 20mm', 'line l p q']), 'e.k2', [-0.01, 0.0094], 'l', [0.01, 0.002]);
  const arc = earcs(made)[0].split(' '), line = rows(made).find(row => row.startsWith('line')).split(' ');
  assert.deepEqual(ends(made, earcs(made)[0]), [[10, 9.428], [-30, 0]]);
  assert.deepEqual(spots(made, ...line.slice(2)), [[10, -5], [10, 9.428]]);
  assert.ok(line.includes(arc[6]), 'one point, shared');
  assert.ok(!rows(made).some(row => /^point (a|q) /.test(row)), 'the ends that were cut off are gone');
});
test('corner trim: the other side clicked, a line that is too short, an arc that is too short', () => {
  const far = cornerTrim(withArc(['point p 10mm 1mm', 'point q 10mm 5mm', 'line l p q']), 'e.k1', [0.025, 0.0055], 'l', [0.01, 0.002]);
  assert.deepEqual(ends(far, earcs(far)[0]), [[30, 0], [10, 9.428]]);
  assert.deepEqual(spots(far, ...rows(far).find(row => row.startsWith('line')).split(' ').slice(2)), [[10, 1], [10, 9.428]]);
  const longer = cornerTrim(withArc(['point p -25mm -20mm', 'point q -25mm -1mm', 'line l p q']), 'e.k4', [-0.029, 0.0025], 'l', [-0.025, -0.01]);
  assert.deepEqual(ends(longer, earcs(longer)[0]), [[30, 0], [-25, -5.528]]);      // round past its end to the corner below
});
test('corner trim: an elliptical arc and an arc; two elliptical arcs; one they never meet', () => {
  const both = cornerTrim(withArc(['point d 20mm 0', 'point f 35mm 0', 'point g 5mm 0', 'arc k d f g']), 'e.k2', [-0.01, 0.0094], 'k', [0.02, 0.015]);
  const arc = earcs(both)[0].split(' '), other = rows(both).find(row => row.startsWith('arc')).split(' ');
  assert.ok(other.includes(arc[6]) || other.includes(arc[7]), rows(both).join(' | '));
  const start = withArc(['point d 0 10mm', 'point f 12mm 10mm', 'point g -12mm 10mm', 'earc h d 12mm 20mm 0 f g']);
  start.made.edges.push({ t: 'ellipse', name: 'h.e', made: 'h', c: 'd', rx: 0.012, ry: 0.02, construction: true }, ...[1, 2, 3, 4].map(i => ({ t: 'spline', name: `h.k${i}`, made: 'h', points: [] })));
  const two = cornerTrim(start, 'e.k2', [-0.005, 0.0098], 'h.k1', [0.008, 0.025]), [one, next] = earcs(two).map(row => row.split(' ').slice(6));
  assert.equal(earcs(two).length, 2); assert.ok(one.some(name => next.includes(name)), rows(two).join(' | '));
  const apart = withArc(['point p -10mm 40mm', 'point q 10mm 40mm', 'line l p q']);
  assert.equal(cornerTrim(apart, 'e.k2', [0, 0.01], 'l', [0, 0.04]), apart);
  const whole = readSketch([...OVAL, 'point p 10mm -20mm', 'point q 10mm 20mm', 'line l p q']);
  assert.equal(cornerTrim(whole, 'e', [0, 0.01], 'l', [0.01, 0]), whole, 'a whole ellipse has no end to cut back');
});
