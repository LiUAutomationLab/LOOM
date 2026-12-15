import assert from 'node:assert/strict';
import { alignsPointer, clearOfCovers, constraintClick, constraintFromSelection, placeLabels, toggleSelection } from './src/sketch/sketchInput.js';
import { ORIGIN, addEdge, addMidpoint, addPoint, addRule, emptySketch, mergePoints, writeSketch } from './src/sketch/sketchModel.js';

// Select: a plain click replaces, Shift/Ctrl/Cmd adds and takes out again, an empty click clears unless adding
let sel = toggleSelection(new Set(), `p:${ORIGIN}`);
assert.deepEqual([...sel], ['p:O']);
sel = toggleSelection(sel, 'p:p1', true);
assert.deepEqual([...sel].sort(), ['p:O', 'p:p1']);
sel = toggleSelection(sel, 'e:l1', true);
assert.equal(sel.size, 3);
sel = toggleSelection(sel, 'p:O', true);
assert.deepEqual([...sel].sort(), ['e:l1', 'p:p1']);
assert.deepEqual([...toggleSelection(sel, 'p:p2')], ['p:p2']);
assert.deepEqual([...toggleSelection(sel, 'p:p1')], ['p:p1']);              // a plain click on a selected item keeps just it
assert.equal(toggleSelection(sel, null).size, 0);
assert.equal(toggleSelection(sel, null, true).size, 2);
const before = new Set(['p:a']); toggleSelection(before, 'p:b', true); assert.equal(before.size, 1);   // the old set is not changed

// Two clicks: Vertical with the origin, then the circle centre above it
const line = { name: 'l1', t: 'line', a: 'p1', b: 'p2' }, other = { name: 'l2', t: 'line', a: 'p3', b: 'p4' }, circle = { name: 'c1', t: 'circle', c: 'p5' }, arc = { name: 'a1', t: 'arc', c: 'p6', a: 'p7', b: 'p8' };
let step = constraintClick('vertical', null, { point: ORIGIN });
assert.deepEqual(step, { draft: { point: ORIGIN } });
assert.equal(constraintClick('vertical', step.draft, { point: ORIGIN }), null);           // the same point again: wait
assert.deepEqual(constraintClick('vertical', step.draft, { point: 'p5', edge: line }), { apply: { t: 'vertical', refs: [ORIGIN, 'p5'] } });   // a point wins over a line under it
assert.deepEqual(constraintClick('horizontal', null, { edge: line }), { apply: { t: 'horizontal', refs: ['l1'] } });
assert.deepEqual(constraintClick('horizontal', { point: 'p1' }, { edge: line }), { apply: { t: 'horizontal', refs: ['l1'] } });
assert.deepEqual(constraintClick('horizontal', { point: 'p1' }, {}), { draft: null });    // empty space forgets the first point
assert.equal(constraintClick('horizontal', null, { edge: circle }), null);
// Coincident
step = constraintClick('coincident', null, { point: 'p1' });
assert.deepEqual(step, { draft: { point: 'p1' } });
assert.deepEqual(constraintClick('coincident', step.draft, { point: 'p2' }), { apply: { merge: ['p1', 'p2'] } });
// a point and a line, circle or arc, in either order: the point goes on it (hand build item 19); never a shape's own end or centre
step = constraintClick('coincident', null, { edge: line });
assert.equal(step.draft.edge, 'l1', 'a line first is remembered');
assert.deepEqual(constraintClick('coincident', step.draft, { point: 'p9' }), { apply: { online: ['p9', 'l1'] } });
assert.equal(constraintClick('coincident', step.draft, { point: 'p1' }), null, 'a line end is already on it');
assert.equal(constraintClick('coincident', step.draft, { edge: other }), null, 'two lines are not coincident');
assert.deepEqual(constraintClick('coincident', { point: 'p9' }, { edge: circle }), { apply: { online: ['p9', 'c1'] } });
assert.deepEqual(constraintClick('coincident', { point: 'p9' }, { edge: arc }), { apply: { online: ['p9', 'a1'] } });
assert.equal(constraintClick('coincident', { point: 'p5' }, { edge: circle }), null, 'a centre does not go on its own circle');
assert.deepEqual(constraintFromSelection('coincident', ['p9'], [circle]), { online: ['p9', 'c1'] });
// Midpoint, in either order; never a line's own end
assert.deepEqual(constraintClick('midpoint', { point: 'p9' }, { edge: line }), { apply: { midpoint: ['p9', 'l1'] } });
assert.equal(constraintClick('midpoint', { point: 'p1' }, { edge: line }), null);
step = constraintClick('midpoint', null, { edge: line });
assert.equal(step.draft.edge, 'l1');
assert.deepEqual(constraintClick('midpoint', step.draft, { point: 'p9' }), { apply: { midpoint: ['p9', 'l1'] } });
assert.equal(constraintClick('midpoint', step.draft, { point: 'p2' }), null);
// Parallel, Perpendicular, Equal
step = constraintClick('parallel', null, { edge: line });
assert.deepEqual(step, { draft: { edge: 'l1', kind: 'line' } });
assert.deepEqual(constraintClick('parallel', step.draft, { edge: other }), { apply: { t: 'parallel', refs: ['l1', 'l2'] } });
assert.equal(constraintClick('parallel', step.draft, { edge: line }), null);
assert.deepEqual(constraintClick('perpendicular', { edge: 'c1', kind: 'circle' }, { edge: line }), { apply: { t: 'perpendicular', refs: ['c1', 'l1'] } }, 'a line square to a circle (SK-063)');
assert.equal(constraintClick('perpendicular', { edge: 'c1', kind: 'circle' }, { edge: arc }), null);
assert.equal(constraintClick('equal', { edge: 'l1', kind: 'line' }, { edge: circle }), null);
assert.deepEqual(constraintClick('equal', { edge: 'c1', kind: 'circle' }, { edge: arc }), { apply: { t: 'equal', refs: ['c1', 'a1'] } });
assert.equal(constraintClick('trim', null, { edge: line }), null);

// From a selection made first
assert.deepEqual(constraintFromSelection('vertical', [ORIGIN, 'p5']), { t: 'vertical', refs: [ORIGIN, 'p5'] });
assert.deepEqual(constraintFromSelection('coincident', ['p1', 'p2']), { merge: ['p1', 'p2'] });
assert.deepEqual(constraintFromSelection('midpoint', ['p9'], [line]), { midpoint: ['p9', 'l1'] });
assert.equal(constraintFromSelection('midpoint', ['p1'], [line]), null);
assert.deepEqual(constraintFromSelection('perpendicular', [], [line, other]), { t: 'perpendicular', refs: ['l1', 'l2'] });
assert.equal(constraintFromSelection('equal', [], [line, circle]), null);
assert.deepEqual(constraintFromSelection('equal', [], [circle, arc]), { t: 'equal', refs: ['c1', 'a1'] });
assert.equal(constraintFromSelection('vertical', [ORIGIN]), null);
assert.equal(constraintFromSelection('vertical', [ORIGIN, 'p5'], [line]), null);

// What they write is the MT the editor always wrote: a two-point vertical rule, a merge onto the origin
let m = emptySketch(), centre; [m, centre] = addPoint(m, 0, 0.055); [m] = addEdge(m, 'circle', { c: centre, r: 0.025 });
const ruled = writeSketch(addRule(m, 'vertical', [ORIGIN, centre]));
assert.ok(ruled.some(row => /vertical/i.test(JSON.stringify(row)) && JSON.stringify(row).includes(centre)), JSON.stringify(ruled));
const merged = mergePoints(m, centre, ORIGIN);
assert.ok(!merged.items.some(item => item.t === 'point' && item.name === centre) && merged.items.find(item => item.t === 'circle').c === ORIGIN);   // the origin stays
assert.ok(addMidpoint(m, centre, 'l1').items.some(item => item.t === 'midpoint'));

// Labels: a clear one stays, one on top of another is nudged clear, obstacles count, order is kept
const overlap = (a, b) => Math.abs(a[0] - b[0]) * 2 < a[2] + b[2] && Math.abs(a[1] - b[1]) * 2 < a[3] + b[3];
let spots = placeLabels([{ x: 100, y: 100, w: 50, h: 20 }, { x: 300, y: 100, w: 50, h: 20 }]);
assert.deepEqual(spots, [[100, 100], [300, 100]]);
const boxes = [{ x: 100, y: 100, w: 50, h: 20 }, { x: 105, y: 104, w: 50, h: 20 }, { x: 100, y: 100, w: 60, h: 20 }];
spots = placeLabels(boxes);
assert.deepEqual(spots[0], [100, 100]);
for (let i = 0; i < spots.length; i++) for (let j = i + 1; j < spots.length; j++)
  assert.ok(!overlap([...spots[i], boxes[i].w, boxes[i].h], [...spots[j], boxes[j].w, boxes[j].h]), `labels ${i} and ${j} overlap: ${JSON.stringify(spots)}`);
for (const [i, s] of spots.entries()) assert.ok(Math.hypot(s[0] - boxes[i].x, s[1] - boxes[i].y) < 80, 'nudged only a little');
spots = placeLabels([{ x: 50, y: 50, w: 40, h: 20 }], [{ x: 50, y: 50, w: 18, h: 16 }]);
assert.ok(!overlap([...spots[0], 40, 20], [50, 50, 18, 16]));
// the case from the bug: "0 mm" over "25 mm"
spots = placeLabels([{ x: 400, y: 200, w: 50, h: 20 }, { x: 410, y: 195, w: 36, h: 20 }]);
assert.ok(!overlap([...spots[0], 50, 20], [...spots[1], 36, 20]));

// Labels stay in the drawing and out from under the panels over it (21 Nov: in a narrow drawing an ellipse's value sat under the Inspect panel)
const view = { w: 615, h: 600 }, inspect = { left: 303, top: 100, right: 603, bottom: 340 };
const under = (s, w, h, c) => s[0] + w / 2 > c.left && s[0] - w / 2 < c.right && s[1] + h / 2 > c.top && s[1] - h / 2 < c.bottom;
spots = placeLabels([{ x: 500, y: 200, w: 45, h: 20 }, { x: 590, y: 300, w: 45, h: 20 }, { x: 100, y: 400, w: 45, h: 20 }], [], { view, covers: [inspect] });
for (const s of spots) assert.ok(!under(s, 45, 20, inspect), `a value is under the panel: ${JSON.stringify(spots)}`);
for (const s of spots) assert.ok(s[0] - 22.5 >= 0 && s[0] + 22.5 <= view.w && s[1] - 10 >= 0 && s[1] + 10 <= view.h, 'inside the drawing');
assert.deepEqual(spots[2], [100, 400], 'a value clear of the panel stays where it is');
assert.ok(Math.abs(spots[1][1] - 350 - 4) < 1e-9 || spots[1][0] < 303, 'moved out the nearest way (below the panel, or left of it)');
assert.ok(!overlap([...spots[0], 45, 20], [...spots[1], 45, 20]), 'two values pushed out of the panel do not land on each other');
// a value past the edge of the drawing comes back in; with no view given nothing changes (the old callers)
assert.deepEqual(clearOfCovers({ x: 610, y: 5, w: 45, h: 20 }, view, []), { x: 615 - 22.5 - 4, y: 14, w: 45, h: 20 });
assert.deepEqual(placeLabels([{ x: 610, y: 5, w: 45, h: 20 }]), [[610, 5]]);
// the bars along the top are covers too (the status chip, the tool's options, the Cancel/Finish corner): a value under the top edge is moved
// out from under them, also in the crowded case where the chip and the options drop a row below the corner
const wide = { w: 900, h: 500 }, tree = { left: 10, top: 10, right: 240, bottom: 400 };
const chip = { left: 252, top: 10, right: 520, bottom: 40 }, corner = { left: 760, top: 10, right: 890, bottom: 40 }, options = { left: 600, top: 46, right: 888, bottom: 74 };
const crowdedView = { w: 620, h: 500 }, crowdedCorner = { left: 480, top: 10, right: 610, bottom: 40 }, crowdedChip = { left: 252, top: 56, right: 520, bottom: 86 }, crowdedOptions = { left: 330, top: 92, right: 608, bottom: 120 };
for (const [name, at, covers, labels] of [
  ['one row', wide, [tree, chip, corner, options], [{ x: 400, y: 20, w: 50, h: 20 }, { x: 800, y: 30, w: 50, h: 20 }, { x: 700, y: 60, w: 50, h: 20 }, { x: 300, y: 300, w: 50, h: 20 }]],
  ['crowded', crowdedView, [tree, crowdedCorner, crowdedChip, crowdedOptions], [{ x: 400, y: 70, w: 50, h: 20 }, { x: 560, y: 25, w: 50, h: 20 }, { x: 450, y: 105, w: 50, h: 20 }, { x: 300, y: 20, w: 50, h: 20 }, { x: 400, y: 300, w: 50, h: 20 }]],
]) {
  const placed = placeLabels(labels, [], { view: at, covers });
  placed.forEach((s, i) => {
    for (const c of covers) assert.ok(!under(s, labels[i].w, labels[i].h, c), `${name}: value ${i} is under a top bar or panel: ${JSON.stringify(s)} under ${JSON.stringify(c)}`);
    assert.ok(s[0] - 25 >= 0 && s[0] + 25 <= at.w && s[1] - 10 >= 0 && s[1] + 10 <= at.h, `${name}: value ${i} inside the drawing`);
    placed.slice(i + 1).forEach((t, j) => assert.ok(!overlap([...s, 50, 20], [...t, 50, 20]), `${name}: values ${i} and ${i + 1 + j} land on each other`));
  });
  assert.deepEqual(placed.at(-1), [labels.at(-1).x, labels.at(-1).y], `${name}: a value clear of the bars stays where it is`);
}
// the panels cover the whole drawing: kept in the drawing at least
assert.deepEqual(clearOfCovers({ x: 50, y: 50, w: 40, h: 20 }, { w: 100, h: 100 }, [{ left: 0, top: 0, right: 100, bottom: 100 }]), { x: 50, y: 50, w: 40, h: 20 });

// The drawing aids beside the pointer (midpoint mark, "in line" guides): drawing tools, and Select only while it drags
assert.equal(alignsPointer('select'), false, 'Select, just hovering');
assert.equal(alignsPointer('select', true), true, 'Select dragging a point');
for (const tool of ['line', 'rect', 'circle', 'spline', 'point']) assert.equal(alignsPointer(tool), true, tool);

console.log('sketch selection: ok');
