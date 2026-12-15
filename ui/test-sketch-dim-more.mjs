// Sketch dimensions of the dimensioning audit: to the side of a hole (DM-011), along a spline (DM-018, DM-019), across a whole ellipse (DM-023).
import test from 'node:test';
import assert from 'node:assert/strict';
import { addDimension, readSketch, writeItem } from './src/sketch/sketchModel.js';
import { conditionEnds, gapLength, gapStart, pickCondition, setArcConditions } from './src/sketch/sketchArcCondition.js';
import { sketchState } from './src/sketch/sketchStatus.js';
import { alreadyFixed, previewModel } from './src/sketch/sketchDimBox.js';
import { extraRelations, wholeOfHalf } from './src/sketch/sketchDimKinds.js';

const plate = () => readSketch(['point A 0 0', 'point B 100mm 0', 'line L A B', 'point P 50mm 30mm', 'circle K P 5mm']);

test('a size from an edge to the near or far side of a hole', () => {
  const model = plate(), near = [{ condition: 'min', edge: 'K' }];
  assert.ok(Math.abs(gapLength(model, 'P', 'L', near) - 0.025) < 1e-9);
  assert.deepEqual(gapStart(model, 'P', 'L', near).map(c => Math.round(c * 1e6) / 1e6), [0.05, 0.025]);
  assert.equal(conditionEnds(model, 'P', null).length, 1);
  // level lines are measured as dy; picking a side writes the size square to the line
  const box = pickCondition(model, { a: 'P', b: 'A', kind: 'dy', toLine: 'L', text: '30 mm', auto: '30 mm' }, 'P', 'max', value => `${value * 1000} mm`);
  assert.deepEqual(box.gapOf, { point: 'P', line: 'L' });
  assert.equal(Math.round(parseFloat(box.text)), 35);
  const made = addDimension(model, { kind: 'gap', a: 'P', b: 'L', arcs: near }, '20 mm'), text = writeItem(made.items.at(-1));
  assert.equal(text, 'dim gap P L #0 condition min K');
  assert.deepEqual(readSketch([text]).items[0].arcs, near);
  assert.equal(writeItem(setArcConditions(made, 0, [{ condition: 'centre', edge: 'K' }]).items.at(-1)), 'dim gap P L #0');
});

test('a spline has a length, and an ellipse a whole width', () => {
  const model = readSketch(['point A 0 0', 'point B 30mm 20mm', 'point C 60mm 0', 'spline S A B C', 'point M 0 50mm', 'ellipse E M 30mm 10mm']);
  const spline = model.items.find(item => item.t === 'spline');
  assert.ok(extraRelations([], [spline]).includes('pathlength'));
  const long = previewModel(model, { pathOf: ['S'], text: '80 mm' }, [], 'mm');
  assert.equal(writeItem(long.items.at(-1)), 'dim pathlength S #0');
  const wide = previewModel(model, { ellipseAxis: 'E', axis: 'major', doubled: true, text: '70 mm' }, [], 'mm');
  assert.deepEqual([wide.dims.at(-1), writeItem(wide.items.at(-1))], ['70 mm', 'dim major E #0*0.5']);      // the whole width is the size (DM-013)
});

test('a size that is already fixed, and a fillet the build refuses (DM-038, DM-051)', () => {
  assert.equal(alreadyFixed({ solved: true, redundant: [] }, { solved: true, redundant: ['dim dx A B 50 mm'] }), true);
  assert.equal(alreadyFixed({ solved: true }, { solved: false }), true);
  assert.equal(alreadyFixed({ solved: true }, { solved: true, redundant: [] }), false);
  assert.equal(alreadyFixed({ solved: false }, { solved: false }), false);
  assert.equal(sketchState({ solved: { solved: true, dof: 0, profile_message: 'Sketch statement 2 ("fillet f1 r.p2 10.1mm"): a fillet of that radius does not fit: line r.s2 is too short for it' } }).text, 'Fillet f1 is too big');
});

test('Fully define from a line, with diameters and slanted lines (DM-043)', async () => {
  const { datumLines, fullDefineFields, fullyDefine } = await import('./src/sketch/sketchFullDefine.js');
  const model = readSketch(['point A 10mm 0', 'point B 10mm 50mm', 'line up A B', 'point C 40mm 30mm', 'line slope A C', 'point P 30mm 10mm', 'circle K P 4mm']);
  assert.deepEqual(datumLines(model), { upright: ['up'], level: [] });
  assert.ok(fullDefineFields({ datumH: 'up' }, ['A'], datumLines(model)).find(field => field.key === 'datumH').value === 'up');
  // a solver for these three: A and B held, each new size takes one degree
  const solver = loose => async now => { const dims = now.items.filter(item => item.t === 'dim').length, left = Math.max(0, loose.length - dims); return { solved: true, dof: left, redundant: [], points: {}, radii: {}, loose_points: loose.slice(dims).filter(name => name.length === 1 && name !== 'K').filter((name, i, all) => all.indexOf(name) === i), loose_edges: loose.slice(dims).includes('K') ? ['K'] : [] }; };
  const words = out => out.model.items.filter(item => item.t === 'dim').map(writeItem);
  const out = await fullyDefine(model, solver(['P', 'P', 'K']), { datumH: 'up' });
  assert.deepEqual(words(out), ['dim dx A P #0', 'dim dy O P #1', 'dim diameter K #2']);
  assert.equal(out.model.dims[0], '20 mm');
  assert.equal(out.model.dims[2], '8 mm');
  const sloped = await fullyDefine(model, solver(['C', 'C']), { slanted: true });
  assert.equal(words(sloped)[0], 'dim distance A C #0');
  assert.match(words(sloped)[1], /^dim angle slope 45/);
});

test('a run of sizes takes lines and circles (DM-027), and a construction line is a centre line (DM-013)', async () => {
  const { runPick } = await import('./src/sketch/sketchDimKinds.js');
  const { doubledAcross, edgesOf } = await import('./src/sketch/sketchModel.js');
  const model = readSketch(['point A 10mm 0', 'point B 10mm 50mm', 'line up A B', 'point C 40mm 30mm', 'line slope A C', 'circle K C 4mm']), edge = name => edgesOf(model).find(row => row.name === name);
  assert.equal(runPick(model, edge('up')).along, 'dx');
  assert.equal(runPick(model, edge('up')).point.name, 'A');
  assert.equal(runPick(model, edge('K'), 'dx').point.name, 'C');
  assert.match(runPick(model, edge('slope')).problem, /slanted/);
  assert.match(runPick(model, edge('up'), 'dy').problem, /same way/);
  const target = { a: 'C', b: 'A', kind: 'dx', toLine: 'up' };
  assert.equal(doubledAcross(model, target, [-0.03, 0.03]).doubled, undefined);
  const dashed = readSketch(['point A 10mm 0', 'point B 10mm 50mm', 'line up A B', 'point C 40mm 30mm', 'construction up']);
  assert.equal(doubledAcross(dashed, target, [-0.03, 0.03]).doubled, true);
  assert.equal(doubledAcross(dashed, target, [0.03, 0.03]).doubled, undefined);
});
