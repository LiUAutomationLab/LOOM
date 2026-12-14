// The interactive 3D sketch editor (ui/src/sketch3d, SC289): reading and writing Sketch3D statements, drawing through clicks, dragging,
// axis locks and snaps. Run: node test-sketch3d-editor.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { arcPoints3D, bestSnap, circleThrough3D, edgePolylines3D, nearestOnAxis, rayOnPlane, readSketch3D, sketch3DProblems, writeSketch3D } from './src/sketch3d/sketch3dModel.js';
import { anchor3D, click3D, delete3D, drag3D, drop3D, finish3D, preview3D, redo3D, setTool3D, startSession3D, toggleLock3D, undo3D } from './src/sketch3d/sketch3dSession.js';

const close = (a, b, eps = 1e-9) => a.every((value, i) => Math.abs(value - b[i]) < eps);

test('statements read and write back; units become millimetres and unreadable ones are kept', () => {
  const model = readSketch3D(['point a 0 0 0', 'point b 0.1 0 20mm', 'line l1 a b', 'something odd']);
  assert.deepEqual(model.items[1].at, [0.1, 0, 0.02]);
  assert.deepEqual(writeSketch3D(model), ['point a 0mm 0mm 0mm', 'point b 100mm 0mm 20mm', 'line l1 a b', 'something odd']);
  assert.match(sketch3DProblems(model)[0], /cannot read/);
});

test('the path must join end to end and name real points, as the kernel needs', () => {
  assert.deepEqual(sketch3DProblems(readSketch3D(['point a 0 0 0', 'point b 1 0 0', 'point c 1 1 0', 'line l1 a b', 'line l2 b c'])), []);
  assert.ok(sketch3DProblems(readSketch3D(['point a 0 0 0', 'point b 1 0 0', 'point c 1 1 0', 'point d 2 2 2', 'line l1 a b', 'line l2 c d'])).some(text => /does not join/.test(text)));
  assert.ok(sketch3DProblems(readSketch3D(['point a 0 0 0', 'line l1 a zz'])).some(text => /zz/.test(text)));
  assert.ok(sketch3DProblems(readSketch3D(['point a 0 0 0'])).some(text => /at least one/.test(text)));
});

test('an arc through three points in space runs from the first through the middle one to the last', () => {
  const a = [1, 0, 0], m = [0, 1, 0], c = [-1, 0, 0];
  const circle = circleThrough3D(a, m, c);
  assert.ok(close(circle.centre, [0, 0, 0]) && Math.abs(circle.radius - 1) < 1e-12);
  const points = arcPoints3D(a, m, c, 4);
  assert.ok(close(points[0], a) && close(points[2], m) && close(points.at(-1), c));
  const tilted = edgePolylines3D(readSketch3D(['point a 0 0 0', 'point m 0.5 0.5 0.5', 'point b 1 0 1', 'arc k1 a m b']))[0].points;
  assert.ok(close(tilted[0], [0, 0, 0]) && close(tilted.at(-1), [1, 0, 1]));
});

test('clicks draw a chain of lines, an arc (start, end, through) and a spline', () => {
  let s = startSession3D([]);
  assert.equal(s.tool, 'line');
  s = click3D(s, { at: [0, 0, 0] }); s = click3D(s, { at: [0.1, 0, 0] }); s = click3D(s, { at: [0.1, 0.1, 0] });
  assert.deepEqual(writeSketch3D(s.model).filter(text => text.startsWith('line')), ['line l1 p1 p2', 'line l2 p2 p3']);
  s = click3D(s, { at: [9, 9, 9], point: 'p1' });   // clicking a sketch point joins to it, no new point
  assert.equal(s.model.items.filter(item => item.t === 'point').length, 3);
  s = setTool3D(s, 'arc');
  s = click3D(s, { at: [0, 0, 0], point: 'p1' }); s = click3D(s, { at: [0, 0, 0.2] });
  assert.equal(preview3D(s, [0, 0.1, 0.1])[0].length > 2, true);   // the rubber band is an arc through the mouse
  s = click3D(s, { at: [0, 0.1, 0.1] });
  assert.ok(writeSketch3D(s.model).includes('arc k1 p1 p5 p4'));
  s = setTool3D(s, 'spline');
  s = click3D(s, { at: [0, 0, 0.2], point: 'p4' }); s = click3D(s, { at: [0.05, 0.05, 0.3] }); s = click3D(s, { at: [0.1, 0, 0.4] });
  s = finish3D(s);
  assert.ok(writeSketch3D(s.model).includes('spline s1 p4 p6 p7'));
  assert.deepEqual(sketch3DProblems(s.model), []);
  s = undo3D(s);
  assert.ok(!writeSketch3D(s.model).some(text => text.startsWith('spline')));
  assert.ok(writeSketch3D(redo3D(s).model).includes('spline s1 p4 p6 p7'));
});

test('select, drag with one undo step, delete; the axis lock runs from the selected point', () => {
  let s = startSession3D(['point a 0 0 0', 'point b 0.1 0 0', 'line l1 a b']);
  assert.equal(s.tool, 'select');
  s = click3D(s, { at: [0.1, 0, 0], point: 'b' });
  assert.deepEqual(s.selected, ['b']);
  s = drag3D(s, 'b', [0.1, 0.02, 0]); s = drag3D(s, 'b', [0.1, 0.05, 0]); s = drop3D(s, 'b', [0.1, 0.05, 0]);
  assert.equal(writeSketch3D(s.model)[1], 'point b 100mm 50mm 0mm');
  assert.equal(writeSketch3D(undo3D(s).model)[1], 'point b 100mm 0mm 0mm');   // the whole drag is one step
  s = toggleLock3D(s, 'z');
  assert.equal(s.lock, 'z');
  assert.deepEqual(anchor3D(s), [0.1, 0.05, 0]);
  assert.deepEqual(writeSketch3D(delete3D(s).model), ['point a 0mm 0mm 0mm']);   // the line through b goes with it
});

test('snaps: a sketch point beats a corner, a corner beats an edge, a face beats the work plane; lines and planes meet rays', () => {
  const best = bestSnap([{ kind: 'plane', at: [0, 0, 0], px: 0 }, { kind: 'face', at: [1, 0, 0], px: 0 }, { kind: 'edge', at: [2, 0, 0], px: 3 }, { kind: 'vertex', at: [3, 0, 0], px: 6 }]);
  assert.equal(best.kind, 'vertex');
  assert.equal(bestSnap([{ kind: 'vertex', at: [3, 0, 0], px: 40 }, { kind: 'face', at: [1, 0, 0], px: 0 }]).kind, 'face');   // too far to snap
  assert.ok(close(nearestOnAxis([0, 0, 0], [0, 0, 1], [1, 0, 0.5], [-1, 0, 0]), [0, 0, 0.5]));
  assert.ok(close(rayOnPlane([0, 0, 1], [0, 0, -1], [0, 0, 0], [0, 0, 1]), [0, 0, 0]));
  assert.equal(rayOnPlane([0, 0, 1], [1, 0, 0], [0, 0, 0], [0, 0, 1]), null);
});
