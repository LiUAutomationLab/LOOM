import assert from 'node:assert/strict';
import { EDGE_PX, SNAP_PX, enterAction, fitView, nearestEdgeOf, nearestPointOf, needsRefit, pointToLineKind, refitAfterDimension, edgeBeatsPoint, roundBeatsPoint, shiftPans, sizePoint, wheelFactor } from './src/sketch/sketchInput.js';
import { ORIGIN, addCentreRectangle, emptySketch, pointAt, readSketch, writeSketch } from './src/sketch/sketchModel.js';

// Enter finishes only under Select with nothing open; Ctrl+Enter always (unless a value box is open)
assert.equal(enterAction({ tool: 'select' }), 'none');                        // item 45: plain Enter never finishes the sketch
assert.equal(enterAction({ tool: 'select', ctrl: true }), 'finish');
assert.equal(enterAction({ tool: 'dimension' }), 'none');                       // B35: a missed dimension click, then Enter
assert.equal(enterAction({ tool: 'dimension', draft: { a: 'p1' } }), 'none');
assert.equal(enterAction({ tool: 'rect' }), 'none');
assert.equal(enterAction({ tool: 'line' }), 'none');
assert.equal(enterAction({ tool: 'line', draft: { start: { name: 'p1' } } }), 'end-chain');
assert.equal(enterAction({ tool: 'spline', draft: { points: [{}, {}] } }), 'spline');
assert.equal(enterAction({ tool: 'select', prompt: { text: '5' } }), 'none');
assert.equal(enterAction({ tool: 'select', typed: { fields: ['1', ''] } }), 'none');
assert.equal(enterAction({ tool: 'select', sincePromptClosed: 100 }), 'none');   // the Enter that closed a value box
assert.equal(enterAction({ tool: 'select', repeat: true }), 'none');
assert.equal(enterAction({ tool: 'dimension', ctrl: true }), 'finish');
assert.equal(enterAction({ tool: 'dimension', ctrl: true, prompt: {} }), 'none');

// wheel: one notch is about 15 %, a burst sent as one event zooms as much as its notches, lines and pages count
const notch = wheelFactor({ deltaY: -100, deltaMode: 0 });
assert.ok(notch > 1.12 && notch < 1.18, `one notch ${notch}`);
assert.ok(Math.abs(wheelFactor({ deltaY: -1000 }) - notch ** 10) < 1e-9);
assert.ok(Math.abs(wheelFactor({ deltaY: 100 }) * notch - 1) < 1e-9);
assert.ok(Math.abs(wheelFactor({ deltaY: -3, deltaMode: 1 }) - wheelFactor({ deltaY: -99 })) < 1e-9);
assert.ok(wheelFactor({ deltaY: -100 }, 1, true) < 1);
assert.ok(wheelFactor({ deltaY: -1e6 }) <= 20 && wheelFactor({ deltaY: 1e6 }) >= 1 / 20);

// picking: 8-10 px off a line still picks it, a point in reach wins, the origin wins over the grid around it
assert.ok(EDGE_PX >= 8 && EDGE_PX <= 10 && SNAP_PX >= EDGE_PX);
const toScreen = ([u, v]) => [400 + u * 1000, 300 - v * 1000];
const line = { name: 'l1', a: 'p1', b: 'p2' }, points = { p1: [0, 0], p2: [0.2, 0] };
const lineOf = edge => [points[edge.a], points[edge.b]];
assert.equal(nearestEdgeOf([line], lineOf, 500, 306, toScreen)?.name, 'l1');     // 6 px off
assert.equal(nearestEdgeOf([line], lineOf, 500, 309, toScreen)?.name, 'l1');     // 9 px off
assert.equal(nearestEdgeOf([line], lineOf, 500, 312, toScreen), null);
const all = [{ name: ORIGIN, u: 0, v: 0 }, { name: 'p3', u: 0.05, v: 0.05 }];
assert.equal(nearestPointOf(all, 407, 307, toScreen)?.name, ORIGIN);               // ~10 px from the origin
assert.equal(nearestPointOf(all, 407, 307, toScreen, SNAP_PX, [ORIGIN]), null);    // the dragged point never snaps to itself
assert.equal(nearestPointOf(all, 452, 252, toScreen, SNAP_PX, 'nothing')?.name, 'p3');

// fit: the whole drawing (and the origin) inside the margin
const view = fitView([[0.07, 0.03], [-0.07, -0.03]], { w: 800, h: 600 });
for (const [u, v] of [[0.07, 0.03], [-0.07, -0.03]]) { const x = view.ox + u * view.scale, y = view.oy - v * view.scale; assert.ok(x >= 99 && x <= 701 && y >= 99 && y <= 501, `${x} ${y}`); }
// a 1100 mm rectangle shrunk to 140 mm under a view zoomed out for the big one is a speck: fit again; one that fills the view is fine
const wide = fitView([[1.1, 0.6]], { w: 800, h: 600 });
assert.equal(needsRefit([[0, 0], [0.014, 0.006]], wide, { w: 800, h: 600 }), true);
assert.equal(needsRefit([[0, 0], [1.1, 0.6]], wide, { w: 800, h: 600 }), false);
// item 3: a drawing that was already a speck before the dimension is left where it is; one the dimension shrank is fitted again
assert.equal(refitAfterDimension([[0, 0], [0.014, 0.006]], [[0, 0], [0.012, 0.006]], wide, { w: 800, h: 600 }), false);
assert.equal(refitAfterDimension([[0, 0], [1.1, 0.6]], [[0, 0], [0.014, 0.006]], wide, { w: 800, h: 600 }), true);
assert.equal(needsRefit([[50, 50], [51, 51]], wide, { w: 800, h: 600 }), true);      // off screen

// point to line: vertical line -> dx, horizontal -> dy, sloping -> none
assert.equal(pointToLineKind({ u: 0.1, v: 0 }, { u: 0.1, v: 0.2 }), 'dx');
assert.equal(pointToLineKind({ u: 0, v: 0.3 }, { u: 0.2, v: 0.3 }), 'dy');
assert.equal(pointToLineKind({ u: 0, v: 0 }, { u: 0.2, v: 0.1 }), null);

// centre rectangle: held about its centre, tied to the origin when the centre click was on it, and written in the existing grammar
const centred = addCentreRectangle(emptySketch(), [0, 0], [0.5, 0.3], ORIGIN);
const text = writeSketch(centred);
assert.deepEqual(writeSketch(readSketch(text)), text);
assert.ok(text.includes('vertical O p5') && text.includes('horizontal O p6'), text.join('\n'));
assert.ok(text.includes('midpoint p5 l1') && text.includes('midpoint p6 l4'), text.join('\n'));
assert.deepEqual([pointAt(centred, 'p5').u, pointAt(centred, 'p5').v], [0, -0.3]);
const free = addCentreRectangle(emptySketch(), [0.1, 0.2], [0.05, 0.04]);
assert.ok(writeSketch(free).some(row => /^point p5 100mm 200mm$/.test(row)), writeSketch(free).join('\n'));   // its own centre point

console.log('sketch input ok');

// item 28: a 17 px edge, a click on it 8 px from the top corner picks the edge; on the corner itself, or past the end, the corner
assert.equal(edgeBeatsPoint([100, 100], [100, 100], [100, 117], [100, 108]), true);
assert.equal(edgeBeatsPoint([100, 100], [100, 100], [100, 117], [101, 102]), false, 'within the clearance the corner wins');
assert.equal(edgeBeatsPoint([100, 100], [100, 100], [100, 117], [106, 96]), false, 'beyond the end of the line: the corner');
console.log('edge beats point: ok');

// item 30: Shift + drag pans with a drawing tool even over a point or line; Select reserves Shift for additive selection
assert.equal(shiftPans('line', true), true);
assert.equal(shiftPans('arc', false), true);
assert.equal(shiftPans('select', true), false);
assert.equal(shiftPans('select', false), false);
console.log('shift pans: ok');

// item 34: a 9 px circle about its centre: a click on the rim picks the circle, a click on the centre the point
assert.equal(roundBeatsPoint([100, 100], [100, 100], 9, [109, 100]), true);
assert.equal(roundBeatsPoint([100, 100], [100, 100], 9, [102, 100]), false);
assert.equal(roundBeatsPoint([140, 100], [100, 100], 40, [138, 100]), false, 'a point on the rim, clicked: the point');
console.log('round beats point: ok');

// item 35: a radius click snapped onto the centre uses the pointer's own place; any other snap is kept
assert.deepEqual(sizePoint([0, 0], [0.0013, 0.0002], [0, 0]), [0.0013, 0.0002]);
assert.deepEqual(sizePoint([0.005, 0], [0.0049, 0.0001], [0, 0]), [0.005, 0]);
console.log('size point: ok');
