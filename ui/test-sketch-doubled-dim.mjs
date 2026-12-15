import assert from 'node:assert/strict';
import test from 'node:test';
import { axisSide, doubledAcross, mirrorPartner, partnerLine, placedTarget, readSketch } from './src/sketch/sketchModel.js';

// Half a plate drawn right of a vertical centre line and mirrored (sketch pass 3): the full width is the distance to the mirror image.
const plate = readSketch([
  'point p1 0mm 70mm', 'axis ax1 O p1', 'vertical ax1',
  'point p4 100mm 30mm', 'point p5 100mm 0mm', 'line l4 p4 p5', 'line l5 p5 O',
  'point p8 -100mm 30mm', 'point p9 -100mm 0mm', 'line l9 p8 p9', 'line l10 p9 O',
  'symmetric p4 p8 ax1', 'symmetric p5 p9 ax1',
  'point p10 70mm 15mm', 'point p11 -70mm 15mm', 'symmetric p10 p11 ax1', 'point lone 50mm 50mm',
]);

test('the side of the centre line a place is on', () => {
  assert.equal(axisSide(plate, 'ax1', [0.05, 0.01]), -axisSide(plate, 'ax1', [-0.05, 0.01]));
  assert.equal(axisSide(plate, 'ax1', [0, 0.03]), 0);
});

test('mirror images: by the symmetric rule, a point on the line is its own, and none without a rule', () => {
  assert.equal(mirrorPartner(plate, 'p10', 'ax1'), 'p11');
  assert.equal(mirrorPartner(plate, 'p9', 'ax1'), 'p5');
  assert.equal(mirrorPartner(plate, 'O', 'ax1'), 'O');
  assert.equal(mirrorPartner(plate, 'lone', 'ax1'), null);
  assert.equal(partnerLine(plate, 'l4', 'ax1'), 'l9');
  assert.equal(partnerLine(plate, 'l5', 'ax1'), 'l10');
});

test('a point to the centre line placed beyond it measures to the mirror image (the full width); on its own side, to the line', () => {
  const pick = { a: 'p10', b: 'O', kind: 'dx', toLine: 'ax1' };
  const beyond = placedTarget(plate, pick, [-0.03, -0.02]);
  assert.equal(beyond.b, 'p11');
  assert.equal(beyond.toLine, undefined);
  assert.equal(beyond.kind, 'dx');
  assert.deepEqual(beyond.at.map(v => Math.round(v * 1e6)), [-30000, -35000]);     // from the middle of p10 and p11 (0, 15 mm)
  assert.deepEqual(placedTarget(plate, pick, [0.03, -0.02]).b, 'O');
  const lone = doubledAcross(plate, { a: 'lone', b: 'O', kind: 'dx', toLine: 'ax1' }, [-0.03, 0]);
  assert.equal(lone.b, 'O', 'no mirror image: to the centre line ...');
  assert.equal(lone.doubled, true, '... holding half of the whole width typed (a revolved profile drawn on one side, pass 4)');
  assert.equal(doubledAcross(plate, { ...lone }, [0.06, 0]).doubled, undefined, 'back on its own side: not doubled');
});

// ---- DM-013: the whole width is the size, so it can be named; the statement holds half of it
const { writeSketch, setAcross, removeSelected } = await import('./src/sketch/sketchModel.js');
const { runSubmitPrompt } = await import('./src/sketch/sketchSubmitPrompt.js');
const { measuredNow } = await import('./src/sketch/sketchGaps.js');
const { previewModel, toDriven } = await import('./src/sketch/sketchDimBox.js');
const { readSizes, writeSizes } = await import('./src/sketch/sketchSizes.js');
const shaft = (line = 'axis m O t', ...more) => readSketch(['point t 0mm 80mm', 'point p -20mm 10mm', 'point q -20mm 40mm', 'line l p q', line, ...more]);
const enter = (model, prompt) => {
  let made = model, problem = '';
  runSubmitPrompt({ prompt, commit: next => { made = next; }, live: { current: { model } }, parameters: [], setProblem: text => { problem = text; }, shownRef: { current: { units: 'mm', decimals: 2 } }, setPrompt() {}, dimText: text => (/[a-z]/.test(text) ? text : `${text} mm`),
    setSelection() {}, setInferred() {}, refitAfterSolve: {}, spotsOf: () => ({}), selectedEdges: () => [], skipped: [], setSkipped() {}, paletteNow: { current: { scaleFirst: false } } });
  return { model: made, problem };
};
test('a diameter across a centre line or a construction line is one size with a name of its own', () => {
  for (const line of ['axis m O t', 'line m O t']) {
    const start = shaft(line, ...(line.startsWith('line') ? ['construction m'] : [])), { model, problem } = enter(start, { a: 'p', b: 'O', kind: 'dx', toLine: 'm', doubled: true, text: 'shaft = 50 mm' });
    assert.equal(problem, '');
    assert.equal(model.dims.at(-1), 'shaft = 50 mm');
    assert.equal(writeSketch(model).at(-1), 'dim dx p O #0*0.5');
    const again = readSketch(writeSketch(model), model.dims);
    assert.deepEqual([again.items.at(-1).value, again.items.at(-1).across], ['#0', true]);
    assert.equal(measuredNow(again, again.items.at(-1)), 40, 'measured across, as it is said');
    assert.equal(writeSketch(toDriven(again, again.items.length - 1)).at(-1), 'ref dx p O', 'a driven one measures the half, and says so');
  }
});
test('two lines across the centre line, and its name in the list of sizes', () => {
  const { model } = enter(shaft(), { betweenOf: { line: 'l', other: 'm' }, doubled: true, text: 'shaft = 50 mm' });
  assert.equal(writeSketch(model).at(-1), 'dim between l m #0*0.5');
  const made = writeSizes({ entities: writeSketch(model), dims: ['shaft := 50 mm'] });
  assert.equal(made.entities.at(-1), 'dim between l m shaft*0.5');
  const read = readSizes({ entities: made.entities, sizes: ['shaft = 50 mm'] });
  assert.equal(read.entities.at(-1), 'dim between l m #0*0.5');
  assert.equal(previewModel(shaft(), { betweenOf: { line: 'l', other: 'm' }, doubled: true, text: '50 mm' }).items.at(-1).across, true);
});
test('one of an older file stays as it was until it is edited, and other halves stay as typed', () => {
  const old = readSketch(['point t 0mm 80mm', 'point p -20mm 10mm', 'axis m O t', 'dim dx p O #0'], ['(40 mm)/2']);
  assert.deepEqual(writeSketch(old), ['point t 0mm 80mm', 'point p -20mm 10mm', 'axis m O t', 'dim dx p O #0']);
  const { model } = enter(old, { index: 0, doubled: true, text: 'shaft = 50 mm' });
  assert.deepEqual([model.dims, writeSketch(model).at(-1)], [['shaft = 50 mm'], 'dim dx p O #0*0.5']);
  const box = readSketch(['point c 0mm 0mm', 'point p 10mm 5mm', 'dim dx c p #0*0.5', 'dim dy c p #1*0.5'], ['20 mm', '10 mm']);
  assert.equal(box.items.at(-1).across, undefined);
  assert.equal(writeSketch(box).at(-1), 'dim dy c p #1*0.5');
  const shared = readSketch(['point t 0mm 80mm', 'point p -20mm 10mm', 'axis m O t', 'dim dx p O #0', 'dim dy O p #0'], ['10 mm']);
  assert.equal(setAcross(shared, 0), false, 'another statement reads the entry');
});
test('on the model the whole width is drawn across the centre line, and a distance to a line runs square to it', async () => {
  const { dimensionMarks } = await import('./src/sketchProfiles.js');
  const rows = ['point t 0mm 80mm', 'point p -20mm 10mm', 'point q -20mm 40mm', 'line l p q', 'axis m O t'], near = (a, b) => assert.ok(a.every((value, index) => Math.abs(value - b[index]) < 1e-9), `${a} ${b}`);
  const points = Object.fromEntries(readSketch(rows).items.filter(item => item.t === 'point').map(item => [item.name, [item.u, item.v]]));
  for (const row of ['dim dx p O #0*0.5', 'dim gap p m #0*0.5', 'dim between l m #0*0.5', 'dim between m l #0*0.5']) {
    const [mark] = dimensionMarks([...rows, row], ['shaft = 40 mm'], points);
    assert.equal(mark.text, '⌀shaft = 40 mm', row);
    near([mark.ends[0][0], mark.ends[1][0]], [-0.02, 0.02]);
    assert.ok(Math.abs(mark.ends[0][1] - mark.ends[1][1]) < 1e-9);
  }
  const [plain] = dimensionMarks([...rows, 'dim gap p m #0'], ['20 mm'], points);
  near(plain.ends.flat(), [-0.02, 0.01, 0, 0.01]);
});
test('the sizes after a deleted one keep their halves', () => {
  const model = readSketch(['point t 0mm 80mm', 'point p -20mm 10mm', 'axis m O t', 'dim dy O p #0', 'dim dx p O #1*0.5'], ['10 mm', '40 mm']), left = removeSelected(model, new Set(['r:3']));
  assert.equal(writeSketch(left).at(-1), 'dim dx p O #0*0.5');
});
