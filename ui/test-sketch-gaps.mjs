import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readSketch, edgesOf, isConstruction, pointAt, writeSketch, addDimension, readPattern } from './src/sketch/sketchModel.js';
import { trimWithOptions, radialKind, radialSign, plainDimension, rewriteDimension, overridable, suspendDims, restoreDims, linearInstances, patternWithSkip,
  circularInstances, circularPattern, linearOrbs, circularOrbs, toggleSkip, loupeView, loupeZoom, startsBox, gapsOf,
  measuredNow, plainAngle, patternRule, upToReference, loupeToSketch } from './src/sketch/sketchGaps.js';

const cross = () => readSketch(['point a 0 0.02', 'point b 0.06 0.02', 'point c 0.02 0', 'point d 0.02 0.04', 'point e 0.04 0', 'point f 0.04 0.04', 'line h a b', 'line v1 c d', 'line v2 e f']);
const solid = model => edgesOf(model).filter(edge => !isConstruction(model, edge.name));
const lengthOf = (model, edge) => { const p = pointAt(model, edge.a), q = pointAt(model, edge.b); return Math.hypot(q.u - p.u, q.v - p.v); };

test('Trim: the middle between two crossings stays as a construction line', () => {
  const base = cross(), plain = trimWithOptions(base, 'h', 0.03, 0.02, null, {});
  assert.ok(solid(plain).length >= 4);
  const kept = trimWithOptions(base, 'h', 0.03, 0.02, null, { keepConstruction: true });
  const made = edgesOf(kept).filter(edge => isConstruction(kept, edge.name));
  assert.equal(made.length, 1);
  assert.ok(Math.abs(lengthOf(kept, made[0]) - 0.02) < 1e-9, 'the span between the two crossings');
  assert.equal(edgesOf(kept).length, edgesOf(plain).length + 1);
});

test('Trim: an edge with no crossing becomes construction whole', () => {
  const lone = readSketch(['point a 0 0', 'point b 0.05 0', 'line l a b']);
  const kept = trimWithOptions(lone, 'l', 0.02, 0, null, { keepConstruction: true });
  assert.ok(isConstruction(kept, 'l'));
  assert.equal(edgesOf(kept).length, 1);
  assert.equal(edgesOf(trimWithOptions(lone, 'l', 0.02, 0, null, {})).length, 0);
});

test('Trim: the end piece clicked beyond the last crossing is kept as construction', () => {
  const kept = trimWithOptions(cross(), 'h', 0.055, 0.02, null, { keepConstruction: true });
  const made = edgesOf(kept).filter(edge => isConstruction(kept, edge.name));
  assert.equal(made.length, 1);
  assert.ok(Math.abs(lengthOf(kept, made[0]) - 0.02) < 1e-9);
});

test('Trim: ignore construction leaves a construction edge alone; a trimmed construction edge stays construction', () => {
  const base = cross(), marked = { ...base, items: [...base.items, { t: 'construction', refs: ['h'] }] };
  assert.equal(trimWithOptions(marked, 'h', 0.03, 0.02, null, { ignoreConstruction: true }), marked);
  const cut = trimWithOptions(marked, 'h', 0.03, 0.02, null, {});
  assert.ok(edgesOf(cut).filter(edge => !['v1', 'v2'].includes(edge.name)).every(edge => isConstruction(cut, edge.name)));
  assert.notEqual(cut, marked);
});

test('Trim: a cut arc keeps the removed arc as construction; an opened circle keeps the other way round', () => {
  const arc = readSketch(['point o 0 0', 'point a 0.02 0', 'point b -0.02 0', 'arc k1 o a b', 'point p 0 0.03', 'point q 0 -0.01', 'line cut p q']);
  const kept = trimWithOptions(arc, 'k1', 0.0141, 0.0141, null, { keepConstruction: true });
  const made = edgesOf(kept).filter(edge => edge.t === 'arc' && isConstruction(kept, edge.name));
  assert.equal(made.length, 1);
  const circle = readSketch(['point o 0 0', 'circle c1 o 0.02', 'point p -0.03 0.01', 'point q 0.03 0.01', 'line l p q']);
  const open = trimWithOptions(circle, 'c1', 0, 0.02, null, { keepConstruction: true });
  assert.equal(edgesOf(open).filter(edge => edge.t === 'arc').length, 2);
  assert.equal(edgesOf(open).filter(edge => edge.t === 'arc' && isConstruction(open, edge.name)).length, 1);
  assert.equal(writeSketch(open).filter(line => /^arc/.test(line)).length, 2);
});

test('gapsOf finds what the pieces leave', () => {
  assert.deepEqual(gapsOf([[0, 0.3], [0.7, 1]], 1), [[0.3, 0.7]]);
  assert.deepEqual(gapsOf([], 1), [[0, 1]]);
  assert.deepEqual(gapsOf([[0, 1]], 1), []);
});

const shaft = () => readSketch(['point a 0 0', 'point b 0.1 0', 'axis ax a b', 'point t 0.03 0.015', 'point s 0.06 0.015', 'point m 0.03 -0.015', 'symmetric t m ax']);
test('a point picked with a centre line: same side radius, beyond it diameter', () => {
  const model = shaft(), target = { toLine: 'ax', a: 't' };
  assert.equal(radialKind(model, target, [0.03, 0.03]), 'radius');
  assert.equal(radialKind(model, target, [0.03, -0.03]), 'diameter');
  assert.equal(radialKind(model, { toLine: 'ax', a: 'a' }, [0, 1]), null);
  assert.equal(radialKind(model, { toLine: 'zz', a: 't' }, [0, 1]), null);
});
test('the sign of a distance to a centre line: R across, Ø between mirror points, none along it', () => {
  const base = shaft();
  const radius = addDimension(base, { kind: 'dy', a: 'a', b: 't' }, '15 mm'), width = addDimension(base, { kind: 'dy', a: 'm', b: 't' }, '30 mm'), along = addDimension(base, { kind: 'dx', a: 't', b: 's' }, '30 mm');
  assert.equal(radialSign(radius, radius.items.at(-1)), 'R');
  assert.equal(radialSign(width, width.items.at(-1)), 'Ø');
  assert.equal(radialSign(along, along.items.at(-1)), '');
});

test('plain dimension texts are read and rewritten, others are not', () => {
  assert.deepEqual(plainDimension('25 mm'), { name: '', mm: 25 });
  assert.deepEqual(plainDimension('w = 12.5 mm'), { name: 'w', mm: 12.5 });
  assert.equal(plainDimension('(60 mm)/2'), null);
  assert.equal(plainDimension('inputs.height'), null);
  assert.equal(rewriteDimension('w = 12.5 mm', 30), 'w = 30 mm');
  assert.equal(rewriteDimension('25 mm', 40.12345), '40.123 mm');
  assert.equal(rewriteDimension('a + b', 3), null);
});

const dimensioned = () => addDimension(addDimension(readSketch(['point a 0 0', 'point b 0.05 0', 'point c 0.05 0.03', 'line l1 a b', 'line l2 b c']), { kind: 'distance', a: 'a', b: 'b' }, '50 mm'), { kind: 'dy', a: 'b', b: 'c' }, 'h = 30 mm');
test('override on drag: the dimensions on the moved point are set aside, then drive again with the new value', () => {
  const model = dimensioned();
  assert.equal(overridable(model, ['b']).length, 2);
  const { model: loose, held } = suspendDims(model, ['b']);
  assert.equal(held.length, 2);
  assert.ok(loose.items.filter(item => item.t === 'dim').every(item => item.driven));
  assert.equal(writeSketch(loose).filter(line => line.startsWith('ref')).length, 2);
  const dragged = { ...loose, items: loose.items.map(item => item.t === 'point' && item.name === 'b' ? { ...item, u: 0.07, v: 0.01 } : item.t === 'point' && item.name === 'c' ? { ...item, u: 0.07, v: 0.04 } : item) };
  const { model: back, changed } = restoreDims(dragged, held);
  assert.ok(back.items.filter(item => item.t === 'dim').every(item => !item.driven));
  assert.equal(back.dims[1], 'h = 30 mm');
  assert.equal(back.dims[0], `${Number((Math.hypot(0.07, 0.01) * 1000).toFixed(3))} mm`);
  assert.equal(changed.length, 1);
  assert.deepEqual(model.dims, ['50 mm', 'h = 30 mm'], 'the original model is untouched');
});
test('override on drag: a dimension holding both ends of a moving edge, a reference and an expression are left alone', () => {
  const model = dimensioned();
  assert.equal(overridable(model, ['a', 'b']).length, 1);      // only the dy b-c has one end outside
  const param = { ...model, dims: ['inputs.width', 'h = 30 mm'] };
  assert.equal(overridable(param, ['b']).length, 1);
  assert.equal(suspendDims(param, ['zz']).held.length, 0);
});

test('linear instances match the places patternEdges puts the copies', () => {
  const rule = readPattern('3, 20, 0');
  assert.deepEqual(linearInstances(rule).map(row => row.key), ['1,0', '2,0']);
  const centre = readPattern('3, 20, 0, 2, 0, 15, centre');
  const keys = linearInstances(centre).map(row => row.key);
  assert.equal(keys.length, 3 * 2 - 1);
  assert.ok(keys.includes('-1,0') && keys.includes('1,0'));
});
test('a pattern leaves out the skipped instances', () => {
  const base = readSketch(['point a 0 0', 'point b 0.01 0', 'line l a b']), rule = readPattern('4, 20, 0');
  assert.equal(edgesOf(patternWithSkip(base, ['l'], rule, [])).length, 4);
  const skipped = patternWithSkip(base, ['l'], rule, ['2,0']);
  const starts = edgesOf(skipped).map(edge => Number((pointAt(skipped, edge.a).u * 1000).toFixed(3))).sort((x, y) => x - y);
  assert.deepEqual(starts, [0, 20, 60]);
  assert.equal(edgesOf(patternWithSkip(base, ['l'], rule, ['0,0'])).length, 4, 'the original cannot be skipped');
});
test('circular instances and a skipped one', () => {
  assert.deepEqual(circularInstances(4, 360).map(row => row.key), ['1', '2', '3']);
  assert.ok(Math.abs(circularInstances(4, 180)[2].turn - Math.PI) < 1e-12);
  assert.deepEqual(circularInstances(1, 360), []);
  const base = readSketch(['point a 0.03 0', 'point b 0.04 0', 'line l a b']);
  const made = circularPattern(base, ['l'], [0, 0], 4, 360, ['2']);
  assert.equal(edgesOf(made).length, 3);
  const heads = edgesOf(made).map(edge => pointAt(made, edge.a)).map(p => [Math.round(p.u * 1000), Math.round(p.v * 1000)].join());
  assert.ok(heads.includes('30,0') && heads.includes('0,30') && heads.includes('0,-30') && !heads.includes('-30,0'));
});
test('orbs sit on the instances and carry their skipped state', () => {
  const base = readSketch(['point a 0 0', 'point b 0.01 0', 'line l a b']);
  const orbs = linearOrbs(base, ['l'], readPattern('3, 20, 10'), ['2,0']);
  assert.equal(orbs.length, 2);
  assert.ok(Math.abs(orbs[0].at[0] - 0.025) < 1e-12 && Math.abs(orbs[0].at[1] - 0.01) < 1e-12);
  assert.deepEqual(orbs.map(orb => orb.skipped), [false, true]);
  const round = circularOrbs(readSketch(['point a 0.03 0', 'point b 0.04 0', 'line l a b']), ['l'], [0, 0], 4, 360);
  assert.equal(round.length, 3);
  assert.ok(Math.abs(round[0].at[0]) < 1e-9 && Math.abs(round[0].at[1] - 0.035) < 1e-9);
  assert.deepEqual(toggleSkip([], '2'), ['2']); assert.deepEqual(toggleSkip(['2', '3'], '2'), ['3']);
});

test('the loupe sits beside the pointer, inside the sketch, and shows a smaller area', () => {
  const size = { w: 800, h: 600 }, view = loupeView([400, 300], size, { radius: 70, zoom: 3 });
  assert.ok(view.centre[0] < 400 && view.centre[1] < 300);
  assert.ok(Math.abs(view.viewBox[2] - 140 / 3) < 1e-9 && Math.abs(view.viewBox[0] - (400 - 70 / 3)) < 1e-9);
  const corner = loupeView([10, 10], size);
  assert.ok(corner.centre[0] > 10 && corner.centre[1] > 10, 'turns to the other side at the corner');
  const far = loupeView([790, 590], size);
  assert.ok(far.centre[0] + far.radius <= 800 && far.centre[1] + far.radius <= 600);
  assert.ok(loupeZoom(3, 1) > 3 && loupeZoom(3, -1) < 3 && loupeZoom(8, 1) === 8 && loupeZoom(2, -1) === 2);
});
test('Select over Geometry starts a box on a shape', () => {
  assert.equal(startsBox({ tool: 'select', overGeometry: false, onPick: true }), false);
  assert.equal(startsBox({ tool: 'select', overGeometry: true, onPick: true }), true);
  assert.equal(startsBox({ tool: 'select', overGeometry: false, onPick: false }), true);
  assert.equal(startsBox({ tool: 'line', overGeometry: true, onPick: false }), false);
});

// ---- override on drag: radius, diameter and angle
const moveTo = (model, moves) => ({ ...model, items: model.items.map(item => item.t === 'point' && moves[item.name] ? { ...item, u: moves[item.name][0], v: moves[item.name][1] } : item) });
const arcModel = () => addDimension(readSketch(['point c 0 0 fixed', 'point a 0.02 0', 'point b 0 0.02', 'arc k c a b']), { kind: 'radius', edge: 'k' }, '20 mm');
test('override on drag: an arc radius follows a dragged end, centre or diameter', () => {
  const model = arcModel();
  assert.equal(overridable(model, ['a']).length, 1);
  assert.equal(overridable(model, ['c']).length, 1);
  assert.equal(overridable(model, ['a', 'b', 'c']).length, 0, 'the whole arc slides: its radius is the same');
  assert.equal(overridable(model, ['b']).length, 0, 'the point on the rim only turns the arc');
  const { model: loose, held } = suspendDims(model, ['a']);
  assert.ok(loose.items.find(item => item.kind === 'radius').driven);
  assert.ok(writeSketch(loose).some(line => line.startsWith('ref radius k')));
  const { model: back, changed } = restoreDims(moveTo(loose, { a: [0.03, 0], b: [0, 0.03] }), held);
  assert.equal(back.dims[0], '30 mm');
  assert.deepEqual(changed.map(row => [row.from, row.to, row.unit]), [[20, 30, 'mm']]);
  const wide = addDimension(readSketch(['point c 0 0 fixed', 'point a 0.02 0', 'point b 0 0.02', 'arc k c a b']), { kind: 'diameter', edge: 'k' }, 'd = 40 mm');
  const set = suspendDims(wide, ['a']);
  assert.equal(restoreDims(moveTo(set.model, { a: [0.025, 0] }), set.held).model.dims[0], 'd = 50 mm');
});
test('override on drag: a circle (its centre does not change its radius), a named or parameter radius are left alone', () => {
  const circle = addDimension(readSketch(['point c 0 0', 'circle k c 0.02']), { kind: 'radius', edge: 'k' }, '20 mm');
  assert.equal(overridable(circle, ['c']).length, 0);
  assert.equal(overridable({ ...arcModel(), dims: ['inputs.r'] }, ['a']).length, 0);
});
const angled = value => readSketch(['point o 0 0 fixed', 'point p 0.05 0 fixed', 'point q 0.0433 0.025', 'line l1 o p', 'line l2 o q', `dim angle l1 l2 ${value}`]);
test('override on drag: an angle between lines follows the dragged end', () => {
  const model = angled('30');
  assert.ok(Math.abs(measuredNow(model, model.items.find(item => item.kind === 'angle')) - 30) < 0.01);
  assert.equal(overridable(model, ['q']).length, 1);
  assert.equal(overridable(model, ['o', 'p', 'q']).length, 0, 'both lines only slide');
  const { model: loose, held } = suspendDims(model, ['q']);
  assert.ok(writeSketch(loose).some(line => line.startsWith('ref angle l1 l2')));
  const { model: back, changed } = restoreDims(moveTo(loose, { q: [0.0354, 0.0354] }), held);      // now 45 degrees
  assert.equal(back.items.find(item => item.kind === 'angle').value, '45');
  assert.deepEqual(changed.map(row => [row.from, row.to, row.unit]), [[30, 45, 'deg']]);
  assert.equal(overridable(angled('tilt = 30 deg'), ['q']).length, 0, 'a named angle holds');
  assert.equal(overridable({ ...angled('@0'), angles: ['inputs.tilt'] }, ['q']).length, 0);
  const listed = { ...angled('@0'), angles: ['30'] };
  assert.equal(plainAngle(listed, listed.items.find(item => item.kind === 'angle')), 30);
  const set = suspendDims(listed, ['q']);
  assert.deepEqual(restoreDims(moveTo(set.model, { q: [0.0354, 0.0354] }), set.held).model.angles, ['45'], 'an angles-list entry that is a plain number takes the value');
});
test('override on drag: an angle to the first axis, written as a negative angle, stays on its side', () => {
  const model = readSketch(['point o 0 0 fixed', 'point q 0.05 -0.01', 'line l o q', 'dim angle l -11.3']);
  const { model: loose, held } = suspendDims(model, ['q']);
  assert.equal(restoreDims(moveTo(loose, { q: [0.05, -0.05] }), held).model.items.find(item => item.kind === 'angle').value, '-45');
});

// ---- pattern: up to reference, vary sketch
const seed = () => readSketch(['point a 0 0', 'point b 0 0.01', 'point r 0.1 0.005', 'point s 0.1 0.1', 'line seed a b', 'line far r s']);
test('pattern up to a reference point: as many copies as fit before it', () => {
  const rule = upToReference(seed(), ['seed'], 'r', 0.03);
  assert.equal(rule.count, 4, '0, 30, 60, 90 mm toward the point 100 mm away');
  assert.ok(Math.abs(rule.du - 0.03) < 1e-9 && Math.abs(rule.dv) < 1e-9);
  assert.equal(upToReference(seed(), ['seed'], 'r', 0.05).count, 3, 'a copy exactly on the reference counts');
  assert.equal(upToReference(seed(), ['seed'], 'r', 0.2), null, 'nearer than one step');
  assert.equal(upToReference(seed(), ['seed'], 'nope', 0.01), null);
});
test('pattern up to a reference line: the copies run square to it, toward it', () => {
  const model = readSketch(['point a 0 0', 'point b 0 0.01', 'point r 0.1 -1', 'point s 0.1 1', 'line seed a b', 'line wall r s']);
  const rule = upToReference(model, ['seed'], 'wall', 0.025);
  assert.equal(rule.count, 5);
  assert.ok(rule.du > 0 && Math.abs(rule.dv) < 1e-9);
  const near = readSketch(['point a 0 0', 'point b 0 0.01', 'point r -0.06 -1', 'point s -0.06 1', 'line seed a b', 'line wall r s']);
  assert.ok(upToReference(near, ['seed'], 'wall', 0.02).du < 0, 'whichever side it is on');
});
test('patternRule reads "to NAME, spacing" and "vary N" besides the plain pattern text', () => {
  const model = seed();
  assert.deepEqual(patternRule(model, ['seed'], '3, 20, 0'), readPattern('3, 20, 0'));
  const up = patternRule(model, ['seed'], 'to r, 30 reversed');
  assert.equal(up.count, 4); assert.equal(up.reversed, true); assert.equal(up.upTo.ref, 'r');
  assert.equal(patternRule(model, ['seed'], 'up to r, 30').count, 4);
  assert.equal(patternRule(model, ['seed'], 'to r'), null, 'no spacing');
  assert.equal(patternRule(model, ['seed'], 'to far, 30').upTo.ref, 'far');
  assert.equal(patternRule(model, ['seed'], 'vary 2'), null, 'a vary alone is not a pattern');
  assert.equal(patternRule(model, ['seed'], '3, 20, 0 vary 2').vary, 2);
  assert.equal(patternRule(model, ['seed'], '3, 20, 0 vary = -1.5 mm').vary, -1.5);
});
test('pattern vary sketch: each copy is larger across than the one before, circles with it', () => {
  const model = readSketch(['point a 0 0', 'point b 0.01 0', 'line seed a b']);
  const out = patternWithSkip(model, ['seed'], patternRule(model, ['seed'], '3, 30, 0 vary 4'));
  const lines = edgesOf(out).filter(edge => edge.t === 'line');
  assert.deepEqual(lines.map(edge => Number((lengthOf(out, edge) * 1000).toFixed(3))).sort((x, y) => x - y), [10, 14, 18], 'the seed is 10 mm; the copies 14 and 18');
  const middles = lines.map(edge => { const p = pointAt(out, edge.a), q = pointAt(out, edge.b); return Number((((p.u + q.u) / 2) * 1000).toFixed(3)); }).sort((x, y) => x - y);
  assert.deepEqual(middles, [5, 35, 65], 'and each stays centred on its own place');
  const ring = readSketch(['point c 0 0', 'circle k c 0.005']);
  const rings = patternWithSkip(ring, ['k'], patternRule(ring, ['k'], '2, 30, 0 vary 4'));
  assert.deepEqual(edgesOf(rings).map(edge => Number(edge.r.toFixed(6))).sort(), [0.005, 0.007]);
  assert.equal(edgesOf(patternWithSkip(model, ['seed'], patternRule(model, ['seed'], '3, 30, 0 vary -10'))).length, 1, 'varied down to nothing: no copies');
  assert.equal(edgesOf(patternWithSkip(model, ['seed'], patternRule(model, ['seed'], '3, 30, 0 vary 4'), ['1,0'])).length, 2, 'a skipped copy is still skipped');
});

// ---- picking inside the magnifier
test('a pixel in the loupe is the sketch pixel it shows', () => {
  const view = loupeView([300, 200], { w: 800, h: 600 }, { radius: 70, zoom: 3 });
  assert.deepEqual(loupeToSketch(view, [70, 70]), [300, 200], "the middle shows the pointer's own place");
  const [x, y] = loupeToSketch(view, [100, 70]);
  assert.ok(Math.abs(x - 310) < 1e-9 && Math.abs(y - 200) < 1e-9, '30 loupe pixels right is 10 sketch pixels right at 3 times');
  assert.equal(loupeToSketch(view, [2, 2]), null, 'a corner of the square is outside the round loupe');
  assert.ok(loupeToSketch(view, [2, 2], { clamp: true }), 'a press that began inside still maps');
  const near = loupeView([20, 20], { w: 800, h: 600 }, { radius: 70, zoom: 3 });
  assert.ok(near.centre[0] > 20, 'the loupe turns aside at the edge, and the mapping follows its viewBox');
  assert.deepEqual(loupeToSketch(near, [70, 70]), [20, 20]);
});
