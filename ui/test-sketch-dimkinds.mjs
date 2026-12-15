import assert from 'node:assert/strict';
import { test } from 'node:test';
import { applyExtraRelation, dimensionBack, arcBetween, arcEndsDimension, arcLengthPlacement, arcReadout, arcReadoutText, extraRelations, signedLabel, halfText, liveAngleText, markMenuItems, midpointOf, newOutlines, outlineOf } from './src/sketch/sketchDimKinds.js';
import { rapidDragged, rapidSketchTool } from './src/sketch/sketchInput.js';
import { typedFields, typedPoint } from './src/sketch/sketchTyped.js';
import { ORIGIN, addDimension, addDriven, addEdge, addMidpoint, addPoint, addPolygon, addRectangle, addSlot, readSketch, writeSketch, addRule, edgesOf, emptySketch, evalDimension, mirrorEdges, patternEdges, pointAt } from './src/sketch/sketchModel.js';

const quarter = () => {   // a quarter arc from (1, 0) to (0, 1) about the origin of its own, counter-clockwise
  let m = emptySketch(); let c, a, b;
  [m, c] = addPoint(m, 0, 0); [m, a] = addPoint(m, 1, 0); [m, b] = addPoint(m, 0, 1);
  let name; [m, name] = addEdge(m, 'arc', { c, a, b, cw: false });
  return { m, c, a, b, name };
};

test('the arc between two end points is found in either order', () => {
  const { m, a, b, name } = quarter();
  assert.equal(arcBetween(m, a, b).name, name); assert.equal(arcBetween(m, b, a).name, name); assert.equal(arcBetween(m, a, 'p9'), null);
});
test('a click on the bulging side measures the arc length, the other side the chord', () => {
  const { m, a, b, name } = quarter();
  assert.deepEqual(arcEndsDimension(m, a, b, [0.9, 0.9]), { arclength: name });
  assert.equal(arcEndsDimension(m, a, b, [0.1, 0.1]), null);
});
test('a half circle decides by the side away from the centre', () => {
  assert.equal(arcLengthPlacement({ c: [0, 0], mid: [0, 1] }, [1, 0], [-1, 0], [0, 2]), true);
  assert.equal(arcLengthPlacement({ c: [0, 0], mid: [0, 1] }, [1, 0], [-1, 0], [0, -2]), false);
});
test('the live angle reads the sector the pointer is in', () => {
  const x = { a: [0, 0], b: [1, 0] }, y = { a: [0, 0], b: [0, 1] };
  assert.equal(liveAngleText(x, y, [1, 1]), '90°');
  assert.equal(liveAngleText(x, { a: [0, 0], b: [1, 1] }, [1, 0.3]), '45°');
  assert.equal(liveAngleText(x, { a: [0, 0], b: [1, 1] }, [-1, 0.5]), '135°');
  assert.equal(liveAngleText(x, { a: [0, 1], b: [1, 1] }, [0, 5]), null);   // parallel
});
test('doubled distance holds half of what is typed', () => {
  assert.ok(Math.abs(evalDimension(halfText('40')) - 0.02) < 1e-12);
  assert.ok(Math.abs(evalDimension(halfText('30 mm')) - 0.015) < 1e-12);
  assert.equal(halfText('w = 40 mm'), null); assert.equal(halfText(''), null);
});
test('a line has one midpoint point, made once', () => {
  let m = emptySketch(), a, b, l; [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 0.04, 0.02); [m, l] = addEdge(m, 'line', { a, b });
  const [m2, p] = midpointOf(m, l);
  assert.deepEqual([pointAt(m2, p).u, pointAt(m2, p).v], [0.02, 0.01]);
  assert.ok(m2.items.some(i => i.t === 'midpoint' && i.a === p && i.b === l));
  const [m3, again] = midpointOf(m2, l); assert.equal(again, p); assert.equal(m3, m2);
  assert.equal(midpointOf(m, 'nope')[1], null);
});
test('rapid sketch: a drag with nothing drawn yet draws a line or rectangle; a short press is a click', () => {
  assert.equal(rapidSketchTool('line', 'line', false), true);
  assert.equal(rapidSketchTool('rect', 'corner', false), true);
  assert.equal(rapidSketchTool('rect', 'centre', false), true);
  assert.equal(rapidSketchTool('rect', 'three', false), false);
  assert.equal(rapidSketchTool('line', 'midpoint', false), false);
  assert.equal(rapidSketchTool('line', 'line', true), false);        // the second press is the second click
  assert.equal(rapidSketchTool('circle', 'centre', false), false);
  assert.equal(rapidSketchTool('line', 'line', false, 2), false);
  assert.equal(rapidDragged([10, 10], [14, 12]), false);
  assert.equal(rapidDragged([10, 10], [60, 12]), true);
  assert.equal(rapidDragged(null, [1, 1]), false);
});
test('mark menus: a dimension, a reference dimension and a relation', () => {
  let m = emptySketch(), a, b, l; [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 0.04, 0); [m, l] = addEdge(m, 'line', { a, b });
  m = addDimension(m, { kind: 'dx', a, b }, '40 mm'); m = addRule(m, 'horizontal', [l]); m = addDriven(m, { kind: 'dy', a, b });
  const names = index => markMenuItems(m, index).map(item => item.run.name);
  const dim = m.items.findIndex(i => i.t === 'dim' && !i.driven), rule = m.items.findIndex(i => i.t === 'horizontal'), driven = m.items.findIndex(i => i.driven);
  // audit SK-060 / SK-058 (2026-12-08): hide this one and flip its arrows come before hiding them all
  assert.deepEqual(names(dim), ['markEdit', 'markDriven', 'markDelete', 'markNote', 'markHideOne', 'markFlip', 'markHide']);
  assert.deepEqual(names(driven), ['markDriving', 'markDelete', 'markNote', 'markHideOne', 'markFlip', 'markHide']);
  assert.deepEqual(names(rule), ['markDelete', 'markHide']);
  assert.deepEqual(markMenuItems(m, 99), []);
  assert.deepEqual(markMenuItems(m, rule).map(i => i.run.arg), [rule, 'rules']);
});
test('relation bar extras: concentric for two rounds, fix for points', () => {
  let m = emptySketch(), c1, c2, e1, e2; [m, c1] = addPoint(m, 0, 0.01); [m, c2] = addPoint(m, 0.002, 0.012);
  [m, e1] = addEdge(m, 'circle', { c: c1, r: 0.005 }); [m, e2] = addEdge(m, 'circle', { c: c2, r: 0.003 });
  const rows = edgesOf(m);
  assert.deepEqual(extraRelations([], rows), ['concentric', 'coradial', 'equallength', 'pathlength']);      // audit SK-034, SK-065 (2026-12-08): coradial and equal curve length join concentric; SK-057 path length
  assert.deepEqual(extraRelations([], [rows[0]]), []);
  assert.deepEqual(extraRelations([c1], []), ['fix']);
  assert.deepEqual(extraRelations([ORIGIN], []), []);
  const merged = applyExtraRelation(m, 'concentric', [], rows);
  const centres = new Set(edgesOf(merged).map(row => row.c)); assert.equal(centres.size, 1);
  const fixed = applyExtraRelation(m, 'fix', [c1, c2], []);
  assert.ok(fixed.items.filter(i => i.t === 'point' && i.fixed).length >= 2);
  assert.ok(e1 && e2);
});
test('copy previews: mirror and pattern outlines are the edges the tool would add', () => {
  let m = emptySketch(), a, b, c, l, axis, circ; [m, a] = addPoint(m, 0.01, 0); [m, b] = addPoint(m, 0.03, 0.01); [m, l] = addEdge(m, 'line', { a, b });
  let p, q; [m, p] = addPoint(m, 0, -0.05); [m, q] = addPoint(m, 0, 0.05); [m, axis] = addEdge(m, 'axis', { a: p, b: q });
  [m, c] = addPoint(m, 0.02, -0.02); [m, circ] = addEdge(m, 'circle', { c, r: 0.004 });
  const mirrored = newOutlines(m, mirrorEdges(m, [l, circ], axis));
  assert.equal(mirrored.length, 2);
  const line = mirrored.find(o => o.length === 2);
  assert.ok(Math.abs(line[0][0] + 0.01) < 1e-9 && Math.abs(line[1][0] + 0.03) < 1e-9, 'x is flipped');
  const patterned = newOutlines(m, patternEdges(m, [l], 3, 0.0, 0.02, false, {}));
  assert.equal(patterned.length, 2);
  assert.deepEqual(newOutlines(m, m), []);
  assert.deepEqual(newOutlines(m, null), []);
  const arcModel = quarter();
  assert.equal(outlineOf(arcModel.m, edgesOf(arcModel.m)[0]).length, 41);
  const end = outlineOf(arcModel.m, edgesOf(arcModel.m)[0]).at(-1);
  assert.ok(Math.abs(end[0]) < 1e-9 && Math.abs(end[1] - 1) < 1e-9, 'the arc ends on its end point');
});
test('a rectangle corner and a polygon or slot centre made on an edge are held there by an online rule', () => {
  let m = emptySketch(), a, b, l, p; [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 0.1, 0); [m, l] = addEdge(m, 'line', { a, b });
  [m, p] = addPoint(m, 0.04, 0); m = addMidpoint(m, p, l, 'online');
  const rect = addRectangle(m, [0.04, 0], [0.07, 0.02], [p, undefined]);
  assert.equal(edgesOf(rect).filter(e => e.t === 'line').length, 5);
  assert.ok(rect.items.some(i => i.t === 'online' && i.a === p && i.b === l), 'the corner is still held on the line');
  assert.equal(rect.items.filter(i => i.t === 'point').length, m.items.filter(i => i.t === 'point').length + 3, 'the held corner is reused: three new points');
  const poly = addPolygon(m, [0.04, 0], [0.04, 0.01], 6, p);
  assert.ok(poly.items.some(i => i.t === 'online' && i.a === p && i.b === l));
  const slot = addSlot(m, [0.04, 0], [0.04, 0.03], 0.005, [p, undefined]);
  assert.ok(slot.items.some(i => i.t === 'online' && i.a === p && i.b === l));
  assert.deepEqual(writeSketch(readSketch(writeSketch(slot))), writeSketch(slot));
});
test('Esc in the Dimension tool takes back one pick', () => {
  assert.deepEqual(dimensionBack(null, { a: 'p1', b: 'p2', place: true }), { draft: { a: 'p1' } });
  assert.deepEqual(dimensionBack(null, { placeAngle: { first: 'l1', second: 'l2' } }), { draft: null, reopenLine: 'l1' });
  assert.deepEqual(dimensionBack(null, { a: 'p1' }), { draft: null });
  assert.deepEqual(dimensionBack({ a: 'p1', b: 'p2', kind: 'dx' }, null), { draft: { a: 'p1' } });
  assert.deepEqual(dimensionBack({ a: 'p1', b: 'p2', line: 'l1' }, null), { draft: null });
  assert.deepEqual(dimensionBack({ anglePts: { a: 'p1', vertex: 'p2', c: 'p3' } }, null), { draft: { a: 'p1', b: 'p2', place: true } });
  assert.deepEqual(dimensionBack({ gapOf: { point: 'p1', line: 'l1' } }, null), { draft: { a: 'p1' } });
  assert.deepEqual(dimensionBack({ a: 'p1', b: 'p2', toLine: 'l9' }, null), { draft: { a: 'p1' } });
  assert.deepEqual(dimensionBack({ index: 2, text: '5' }, null), { draft: null });
  assert.deepEqual(dimensionBack({ edge: 'c1' }, null), { draft: null });
});
test('typed values for the arc and the spline', () => {
  const centre = { arc: 'centre' };
  assert.deepEqual(typedFields('arc', centre, { centre: { at: [0, 0] } }).map(f => f.label), ['Radius']);
  assert.deepEqual(typedFields('arc', centre, { centre: { at: [0, 0] }, start: { at: [1, 0] } }).map(f => f.label), ['Sweep']);
  assert.deepEqual(typedFields('arc', { arc: 'three' }, { a: { at: [0, 0] } }).map(f => f.label), ['Chord']);
  assert.equal(typedFields('arc', { arc: 'three' }, { a: { at: [0, 0] }, b: { at: [1, 0] } }), null);
  assert.deepEqual(typedFields('spline', { spline: 'through' }, null).map(f => f.label), ['X', 'Y']);
  assert.deepEqual(typedFields('spline', { spline: 'control' }, null).map(f => f.label), ['X', 'Y']);      // a control point is typed the same way (checked in the app, 21 Nov)
  const start = typedPoint('arc', { centre: { at: [0, 0] } }, [0.02], [1, 0], centre);
  assert.ok(Math.abs(start[0] - 0.02) < 1e-12 && Math.abs(start[1]) < 1e-12, 'radius goes along the pointer direction');
  const end = typedPoint('arc', { centre: { at: [0, 0] }, start: { at: [0.02, 0] } }, [90], [5, 5], centre);
  assert.ok(Math.abs(end[0]) < 1e-12 && Math.abs(end[1] - 0.02) < 1e-12, 'sweep turns counter-clockwise from the start');
  const chord = typedPoint('arc', { a: { at: [0, 0] } }, [0.05], [0, 3], { arc: 'three' });
  assert.ok(Math.abs(chord[0]) < 1e-12 && Math.abs(chord[1] - 0.05) < 1e-12);
  assert.deepEqual(typedPoint('spline', null, [0.01, -0.02], [0, 0]), [0.01, -0.02]);
  assert.equal(typedPoint('spline', null, [0.01, NaN], [0, 0]), null);
});
test('arc readout: centre variant and three points', () => {
  assert.deepEqual(arcReadout({ centre: { at: [0, 0] } }, [3, 4]), { radius: 5, degrees: null });
  const r = arcReadout({ centre: { at: [0, 0] }, start: { at: [1, 0] } }, [0, 2]);
  assert.ok(Math.abs(r.radius - 1) < 1e-12 && Math.abs(r.degrees - 90) < 1e-9);
  const through = () => ({ center: [0, 0], cw: false });
  const t = arcReadout({ a: { at: [1, 0] }, b: { at: [-1, 0] } }, [0, 1], through);
  assert.ok(Math.abs(t.degrees - 180) < 1e-9);
  assert.equal(arcReadout({ a: { at: [1, 0] }, b: { at: [-1, 0] } }, [0, 1], () => null), null);
  assert.equal(arcReadoutText({ radius: 0.0125, degrees: 90 }), 'R 12.5 mm  90°');
  assert.equal(arcReadoutText({ radius: 0.01, degrees: null }), 'R 10 mm');
});
test('relation bar extras: collinear for two lines, symmetric for two points and a line', () => {
  let m = emptySketch(), a, b, c, d, e, f, g, l1, l2, ax; [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 0.01, 0); [m, c] = addPoint(m, 0.02, 0.003); [m, d] = addPoint(m, 0.03, 0.003);
  [m, l1] = addEdge(m, 'line', { a, b }); [m, l2] = addEdge(m, 'line', { a: c, b: d });
  [m, e] = addPoint(m, -0.01, 0.01); [m, f] = addPoint(m, -0.01, -0.012); [m, g] = addPoint(m, 0.05, 0.05);
  const rows = edgesOf(m);
  assert.deepEqual(extraRelations([], rows), ['collinear', 'pathlength', 'doubleangle']);      // SK-057 (round 3): two lines also give a path length and a doubled angle
  assert.deepEqual(extraRelations([], [rows[0]]), []);
  assert.deepEqual(extraRelations([e, f], [rows[0]]), ['symmetric']);
  assert.deepEqual(extraRelations([a, f], [rows[0]]), []);
  const col = applyExtraRelation(m, 'collinear', [], rows);
  assert.ok(col.items.some(i => i.t === 'collinear' || (i.raw || '').startsWith?.('collinear') || JSON.stringify(i).includes('collinear')));
  const sym = applyExtraRelation(m, 'symmetric', [e, f], [rows[0]]);
  assert.ok(sym.items.some(i => i.t === 'symmetric' && i.a === e && i.b === f && i.line === rows[0].name));
  assert.ok(l1 && l2 && g && ax === undefined);
});
test('a diameter dimension shows the Ø sign once; others are untouched', () => {
  assert.equal(signedLabel('diameter', '12 mm'), 'Ø12 mm');
  assert.equal(signedLabel('diameter', 'Ø12 mm'), 'Ø12 mm');
  assert.equal(signedLabel('radius', '6 mm'), 'R6 mm');
  assert.equal(signedLabel('radius', 'R6 mm'), 'R6 mm');
  assert.equal(signedLabel('dx', '6 mm'), '6 mm');
  assert.equal(signedLabel('radius', '(6 mm)'), '(R6 mm)');
  assert.equal(signedLabel('diameter', '(12 mm)'), '(Ø12 mm)');
});
test('ellipse half-axes drive as dim major and dim minor, and survive a read and write', async () => {
  const { addEllipseDims, removeSelected } = await import('./src/sketch/sketchModel.js');
  let m = emptySketch(), c, e; [m, c] = addPoint(m, 0, 0); [m, e] = addEdge(m, 'ellipse', { c, rx: 0.02, ry: 0.01, turn: 0 });
  const both = addEllipseDims(m, e, '30 mm', '12 mm');
  assert.deepEqual(both.dims, ['30 mm', '12 mm']);
  const lines = writeSketch(both);
  assert.ok(lines.includes(`dim major ${e} #0`) && lines.includes(`dim minor ${e} #1`), lines.join('|'));
  const back = readSketch(lines, both.dims);
  assert.deepEqual(back.items.filter(i => i.t === 'dim').map(i => [i.kind, i.edge, i.value]), [['major', e, '#0'], ['minor', e, '#1']]);
  assert.equal(addEllipseDims(m, e, '', ''), m);
  assert.equal(removeSelected(back, new Set([`e:${e}`])).items.filter(i => i.t === 'dim').length, 0);
});
