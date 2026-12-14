import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addEdge, addPoint, applySolved, edgesOf, emptySketch, pointAt, readSketch, writeSketch } from './src/sketch/sketchModel.js';
import { CLICK_TOOLS, breakEdge, chainOrder, clickToolOf, clipboardOf, constraintRows, editCanvas, meshSection, offsetStatement, parseDxf, parseSvg, pasteClipboard, pickFits,
  shapesToStatements, transformSelected, canvasStatement } from './src/sketch/sketchTools.js';
import { writeItem } from './src/sketch/sketchModel.js';
import { COMMAND_TABS } from './src/commandMap.js';

const place = (u, v) => ({ world: [u, v], point: null, edge: null });
const last = model => writeSketch(model).at(-1);
const run = (key, picks, options) => CLICK_TOOLS[key].make(emptySketch(), picks, options);

// ---- each click tool writes one statement of the sketch language, kept as typed
assert.equal(last(run('line:midpoint', [place(0, 0), place(0.01, 0)])), 'line l1 midpoint p1 p2');
assert.equal(last(run('rect:three', [place(0, 0), place(0.03, 0.04), place(0, 0.02)])), 'rectangle R1 rotated p1 p2 12mm');
assert.match(last(run('rect:round', [place(0, 0), place(0.04, 0.02)])), /^rectangle R1 p1 40mm 20mm round 4mm$/);
assert.equal(last(run('circle:two', [place(0, 0), place(0.02, 0)])), 'circle c1 diameter p1 p2');
assert.equal(last(run('slot:overall', [place(0, 0), place(0.05, 0), place(0.02, 0.005)])), 'slot S1 overall p1 p2 10mm');
assert.equal(last(run('polygon:edge', [place(0, 0), place(0.02, 0)], { sides: 5 })), 'polygon G1 edge p1 p2 5');
assert.match(last(run('polygon:circumscribed', [place(0, 0), place(0.01, 0)], { sides: 6 })), /^polygon G1 p1 6 10mm circumscribed -30$/);
assert.equal(last(run('xline', [place(0, 0), place(0.01, 0.01)])), 'xline x1 p1 p2');
assert.equal(last(run('cline:horizontal', [place(0.01, 0.02)])), 'cline cl1 horizontal p1');
assert.equal(last(run('cline:angle', [place(0, 0), place(0.01, 0.01)])), 'cline cl1 angle p1 45 14.1421mm');
assert.equal(last(run('conic', [place(0, 0), place(0.04, 0), place(0.02, 0.02)])), 'conic cn1 p1 p3 p2 0.5');
assert.equal(last(run('region', [place(0.02, 0.005)])), 'region 0.02 0.005');
const text = run('text', [place(0, 0)]);
assert.ok(text.ask && text.ask.length === 3, 'Text asks the words and the height');
assert.equal(last(text.finish(emptySketch(), { text: 'Hi "you"', height: '8 mm', font: '' })), "text T1 p1 8mm \"Hi 'you'\"");
const chamfer = CLICK_TOOLS.chamfer.make(emptySketch(), [{ world: [0, 0], point: 'p3', edge: null }], { mode: 'angle' });
assert.equal(last(chamfer.finish(emptySketch(), { d: '2 mm', angle: '30' })), 'chamfer ch1 p3 #0 angle 30');
assert.ok(run('circle:two', [place(0, 0), place(0, 0)]).error, 'a circle of no size is refused');
// a shorthand reads back as one raw item and writes out unchanged
const round = run('slot:overall', [place(0, 0), place(0.05, 0), place(0.02, 0.005)]);
assert.deepEqual(writeSketch(readSketch(writeSketch(round))), writeSketch(round));
assert.equal(readSketch(['circle c1 tangent l1 l2 5mm near 0.01 0.01']).items[0].t, 'raw');

// ---- the variant chips pick the click tool; the editor's own tools are left alone
assert.equal(clickToolOf('rect', { rect: 'three' }), 'rect:three');
assert.equal(clickToolOf('rect', { rect: 'corner' }), null);
assert.equal(clickToolOf('circle', { circle: 'three' }), null, 'the editor draws its own 3-point circle');
assert.equal(clickToolOf('polygon', { polygon: '6', polygonMode: 'edge' }), 'polygon:edge');
assert.equal(clickToolOf('chamfer', { chamfer: 'two' }), 'chamfer');
assert.equal(clickToolOf('cline', { cline: 'bisector' }), 'cline:bisector');

// ---- picks must suit the step
let m = emptySketch();
[m] = addPoint(m, 0, 0); [m] = addPoint(m, 0.02, 0);
[m] = addEdge(m, 'line', { a: 'p1', b: 'p2' });
[m] = addPoint(m, 0, 0.01);
[m] = addEdge(m, 'circle', { c: 'p3', r: 0.005 });
assert.ok(pickFits(m, 'round', { edge: 'l1' }).error);
assert.ok(pickFits(m, 'round', { edge: 'c1' }).ok);
assert.ok(pickFits(m, 'end', { point: 'p2' }).ok);
assert.ok(pickFits(m, 'end', { point: 'p3' }).error, 'a circle centre is not the end of a line');
assert.equal(last(CLICK_TOOLS['arc:tangent'].make(m, [{ world: [0.02, 0], point: 'p2' }, place(0.03, 0.01)])), 'arc k1 tangent l1 p2 p4');

// ---- break, transform, copy and paste, offset order
const broken = breakEdge(m, 'l1', [0.005, 0.001]);
assert.equal(edgesOf(broken).filter(e => e.t === 'line').length, 2);
assert.ok(writeSketch(broken).includes('parallel l1 l2'));      // the pieces share the new point: parallel makes them in line without repeating it (was collinear)
assert.ok(Math.abs(pointAt(broken, 'p4').u - 0.005) < 1e-12 && Math.abs(pointAt(broken, 'p4').v) < 1e-12);
const moved = transformSelected(m, new Set(['e:l1']), (u, v) => [u + 0.01, v]);
assert.equal(pointAt(moved, 'p2').u, 0.03);
const scaled = transformSelected(m, new Set(['e:c1']), (u, v) => [u * 2, v * 2], 2);
assert.equal(edgesOf(scaled).find(e => e.name === 'c1').r, 0.01);
assert.ok(transformSelected(m, new Set(), u => u).error);
const clip = clipboardOf(m, new Set(['e:l1']));
const pasted = pasteClipboard(m, clip, 0, 0.01);
assert.equal(edgesOf(pasted).filter(e => e.t === 'line').length, 2);
assert.equal(pointAt(pasted, edgesOf(pasted).at(-1).a).v, 0.01);
let square = emptySketch();
for (const [u, v] of [[0, 0], [1, 0], [1, 1], [0, 1]]) [square] = addPoint(square, u, v);
for (const [a, b] of [['p1', 'p2'], ['p3', 'p4'], ['p2', 'p3'], ['p4', 'p1']]) [square] = addEdge(square, 'line', { a, b });
const order = chainOrder(square, ['l1', 'l2', 'l3', 'l4']), ends = name => { const e = edgesOf(square).find(row => row.name === name); return [e.a, e.b]; };
assert.ok(order.every((name, i) => ends(name).some(p => ends(order[(i + 1) % 4]).includes(p))), 'each edge shares an end with the next: ' + order);
const offsetSq = offsetStatement(square, ['l1', 'l2', 'l3', 'l4'], '2mm');
assert.equal(last(offsetSq), `offset of1 #0 ${order.join(' ')}`);
assert.deepEqual(offsetSq.dims, ['2 mm'], 'the distance is a dimension entry');

// ---- the constrainer lists rules and dimensions
const ruled = readSketch(['point a 0 0', 'point b 1 0', 'line l a b', 'horizontal l', 'dim distance a b 0.05', 'concentric k1 k2']);
assert.deepEqual(constraintRows(ruled, writeItem).map(row => row.text), ['horizontal l', 'dim distance a b 0.05', 'concentric k1 k2']);

// ---- a shorthand's points are pickable once solved
const solvedModel = applySolved(readSketch(['rectangle R O 0.02 0.01']), { 'R.p3': [0.02, 0.01] });
assert.equal(solvedModel.derived['R.p3'].u, 0.02);

// ---- DXF and SVG come in as statements, joined where they meet
const dxf = ['0', 'SECTION', '2', 'ENTITIES', '0', 'LINE', '8', '0', '10', '0', '20', '0', '11', '10', '21', '0', '0', 'LWPOLYLINE', '90', '3', '70', '0', '10', '10', '20', '0', '10', '10', '20', '10', '42', '0', '10', '0', '20', '10',
  '0', 'CIRCLE', '10', '5', '20', '5', '40', '2', '0', 'ENDSEC', '0', 'EOF'].join('\n');
const shapes = parseDxf(dxf);
assert.deepEqual(shapes.map(s => s.kind), ['line', 'line', 'line', 'circle']);
const texts = shapesToStatements(emptySketch(), shapes);
assert.equal(texts.filter(row => row.startsWith('point')).length, 5, 'shared corners are one point');
assert.ok(texts.includes('circle ic4 ip5 2mm') || texts.some(row => /^circle ic\d+ ip\d+ 2mm$/.test(row)));
const svg = parseSvg('<svg><path d="M0 0 L10 0 C 10 5, 5 10, 0 10 Z"/><rect x="0" y="0" width="4" height="2"/><circle cx="1" cy="1" r="0.5"/></svg>');
assert.deepEqual(svg.map(s => s.kind), ['line', 'bspline', 'line', 'line', 'line', 'line', 'line', 'circle']);
assert.deepEqual(svg[0].b, [10, -0], 'SVG y runs down: turned over');

// ---- canvas
const canvas = canvasStatement(emptySketch(), 'data:image/png;base64,AA', [0, 0], [0.1, 0.05]);
assert.equal(canvas, 'canvas img1 "data:image/png;base64,AA" 0 0 0.1 0.05 opacity 0.5');
const edited = editCanvas(readSketch([canvas]), 'img1', { u: 0.01, v: 0, w: 0.2, h: 0.1, opacity: 0.3, angle: 5 });
assert.equal(writeSketch(edited)[0], 'canvas img1 "data:image/png;base64,AA" 0.01 0 0.2 0.1 opacity 0.3 angle 5');

// ---- a mesh cut by the sketch plane
const cube = { vertices: [[0, 0, -1], [1, 0, -1], [0, 1, -1], [0, 0, 1], [1, 0, 1], [0, 1, 1]], faces: [[0, 1, 4], [0, 4, 3], [0, 2, 5], [0, 5, 3]] };
const cut = meshSection([cube], {}, { origin: [0, 0, 0], u: [1, 0, 0], v: [0, 1, 0], n: [0, 0, 1] });
assert.equal(cut.length, 4);

// ---- the ribbon: every new command is on the Sketch tab with a drawable icon
const ribbon = readFileSync('src/Ribbon.jsx', 'utf8');
const drawable = new Set(/const ICONS = \{([^}]*)\}/s.exec(ribbon)[1].split(',').map(name => name.trim()));
const commands = COMMAND_TABS.find(tab => tab.id === 'sketch').panels.flatMap(panel => panel.commands);
for (const action of ['cline', 'xline', 'conic', 'text', 'equation', 'divide', 'aerofoil', 'project', 'silhouette', 'intersect', 'include', 'spun', 'insert-dxf', 'insert-svg', 'canvas', 'edit-canvas',
  'fix', 'concentric', 'collinear', 'symmetric', 'smooth', 'curvature', 'regular', 'auto', 'constrainer', 'offset', 'chamfer', 'blend', 'break', 'move', 'copy-move', 'rotate', 'scale',
  'pattern-circular', 'region', 'inspect', 'construction-toggle', 'look', 'toggle-dims', 'toggle-rules', 'toggle-points', 'toggle-grid', 'auto-finish', 'slice']) {
  const command = commands.find(row => row.action === `sketch:${action}`);
  assert.ok(command, `sketch:${action} is on the Sketch tab`);
  assert.ok(drawable.has(command.icon), `${action}: ${command.icon} can be drawn`);
}
console.log('sketch P3 tools: ok');
