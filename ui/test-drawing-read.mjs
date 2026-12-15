// DXF and SVG drawings read into the sketch (gap audit SK-119, SK-120): blocks, ellipses, polylines, splines, layers, and what is left out.
import test from 'node:test';
import assert from 'node:assert/strict';
import { countTypes, leftOutWords, parseDxf, parseSvg, readDxf, readSvg, shapeOutline, shapesBox } from './src/sketch/drawingRead.js';
import { shapesToStatements } from './src/sketch/sketchTools.js';
import { emptySketch } from './src/sketch/sketchModel.js';

const dxf = (entities, blocks = '', tables = '') => `0 SECTION 2 TABLES ${tables} 0 ENDSEC 0 SECTION 2 BLOCKS ${blocks} 0 ENDSEC 0 SECTION 2 ENTITIES ${entities} 0 ENDSEC 0 EOF`.trim().split(/\s+/).join('\n');
const near = (a, b, text) => a.flat(3).forEach((value, i) => assert.ok(Math.abs(value - b.flat(3)[i]) < 1e-9, `${text || ''} ${JSON.stringify(a)} is not ${JSON.stringify(b)}`));
const ends = shape => { const run = shapeOutline(shape); return [run[0], run.at(-1)]; };

test('an ellipse and a part of one keep their axes', () => {
  const [full, part] = parseDxf(dxf('0 ELLIPSE 10 5 20 6 11 0 21 20 40 0.5 41 0 42 6.283185307179586 0 ELLIPSE 10 0 20 0 11 20 21 0 40 0.5 41 0 42 3.141592653589793'));
  assert.equal(full.kind, 'ellipse'); near(shapesBox([full]), [[-5, -14], [15, 26]]);
  near(ends(part), [[20, 0], [-20, 0]]); near(shapesBox([part]), [[-20, 0], [20, 10]]);
  const rows = shapesToStatements(emptySketch(), [part, { kind: 'line', a: [-20, 0], b: [20, 0] }]);
  assert.deepEqual(rows.filter(row => /^(earc|coincident|line)/.test(row)).map(row => row.split(' ')[0]), ['earc', 'coincident', 'coincident', 'line']);
  assert.match(rows.find(row => row.startsWith('earc')), / 20mm 10mm 0 0 180$/);
});
test('a block comes in moved, turned and scaled, with blocks inside it, rows and columns', () => {
  const blocks = '0 BLOCK 2 HOLE 10 1 20 0 0 CIRCLE 8 0 10 1 20 0 40 2 0 ENDBLK 0 BLOCK 2 PAIR 10 0 20 0 0 INSERT 2 HOLE 10 10 20 0 0 LINE 8 edge 10 0 20 0 11 10 21 0 0 ENDBLK';
  const [hole, line] = readDxf(dxf('0 INSERT 8 parts 2 PAIR 10 100 20 50 41 2 42 2 50 90', blocks)).shapes;
  near([hole.c, [hole.r]], [[100, 70], [4]]); assert.equal(hole.layer, 'parts', 'a block drawn on layer 0 takes the layer it is put on');
  near([line.a, line.b], [[100, 50], [100, 70]]); assert.equal(line.layer, 'edge');
  assert.deepEqual(parseDxf(dxf('0 INSERT 2 HOLE 10 0 20 0 70 3 71 2 44 10 45 20', blocks)).map(shape => shape.c), [[0, 0], [10, 0], [20, 0], [0, 20], [10, 20], [20, 20]]);
  const [squashed] = parseDxf(dxf('0 INSERT 2 HOLE 10 0 20 0 41 3 42 1', blocks)); near(shapesBox([squashed]), [[-6, -2], [6, 2]]); assert.equal(squashed.kind, 'ellipse');
  assert.deepEqual(countTypes(readDxf(dxf('0 INSERT 2 LOOP', '0 BLOCK 2 LOOP 0 INSERT 2 LOOP 0 ENDBLK')).skipped), { INSERT: 1 }, 'a block that holds itself does not run for ever');
});
test('an arc seen from behind, and a mirrored block, turn the right way', () => {
  const [behind] = parseDxf(dxf('0 ARC 10 0 20 0 40 5 50 0 51 90 210 0 220 0 230 -1'));      // in its own axes x runs the other way: from (-5, 0) to (0, 5)
  near(ends(behind), [[0, 5], [-5, 0]]); near(shapesBox([behind]), [[-5, 0], [0, 5]]);
  const [mirrored] = parseDxf(dxf('0 INSERT 2 A 41 -1', '0 BLOCK 2 A 0 ARC 10 0 20 0 40 5 50 0 51 90 0 ENDBLK'));
  near(shapesBox([mirrored]), [[-5, 0], [0, 5]]);
  assert.deepEqual(countTypes(readDxf(dxf('0 CIRCLE 10 0 20 0 40 5 210 1 220 0 230 0')).skipped), { CIRCLE: 1 }, 'a circle on a tilted plane is left out, not flattened');
});
test('a polyline side of more than half a circle has its centre on the right side', () => {
  for (const bulge of [0.5, 2, -2, -0.5]) {
    const [arc] = parseDxf(dxf(`0 LWPOLYLINE 70 0 10 0 20 0 42 ${bulge} 10 10 20 0`)), [low, high] = shapesBox([arc]);
    near([Math.max(Math.abs(low[1]), high[1])], [Math.abs(bulge) * 5], `height of the bow for ${bulge}`);      // the bulge is the height over half the chord
    assert.equal(high[1] < 1e-9, bulge > 0, 'above 0 bows to the right of the way it runs');
  }
  assert.equal(parseDxf(dxf('0 POLYLINE 70 1 0 VERTEX 10 0 20 0 0 VERTEX 10 4 20 0 0 VERTEX 10 4 20 3 0 SEQEND')).length, 3, 'the older kind of polyline is read too');
});
test('a spline keeps its shape: even knots as one curve, others span by span, weights through places on it', () => {
  const control = '10 0 20 0 10 10 20 10 10 20 20 10 10 30 20 0 10 40 20 0', knots = list => list.map(k => `40 ${k}`).join(' ');
  const even = parseDxf(dxf(`0 SPLINE 71 3 ${knots([0, 0, 0, 0, 1, 2, 2, 2, 2])} ${control}`)); assert.equal(even.length, 1); assert.equal(even[0].points.length, 5);
  const uneven = parseDxf(dxf(`0 SPLINE 71 3 ${knots([0, 0, 0, 0, 1.5, 2, 2, 2, 2])} ${control}`)); assert.equal(uneven.length, 2);
  near([uneven[0].points[0], uneven[1].points[3]], [[0, 0], [40, 0]]); near(uneven[0].points[3], uneven[1].points[0]);
  near(uneven[0].points[1], [10, 10]);
  const w = Math.SQRT1_2, round = parseDxf(dxf(`0 SPLINE 71 2 ${knots([0, 0, 0, 1, 1, 1])} 41 1 41 ${w} 41 1 10 5 20 0 10 5 20 5 10 0 20 5`));
  round[0].points.forEach(p => assert.ok(Math.abs(Math.hypot(...p) - 5) < 1e-9, 'a quarter of a circle written with weights'));
});
test('layers are listed with what they hold, the ones turned off too, and what is left out is counted', () => {
  const read = readDxf(dxf('0 LINE 8 part 10 0 20 0 11 5 21 0 0 LINE 8 frame 10 0 20 0 11 9 21 0 0 TEXT 8 frame 1 hello 0 MTEXT 8 frame 1 x 0 HATCH 8 part 0 LINE 67 1 8 part 10 0 20 0 11 1 21 1', '', '0 LAYER 2 part 70 0 62 7 0 LAYER 2 frame 70 0 62 -3'));
  assert.deepEqual(read.layers, [{ name: 'frame', count: 1, shown: false }, { name: 'part', count: 1, shown: true }]);
  assert.deepEqual(leftOutWords(countTypes(read.skipped)), [['text', 2], ['hatch', 1], ['line', 1]]);
  assert.throws(() => readDxf('AutoCAD Binary DXF\r\n'), /text \(ASCII\) DXF/);
});
test('SVG arcs, smooth curves, groups that are moved, and the size of the page', () => {
  const [arc] = parseSvg('<svg><path d="M0 0 A5 5 0 0 1 10 0"/></svg>'); assert.equal(arc.kind, 'arc'); near(shapesBox([arc]), [[0, 0], [10, 5]]);       // it was a straight line
  const [big] = parseSvg('<svg><path d="M0 0a5 5 0 1110 0"/></svg>'); near(shapesBox([big]), [[0, 0], [10, 5]]);
  const [flat] = parseSvg('<svg><path d="M0 0 A10 5 0 0 0 20 0"/></svg>'); assert.equal(flat.kind, 'ellipse'); near(shapesBox([flat]), [[0, -5], [20, 0]]);
  const smooth = parseSvg('<svg><path d="M0 0 C0 5 5 5 5 0 S10 -5 10 0"/></svg>'); near(smooth[1].points[1], [5, 5]);
  const [line] = parseSvg('<svg><g transform="translate(10 0) rotate(90)"><g transform="scale(2)"><line x1="0" y1="0" x2="5" y2="0"/></g></g></svg>'); near([line.a, line.b], [[10, 0], [10, -10]]);
  const [wide] = parseSvg('<svg width="50mm" height="50mm" viewBox="0 0 100 100"><line x1="0" y1="0" x2="100" y2="0"/></svg>'); near([wide.b], [[50 * 96 / 25.4, 0]]);
  assert.equal(parseSvg('<svg><rect x="0" y="0" width="10" height="6" rx="2"/></svg>').filter(shape => shape.kind === 'arc').length, 4);
  assert.deepEqual(readSvg('<svg><defs><circle r="3"/></defs><text x="1">a</text><use href="#b"/></svg>'), { shapes: [], skipped: { text: 1, 'reused shape': 1 } });
});
