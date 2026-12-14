// Work package P15: the sketch editor's remaining SolidCraft options, as plain data in and out: spline tangent handles and fit points,
// extend a spline, trim along a dragged path (and its dry run), transform letting go of constraints, paste at a point and into another
// sketch, scale on the first dimension, canvas calibration and straightening, G3 / G4 blends.
import assert from 'node:assert/strict';
import { extendEdge, readSketch, trimAlongPath, trimPathHits, writeSketch } from './src/sketch/sketchModel.js';
import { CLICK_TOOLS, calibrateCanvas, canvasFields, clipboardOf, insertSplinePoint, lastCanvas, pasteAt, rememberClip, removeSplinePoint, scaleToFirstDimension,
  setSplineHandle, sharedClipboard, straightenCanvas, transformSelected } from './src/sketch/sketchTools.js';

const near = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) < tol, `${a} != ${b}`);
const point = (model, name) => model.items.find(item => item.t === 'point' && item.name === name);
const edges = (model, t) => model.items.filter(item => item.t === t);

// ---- spline handles: read, written back, set, reset
const spline = readSketch(['point a 0 0', 'point b 0.02 0.01', 'point c 0.04 0', 'spline s a b c handle a 90']);
assert.deepEqual(spline.items[3].points, ['a', 'b', 'c']);
assert.deepEqual(spline.items[3].handles, [['a', '90']]);
assert.equal(writeSketch(spline)[3], 'spline s a b c handle a 90');
const turned = setSplineHandle(spline, 's', 'c', -45);
assert.equal(writeSketch(turned)[3], 'spline s a b c handle a 90 handle c -45');
assert.equal(writeSketch(setSplineHandle(turned, 's', 'a', null))[3], 'spline s a b c handle c -45');
assert.equal(writeSketch(setSplineHandle(spline, 's', 'a', ''))[3], 'spline s a b c');
assert.ok(setSplineHandle(spline, 's', 'z', 10).error);
assert.equal(readSketch(['spline s a b handle a']).items[0].t, 'raw', 'a handle without its direction is kept as typed');
// the click tool: a fit point, then the way to leave it
const handled = CLICK_TOOLS['spline-handle'].make(spline, [{ point: 'b', world: [0.02, 0.01] }, { world: [0.03, 0.01] }]);
assert.match(writeSketch(handled)[3], /handle b 0$/);

// ---- fit points added and removed
const samples = Array.from({ length: 41 }, (_, i) => [i * 0.001, i <= 20 ? i * 0.0005 : (40 - i) * 0.0005]);      // the outline, roughly
const more = insertSplinePoint(spline, 's', [0.03, 0.005], samples);
assert.equal(edges(more, 'spline')[0].points.length, 4);
assert.equal(edges(more, 'spline')[0].points[3], 'c');
const fewer = removeSplinePoint(more, 's', 'b');
assert.deepEqual(edges(fewer, 'spline')[0].points.length, 3);
assert.equal(point(fewer, 'b'), undefined, 'the fit point taken out goes when nothing else uses it');
assert.ok(removeSplinePoint(readSketch(['point a 0 0', 'point b 1 0', 'spline s a b']), 's', 'a').error, 'a spline keeps two points');

// ---- extend a spline along its end tangent to the next line
const reach = readSketch(['point a 0 0', 'point b 0.02 0', 'point c 0.04 0', 'spline s a b c', 'point p 0.07 -0.1', 'point q 0.07 0.1', 'line v p q']);
const grown = extendEdge(reach, 's', 0.039, 0, [[0, 0], [0.02, 0], [0.04, 0]]);
const tip = edges(grown, 'spline')[0].points.at(-1);
near(point(grown, tip).u, 0.07); near(point(grown, tip).v, 0);
assert.ok(grown.items.some(item => item.t === 'online' && item.a === tip && item.b === 'v'));
assert.equal(extendEdge(reach, 's', 0.039, 0, null), reach, 'without its outline nothing changes');

// ---- trim along a path: every piece crossed goes; the dry run says which
const grid = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0 0.05', 'point d 0.1 0.05', 'point e 0.05 -0.05', 'point f 0.05 0.1',
  'line h1 a b', 'line h2 c d', 'line v e f']);
const path = [[0.08, -0.02], [0.08, 0.07]];      // crosses both level lines to the right of the upright one
assert.deepEqual(trimPathHits(grid, path).map(hit => hit.edge).sort(), ['h1', 'h2']);
const cut = trimAlongPath(grid, path);
const levels = edges(cut, 'line').filter(line => line.name !== 'v');
assert.equal(levels.length, 2);
for (const line of levels) assert.ok(Math.max(point(cut, line.a).u, point(cut, line.b).u) <= 0.05 + 1e-9, 'the right-hand parts went');
assert.equal(trimAlongPath(grid, [[0.2, 0], [0.3, 0]]), grid, 'a path that crosses nothing changes nothing');

// ---- transform: keep constraints, or let go of those to the rest
const pair = readSketch(['point a 0 0', 'point b 0.02 0', 'point c 0.05 0', 'point d 0.07 0', 'line l a b', 'line m c d', 'horizontal l', 'parallel l m', 'dim distance a b 20mm']);
const select = new Set(['e:l']);
const spin = (u, v) => [-v, u];
assert.equal(transformSelected(pair, select, spin).items.length, pair.items.length, 'kept by default');
const free = transformSelected(pair, select, spin, 1, { keep: false, turned: true });
assert.ok(!free.items.some(item => item.t === 'parallel'), 'the rule to the line that stays goes');
assert.ok(!free.items.some(item => item.t === 'horizontal'), 'the turned line is no longer level');
assert.ok(free.items.some(item => item.t === 'dim'), 'its own length stays');

// ---- paste at a point, and into another sketch
const clip = rememberClip(clipboardOf(pair, new Set(['e:m'])));
assert.equal(sharedClipboard(), clip);
const other = readSketch(['point z 0 0.1']);
const pasted = pasteAt(other, sharedClipboard(), [0, 0]);
const copied = edges(pasted, 'line')[0];
near(point(pasted, copied.a).u, -0.01); near(point(pasted, copied.b).u, 0.01);
const viaTool = CLICK_TOOLS['paste-at'].make(other, [{ world: [1, 1] }]);
assert.equal(edges(viaTool, 'line').length, 1);

// ---- scale on the first dimension
const drawn = readSketch(['point a 0 0', 'point b 0.04 0', 'point c 0.04 0.02', 'line l a b', 'line m b c', 'circle k c 0.005']);
const withDim = { ...drawn, items: [...drawn.items, { t: 'dim', kind: 'distance', a: 'a', b: 'b', value: '#0' }], dims: ['20 mm'] };
const scaled = scaleToFirstDimension(drawn, withDim, 0.02);
// Audit SK-009 (2026-12-08): scaled about the middle of the dimensioned points (0.02, 0), so what was measured stays under the pointer
near(point(scaled, 'a').u, 0.01); near(point(scaled, 'b').u, 0.03); near(point(scaled, 'c').v, 0.01); near(edges(scaled, 'circle')[0].r, 0.0025);
near(Math.abs(point(scaled, 'b').u - point(scaled, 'a').u), 0.02, 1e-9, 'the dimension holds');
const sameSize = { ...withDim, dims: ['40 mm'] };
assert.equal(scaleToFirstDimension(drawn, sameSize, 0.04), sameSize, 'already the right size: the same model back (no note)');
// held to the origin or a fixed point: it scales about that hold, or the solver would pull the drawing back
const atOrigin = readSketch(['point b 0.04 0', 'line l O b']);
const atOriginDim = { ...atOrigin, items: [...atOrigin.items, { t: 'dim', kind: 'distance', a: 'O', b: 'b', value: '#0' }], dims: ['20 mm'] };
near(point(scaleToFirstDimension(atOrigin, atOriginDim, 0.02), 'b').u, 0.02);
const pinned = readSketch(['point a 0.01 0', 'point b 0.05 0', 'line l a b', 'fix a']);
const pinnedDim = { ...pinned, items: [...pinned.items, { t: 'dim', kind: 'distance', a: 'a', b: 'b', value: '#0' }], dims: ['20 mm'] };
const pinnedScaled = scaleToFirstDimension(pinned, pinnedDim, 0.02);
near(point(pinnedScaled, 'a').u, 0.01); near(point(pinnedScaled, 'b').u, 0.03);
// a circle scales about its centre
const ring = readSketch(['point c 0.05 0.05', 'circle k c 0.01']);
const ringDim = { ...ring, items: [...ring.items, { t: 'dim', kind: 'radius', edge: 'k', value: '#0' }], dims: ['5 mm'] };
const ringScaled = scaleToFirstDimension(ring, ringDim, 0.005);
near(point(ringScaled, 'c').u, 0.05); near(edges(ringScaled, 'circle')[0].r, 0.005);
assert.equal(scaleToFirstDimension(withDim, { ...withDim, items: [...withDim.items, { t: 'dim', kind: 'distance', a: 'b', b: 'c', value: '#1' }] }, 0.01).items[1].u, 0.04, 'only the first dimension scales');

// ---- canvas: calibrate by two points and a distance, straighten by two points
const pictured = readSketch(['canvas img "data:x" 0 0 0.1 0.05 opacity 0.5']);
assert.equal(lastCanvas(pictured), 'img');
const calibrated = calibrateCanvas(pictured, 'img', [0, 0], [0.05, 0], 0.1);       // what looks 50 mm is 100 mm
assert.deepEqual([canvasFields(calibrated, 'img').w, canvasFields(calibrated, 'img').h], [0.2, 0.1]);
const level = straightenCanvas(pictured, 'img', [0, 0], [0.1, 0.01]);
near(canvasFields(level, 'img').angle, -Math.atan2(0.01, 0.1) * 180 / Math.PI, 1e-5);
assert.ok(calibrateCanvas(pictured, 'img', [0, 0], [0, 0], 0.1).error);

// ---- blend: G3 and G4 are written
const two = readSketch(['point a 0 0', 'point b 0.01 0', 'point c 0.03 0', 'point d 0.04 0', 'line l a b', 'line m c d']);
assert.match(writeSketch(CLICK_TOOLS.blend.make(two, [{ edge: 'l' }, { edge: 'm' }], { level: 'g3' })).at(-1), /^blend bl\S* l m g3$/);
assert.match(writeSketch(CLICK_TOOLS.blend.make(two, [{ edge: 'l' }, { edge: 'm' }], { g2: true })).at(-1), /^blend bl\S* l m g2$/);
assert.match(writeSketch(CLICK_TOOLS.blend.make(two, [{ edge: 'l' }, { edge: 'm' }])).at(-1), /^blend bl\S* l m$/);

console.log('sketch P15 ok');
