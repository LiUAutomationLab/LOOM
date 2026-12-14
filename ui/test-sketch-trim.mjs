import assert from 'node:assert/strict';
import { extendEdgeToSegments, extendLine, readSketch, trimLine, writeSketch } from './src/sketch/sketchModel.js';

const lines = model => model.items.filter(item => item.t === 'line');
const at = (model, name) => { const p = model.items.find(i => i.t === 'point' && i.name === name); return [Math.round(p.u * 1e6) / 1e6, Math.round(p.v * 1e6) / 1e6]; };

// a cross: trimming the right arm of the horizontal line keeps the left part and ends it on the vertical line
const cross = readSketch(['point a -0.1 0', 'point b 0.1 0', 'point c 0 -0.1', 'point d 0 0.1', 'line h a b', 'line v c d', 'horizontal h', 'vertical v']);
const right = trimLine(cross, 'h', 0.06, 0);
assert.equal(lines(right).length, 2);
const kept = lines(right).find(l => l.name !== 'v');
assert.deepEqual([at(right, kept.a), at(right, kept.b)], [[-0.1, 0], [0, 0]]);
assert.ok(right.items.some(i => i.t === 'online' && i.b === 'v' && i.a === kept.b), 'the new end is held on the line it meets');
assert.ok(right.items.some(i => i.t === 'horizontal' && i.refs.join() === kept.name), 'the level rule comes along');
assert.equal(right.items.some(i => i.t === 'point' && i.name === 'b'), false, 'the point left behind goes');
assert.deepEqual(writeSketch(readSketch(writeSketch(right))), writeSketch(right));

// trimming the middle of a line between two others leaves two pieces
const between = readSketch(['point a 0 0', 'point b 0.3 0', 'point c 0.1 -0.1', 'point d 0.1 0.1', 'point e 0.2 -0.1', 'point f 0.2 0.1', 'line h a b', 'line v1 c d', 'line v2 e f']);
const middle = trimLine(between, 'h', 0.15, 0);
assert.equal(lines(middle).filter(l => !['v1', 'v2'].includes(l.name)).length, 2);

// a line that crosses nothing is removed whole
const alone = readSketch(['point a 0 0', 'point b 0.1 0', 'line h a b']);
assert.equal(lines(trimLine(alone, 'h', 0.05, 0)).length, 0);

// lines that only meet at a corner are not cut there
const corner = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.1 0.1', 'line h a b', 'line v b c']);
assert.equal(lines(trimLine(corner, 'h', 0.05, 0)).length, 1);

// extend: a short line grows to meet the next one, and is held on it
const short = readSketch(['point a 0 0', 'point b 0.05 0', 'point c 0.12 -0.1', 'point d 0.12 0.1', 'line h a b', 'line v c d', 'horizontal h']);
const long = extendLine(short, 'h', 0.049, 0);
assert.deepEqual(at(long, 'b'), [0.12, 0]);
assert.ok(long.items.some(i => i.t === 'online' && i.a === 'b' && i.b === 'v'));
// the end nearest the click is the one that moves
const left = extendLine(readSketch(['point a 0 0', 'point b 0.05 0', 'point c -0.07 -0.1', 'point d -0.07 0.1', 'line h a b', 'line v c d']), 'h', 0.001, 0);
assert.deepEqual(at(left, 'a'), [-0.07, 0]);
// nothing ahead: nothing changes
assert.equal(extendLine(readSketch(['point a 0 0', 'point b 0.05 0', 'line h a b']), 'h', 0.049, 0).items.length, 3);
// a line ahead that does not reach the extension is not met
const missed = readSketch(['point a 0 0', 'point b 0.05 0', 'point c 0.12 0.05', 'point d 0.12 0.1', 'line h a b', 'line v c d']);
assert.deepEqual(at(extendLine(missed, 'h', 0.049, 0), 'b'), [0.05, 0]);

// a spanner end: circle + shaft rectangle whose end sits inside it. Trimming the circle inside the shaft keeps the big arc, and the
// radius dimension is written AFTER the arc it now names (MT is read in order: before, "dim radius k2" came before "arc k2" and failed).
let ring = readSketch(['point c 0.045 0.048', 'point p1 0.045 0.040', 'point p2 0.275 0.040', 'point p3 0.275 0.056', 'point p4 0.045 0.056',
  'circle k1 c 0.018', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1', 'horizontal l1', 'horizontal l3', 'dim radius k1 #0']);
ring = trimLine(ring, 'k1', 0.0629, 0.0481);
const ringText = writeSketch(ring), arcLine = ringText.findIndex(s => s.startsWith('arc ')), arcName = ringText[arcLine].split(' ')[1];
assert.ok(arcLine >= 0 && ringText.findIndex(s => s === `dim radius ${arcName} #0`) > arcLine, 'the radius dimension follows the arc');
const arcItem = ring.items.find(i => i.t === 'arc'), from = at(ring, arcItem.a), to = at(ring, arcItem.b);
assert.ok(from[1] > 0.048 && to[1] < 0.048 && arcItem.cw === false, 'counter-clockwise from the top crossing to the bottom one: the big arc, away from the shaft');
// then the shaft's end (inside the ring, crossing nothing) goes, and its top and bottom are trimmed back to the arc's ends, reusing them
ring = trimLine(ring, 'l4', 0.045, 0.048);
ring = trimLine(ring, 'l1', 0.05, 0.040);
ring = trimLine(ring, 'l3', 0.05, 0.056);
const ends = new Set([arcItem.a, arcItem.b]);
assert.ok(lines(ring).filter(l => ends.has(l.a) || ends.has(l.b)).length === 2, 'both shaft edges end on the arc\'s own end points (no duplicate point, so the outline is closed)');
assert.equal(ring.items.filter(i => i.t === 'point').length, 5, 'centre, two arc ends, two far corners');
assert.ok(ring.items.filter(i => i.t === 'horizontal').length === 2, 'the trimmed edges stay horizontal');

// B28, a wrench head: a circle cut by a handle on the right and a jaw on the left (both 14 wide, centred) is trimmed twice. The two arcs
// left are pieces of one circle: they must stay equal, and the radius dimension must survive the second trim, after the arc it names.
let head = readSketch(['point c 0 0', 'circle k1 c 0.025',
  'point h1 0.004 0.007', 'point h2 0.16 0.007', 'point h3 0.16 -0.007', 'point h4 0.004 -0.007', 'line l1 h1 h2', 'line l2 h2 h3', 'line l3 h3 h4', 'line l4 h4 h1',
  'point j1 -0.04 0.007', 'point j2 -0.005 0.007', 'point j3 -0.005 -0.007', 'point j4 -0.04 -0.007', 'line l5 j1 j2', 'line l6 j2 j3', 'line l7 j3 j4', 'line l8 j4 j1',
  'dim radius k1 #0']);
head = trimLine(head, 'k1', 0.025, 0);              // the arc inside the handle
head = trimLine(head, head.items.find(i => i.t === 'arc').name, -0.025, 0);   // the arc inside the jaw: two arcs remain
const arcs = head.items.filter(i => i.t === 'arc');
assert.equal(arcs.length, 2, 'two arcs remain');
assert.ok(head.items.some(i => i.t === 'equal' && i.refs.length === 2 && arcs.every(a => i.refs.includes(a.name))), 'the two pieces of one circle are held equal');
const headText = writeSketch(head), radiusLine = headText.findIndex(s => s.startsWith('dim radius '));
assert.ok(radiusLine >= 0, 'the radius dimension survives the second trim');
const radiusArc = headText[radiusLine].split(' ')[2];
assert.ok(arcs.some(a => a.name === radiusArc) && headText.findIndex(s => s.startsWith(`arc ${radiusArc} `)) < radiusLine, 'it names an arc written above it');
const equalLine = headText.findIndex(s => s.startsWith('equal '));
assert.ok(arcs.every(a => headText.findIndex(s => s.startsWith(`arc ${a.name} `)) < equalLine), 'the equal rule follows both arcs');

console.log('sketch trim ok');

// Trim cuts a circle where a tangent line touches it (hand build item 18): a slot end, two lines held tangent to a circle and ending at
// the touch points as the solver leaves them (a hair off). Trimming the inner half keeps the outer arc between the touch points.
{
  const r = 0.01, off = 1e-8, end = 5e-9;   // the solver's miss: a hair outside the circle, the end a hair past the touch point
  const slot = readSketch([`point o 0 0`, `point a ${end} ${r + off}`, `point b 0.1 ${r + off}`, `point c ${end} ${-r - off}`, `point d 0.1 ${-r - off}`,
    `circle k o ${r}`, 'line top a b', 'line bottom c d', 'tangent top k', 'tangent bottom k']);
  const trimmed = trimLine(slot, 'k', r, 0);
  const arcs = trimmed.items.filter(i => i.t === 'arc');
  assert.equal(arcs.length, 1, 'the circle is cut at the two touch points, not removed');
  assert.equal(trimmed.items.filter(i => i.t === 'circle').length, 0);
  assert.deepEqual(new Set([arcs[0].a, arcs[0].b]), new Set(['a', 'c']), 'the arc ends on the lines\' own end points, so the outline is joined');
  const left = trimmed.items.find(i => i.t === 'point' && i.name === arcs[0].a);
  assert.ok(left, 'the arc end is a point of the sketch');
}
// a tangent line that runs past the touch point cuts there too (the cut is held on the line)
{
  const tangentThrough = readSketch(['point o 0 0', 'point a -0.05 0.01', 'point b 0.05 0.01', 'point c -0.05 -0.01', 'point d 0.05 -0.01',
    'circle k o 0.01', 'line top a b', 'line bottom c d']);
  const trimmed = trimLine(tangentThrough, 'k', 0.01, 0);
  assert.equal(trimmed.items.filter(i => i.t === 'arc').length, 1, 'lines tangent mid-length cut the circle at their touch points');
}
// a line that misses the circle by more than the solver's slack still crosses nothing
{
  const near = readSketch(['point o 0 0', 'point a -0.05 0.0101', 'point b 0.05 0.0101', 'circle k o 0.01', 'line top a b']);
  assert.equal(trimLine(near, 'k', 0.01, 0).items.filter(i => i.t === 'circle' || i.t === 'arc').length, 0, 'a circle crossing nothing is removed');
}
console.log('trim at tangent points: ok');

// extend to a surface: the line runs on to the body's section on the sketch plane (segments, as meshSection gives them), nothing else is added
const toBody = readSketch(['point a 0 0', 'point b 0.05 0', 'line h a b']);
const wall = [[[0.08, -0.02], [0.08, 0.0]], [[0.08, 0.0], [0.08, 0.02]], [[0.2, -0.02], [0.2, 0.02]]];
const reached = extendEdgeToSegments(toBody, 'h', 0.049, 0, wall);
assert.deepEqual(at(reached, 'b'), [0.08, 0]);
assert.equal(reached.items.length, toBody.items.length);
assert.deepEqual(at(extendEdgeToSegments(toBody, 'h', 0.001, 0, [[[-0.03, -0.01], [-0.03, 0.01]]]), 'a'), [-0.03, 0]);   // the other end, backwards
assert.equal(extendEdgeToSegments(toBody, 'h', 0.049, 0, [[[0.08, 0.01], [0.08, 0.02]]]), toBody);                          // a body beside the line: nothing
console.log('sketch extend to a surface ok');
