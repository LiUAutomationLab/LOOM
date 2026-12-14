// Audit SK-010 (2026-12-08): arc conditions (Centre / Min / Max) on the circle or arc ends of a distance dimension.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { addDimension, addDriven, addEdge, addPoint, emptySketch, readSketch, removeSelected, writeSketch } from './src/sketch/sketchModel.js';
import { conditionEnds, conditionedDistance, conditionedEnds, pickCondition, promptPair, rimPairTarget, rimTarget, setArcConditions, setEndCondition, sideCondition } from './src/sketch/sketchArcCondition.js';
import { scaleToFirstDimension } from './src/sketch/sketchTools.js';

// two circles on one level: k1 radius 10 mm at (0, 0), k2 radius 5 mm at (50, 0) (metres)
const twoCircles = () => {
  let m = emptySketch(), c1, c2, k1, k2;
  [m, c1] = addPoint(m, 0, 0); [m, c2] = addPoint(m, 0.05, 0);
  [m, k1] = addEdge(m, 'circle', { c: c1, r: 0.01 }); [m, k2] = addEdge(m, 'circle', { c: c2, r: 0.005 });
  return { m, c1, c2, k1, k2 };
};

test('the condition is written as readable MT and read back; centre is not written; old sketches stay centre', () => {
  const { m, c1, c2, k1, k2 } = twoCircles();
  const next = addDimension(m, { kind: 'distance', a: c1, b: c2, at: [0, 0.01], arcs: [{ condition: 'min', edge: k1 }, { condition: 'max', edge: k2 }] }, '30 mm');
  const line = writeSketch(next).find(text => text.startsWith('dim distance'));
  assert.equal(line, `dim distance ${c1} ${c2} #0 condition min ${k1} max ${k2} at 0mm 10mm`);
  const back = readSketch([line], ['30 mm']).items[0];
  assert.deepEqual(back.arcs, [{ condition: 'min', edge: k1 }, { condition: 'max', edge: k2 }]);
  assert.deepEqual(back.at, [0, 0.01]);
  assert.equal(readSketch([`ref distance ${c1} ${c2} condition min ${k1}`]).items[0].driven, true);
  assert.deepEqual(readSketch([`ref distance ${c1} ${c2} condition min ${k1}`]).items[0].arcs, [{ condition: 'min', edge: k1 }]);
  const centreOnly = addDimension(m, { kind: 'distance', a: c1, b: c2, arcs: [{ condition: 'centre', edge: k1 }] }, '30 mm');
  assert.equal(writeSketch(centreOnly).find(text => text.startsWith('dim distance')), `dim distance ${c1} ${c2} #0`);
  assert.equal(readSketch([`dim distance ${c1} ${c2} #0`]).items[0].arcs, undefined);
  assert.equal(readSketch([`dim distance ${c1} ${c2} #0 condition near ${k1}`]).items[0].t, 'raw');      // not understood: kept as typed
  const ref = addDriven(m, { kind: 'distance', a: c1, b: c2 });
  assert.equal(addDriven(ref, { kind: 'distance', a: c1, b: c2, arcs: [{ condition: 'min', edge: k1 }] }).items.length, ref.items.length + 1);      // another condition is another reference
});

test('the measured and drawn distance follow the rule: min less the radius, max plus it', () => {
  const { m, c1, c2, k1, k2 } = twoCircles();
  assert.ok(Math.abs(conditionedDistance(m, c1, c2, [{ condition: 'min', edge: k1 }, { condition: 'min', edge: k2 }]) - 0.035) < 1e-12);
  assert.ok(Math.abs(conditionedDistance(m, c1, c2, [{ condition: 'max', edge: k1 }, { condition: 'max', edge: k2 }]) - 0.065) < 1e-12);
  assert.ok(Math.abs(conditionedDistance(m, c1, c2, []) - 0.05) < 1e-12);
  const ends = conditionedEnds(m, c1, c2, [{ condition: 'min', edge: k1 }, { condition: 'max', edge: k2 }]);
  assert.ok(Math.abs(ends[0][0] - 0.01) < 1e-12 && Math.abs(ends[1][0] - 0.055) < 1e-12);
  assert.equal(conditionedEnds(m, c1, c2, [{ condition: 'centre', edge: k1 }]), null);
});

test('Shift on a circle picks the side it was clicked on: the side facing the other end is min', () => {
  const { m, c1, c2, k1, k2 } = twoCircles();
  assert.equal(sideCondition(m, k2, [0.045, 0], c1), 'min');
  assert.equal(sideCondition(m, k2, [0.055, 0], c1), 'max');
  let p; const [withP, name] = addPoint(m, -0.03, 0); p = name;
  assert.deepEqual(rimTarget(withP, p, k1, true, [-0.01, 0]), { a: p, b: c1, arcs: [{ condition: 'min', edge: k1 }], kind: 'distance' });
  assert.deepEqual(rimTarget(withP, p, k1, false, [-0.01, 0]), { a: p, b: c1, arcs: [{ condition: 'centre', edge: k1 }] });      // no Shift: the centre, as before
  assert.equal(rimTarget(withP, c1, k1, true, [0, 0]), null);      // its own centre
  const pair = rimPairTarget(m, { edge: k1, rim: [0.01, 0] }, { other: k2, shift: true, world: [0.045, 0] });
  assert.deepEqual(pair, { a: c1, b: c2, arcs: [{ condition: 'min', edge: k1 }, { condition: 'min', edge: k2 }], kind: 'distance' });
  assert.equal(rimPairTarget(m, { edge: k1 }, { pointName: c1 }), null);
});

test('the value box header changes the condition: a new box re-measures, an existing dimension keeps its value', () => {
  const { m, c1, c2, k1 } = twoCircles();
  const box = { a: c1, b: c2, kind: 'dx', text: '50 mm', auto: '50 mm' };
  assert.deepEqual(conditionEnds(m, c1, c2, []).map(end => [end.point, end.condition]), [[c1, 'centre'], [c2, 'centre']]);
  const picked = pickCondition(m, box, c1, 'min', metres => `${Math.round(metres * 1e4) / 10} mm`);
  assert.equal(picked.kind, 'distance'); assert.equal(picked.text, '40 mm'); assert.deepEqual(picked.arcs, [{ condition: 'min', edge: k1 }]);
  const there = addDimension(m, { kind: 'distance', a: c1, b: c2 }, '50 mm');
  const editBox = { index: 0, kind: 'distance', text: '50 mm' };
  assert.deepEqual(promptPair(there, editBox), { a: c1, b: c2, arcs: [], index: 0 });
  const edited = pickCondition(there, editBox, c2, 'max', () => 'unused');
  assert.equal(edited.text, '50 mm');
  const written = setArcConditions(there, 0, edited.arcs);
  assert.match(writeSketch(written).at(-1), / condition max /);
  assert.equal(setArcConditions(there, 0, undefined), there);
  assert.equal(writeSketch(setArcConditions(written, 0, setEndCondition(written, c1, c2, edited.arcs, c2, 'centre'))).at(-1), `dim distance ${c1} ${c2} #0`);
});

test('a deleted circle takes its condition with it, and scale on the first dimension holds the rim distance', () => {
  const { m, c1, c2, k1, k2 } = twoCircles();
  const held = addDimension(m, { kind: 'distance', a: c1, b: c2, arcs: [{ condition: 'min', edge: k1 }, { condition: 'min', edge: k2 }] }, '70 mm');
  let lined = m, q; [lined, q] = addPoint(lined, 0.05, 0.03); [lined] = addEdge(lined, 'line', { a: c2, b: q });      // a line keeps k2's centre
  lined = addDimension(lined, { kind: 'distance', a: c1, b: c2, arcs: [{ condition: 'min', edge: k1 }, { condition: 'min', edge: k2 }] }, '70 mm');
  assert.equal(writeSketch(removeSelected(lined, new Set([`e:${k2}`]))).at(-1), `dim distance ${c1} ${c2} #0 condition min ${k1}`);
  const scaled = scaleToFirstDimension(m, held, 0.07);      // the rim gap 35 mm becomes 70 mm: everything twice the size
  assert.ok(Math.abs(scaled.items.find(item => item.name === k1).r - 0.02) < 1e-9);
});

test('the editor wires it: Shift picks, the header switch, the drawn rim ends', () => {
  const editor = readFileSync(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8');
  assert.match(readFileSync(new URL('./src/sketch/sketchClick.js', import.meta.url), 'utf8'), /rimTarget\(current, draft\.a, edge\.name, at\.shift, at\.world\)/);      // moved out of the editor (audit SK-046)
  assert.match(readFileSync(new URL('./src/sketch/sketchClick.js', import.meta.url), 'utf8'), /rimPairTarget\(current, target,/);      // moved out of the editor (audit SK-046)
  assert.match(readFileSync(new URL('./src/sketch/DimPromptBox.jsx', import.meta.url), 'utf8'), /<ArcConditionSwitch /);      // the box moved out of the editor (audit SK-046)
  assert.match(editor, /conditionedEnds\(model, item\.a, item\.b, item\.arcs\)/);
  assert.match(readFileSync(new URL('./src/sketch/sketchSubmitPrompt.js', import.meta.url), 'utf8'), /setArcConditions\(setDimension\(/);      // moved out of the editor (audit SK-046)
});
