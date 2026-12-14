import assert from 'node:assert/strict';
import test from 'node:test';
import { addConverted, arcGeometry, chainsToCurves, readSketch } from './src/sketch/sketchModel.js';

// Pass 7 (cover plate): Face edges on a face with rounded corners brought each R8 corner in as a run of mesh chords (56 edges). The chords are
// read back as what they are: one arc per corner, one line per side, as SolidWorks' Convert Entities gives.
const rounded = (w, h, r, chords = 13, shuffle = false, splitSides = 1) => {
  const corners = [[w / 2 - r, h / 2 - r, 0], [-w / 2 + r, h / 2 - r, 90], [-w / 2 + r, -h / 2 + r, 180], [w / 2 - r, -h / 2 + r, 270]];
  const loop = [];
  for (const [cx, cy, a0] of corners) for (let k = 0; k <= chords; k++) { const a = (a0 + 90 * k / chords) * Math.PI / 180; loop.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]); }
  const pts = [];      // each straight side may come in several pieces
  loop.forEach((p, i) => { pts.push(p); const q = loop[(i + 1) % loop.length]; if ((i + 1) % (chords + 1) === 0) for (let s = 1; s < splitSides; s++) pts.push([p[0] + (q[0] - p[0]) * s / splitSides, p[1] + (q[1] - p[1]) * s / splitSides]); });
  const segments = pts.map((p, i) => [p, pts[(i + 1) % pts.length]]);
  return shuffle ? segments.map((s, i) => (i % 2 ? [s[1], s[0]] : s)).reverse() : segments;
};

test('a rounded rectangle from the mesh comes back as four lines and four arcs', () => {
  const curves = chainsToCurves(rounded(100, 60, 8));
  assert.equal(curves.filter(c => c.t === 'line').length, 4);
  assert.equal(curves.filter(c => c.t === 'arc').length, 4);
  for (const arc of curves.filter(c => c.t === 'arc')) assert.ok(Math.abs(Math.hypot(arc.a[0] - arc.c[0], arc.a[1] - arc.c[1]) - 8) < 1e-6);
});

test('a centre fitted through single-precision points comes back round', () => {
  const noisy = rounded(100, 60, 8).map(seg => seg.map(p => p.map(x => Math.fround(x + (Math.abs(x) % 7 === 0 ? 0 : 1e-5)))));
  for (const arc of chainsToCurves(noisy).filter(c => c.t === 'arc')) for (const x of arc.c) assert.ok(Math.abs(Math.abs(x) - Math.round(Math.abs(x))) < 1e-9, `centre ${arc.c}`);
});

test('segments in any order and direction, straight sides in pieces: still four and four', () => {
  const curves = chainsToCurves(rounded(100, 60, 8, 9, true, 3));
  assert.deepEqual([curves.filter(c => c.t === 'line').length, curves.filter(c => c.t === 'arc').length], [4, 4]);
});

test('in the sketch: closed, the arcs bulge outward (a quarter each), the points shared', () => {
  const m = addConverted(readSketch([], []), rounded(100, 60, 8));
  const arcs = m.items.filter(item => item.t === 'arc'), lines = m.items.filter(item => item.t === 'line');
  assert.equal(arcs.length, 4); assert.equal(lines.length, 4);
  for (const arc of arcs) {
    const g = arcGeometry(m, arc);
    assert.ok(Math.abs(g.sweep - Math.PI / 2) < 1e-6, `quarter turn, got ${g.sweep}`);
    assert.ok(Math.hypot(g.mid[0], g.mid[1]) > Math.hypot(g.c[0], g.c[1]), 'the arc is outside its centre');
  }
  const ends = [...arcs, ...lines].flatMap(item => [item.a, item.b]);
  for (const name of new Set(ends)) assert.equal(ends.filter(other => other === name).length, 2, `${name} joins two shapes`);
});

test('a polygon with sharp corners stays lines, a ring stays a circle', () => {
  const square = [[0, 0], [10, 0], [10, 10], [0, 10]].map((p, i, all) => [p, all[(i + 1) % 4]]);
  assert.deepEqual(chainsToCurves(square).map(c => c.t), ['line', 'line', 'line', 'line']);
  const ring = Array.from({ length: 24 }, (_, k) => [5 * Math.cos(k * Math.PI / 12), 5 * Math.sin(k * Math.PI / 12)]).map((p, i, all) => [p, all[(i + 1) % all.length]]);
  const m = addConverted(readSketch([], []), ring);
  assert.equal(m.items.filter(item => item.t === 'circle').length, 1);
});

test('deleting the shapes an offset is made from deletes the offset too (and trims the construction list)', async () => {
  const { removeSelected } = await import('./src/sketch/sketchModel.js');
  const m = readSketch(['point p1 0mm 0mm', 'point p2 10mm 0mm', 'point p3 10mm 10mm', 'line l1 p1 p2', 'line l2 p2 p3', 'construction l1 l2', 'offset of1 -#0 l1 l2'], ['2 mm']);
  const gone = removeSelected(m, new Set(['e:l1']));
  assert.equal(gone.items.some(item => item.t === 'raw' && /^offset/.test(item.text)), false, 'the offset of l1 went with it');
  assert.deepEqual(gone.items.find(item => item.t === 'construction')?.refs, ['l2']);
  assert.equal(gone.dims.length, 0, 'its distance entry went too');
});
