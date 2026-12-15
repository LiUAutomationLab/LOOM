// Closed areas where lines branch, small gaps and outlines that cross themselves (gap audit SK-102, SK-095, SK-096).
import test from 'node:test';
import assert from 'node:assert/strict';
import { areaOffer, closeGaps, freeArrow, holdsPoint, middleOf, smallGaps, toggleArea, useAllAreas } from './src/sketch/sketchAreas.js';
import { offsetDistance, offsetStatement } from './src/sketch/sketchTools.js';
import { touchingEdges } from './src/sketch/sketchInput.js';
import { edgesOf, isRegion, readSketch, writeSketch } from './src/sketch/sketchModel.js';

const AREAS = [{ at: [.04, .005], rings: [], statement: -1 }, { at: [.02, .015], rings: [], statement: -1 }];
test('SK-102: areas are offered only when the drawing branches and none is picked', () => {
  const solved = { solved: true, closed: false, areas: AREAS, inspect: { branches: ['O', 'r.p3'] } };
  assert.equal(areaOffer(solved).text, 'Lines branch at O and r.p3. Choose the areas to use (2 closed areas).');
  assert.equal(areaOffer({ ...solved, closed: true, areas: [AREAS[0]] }), null); assert.equal(areaOffer({ ...solved, areas: [] }), null); assert.equal(areaOffer(null), null);
});
test('SK-102: an area is used with one click and left out with the next', () => {
  const model = readSketch(['rectangle r O 60mm 20mm', 'line d r.p1 r.p3']), all = useAllAreas(model, AREAS);
  assert.deepEqual(writeSketch(all).slice(2), ['region 40mm 5mm', 'region 20mm 15mm']);
  const one = toggleArea(all, { ...AREAS[0], statement: 0 });
  assert.deepEqual(one.items.filter(isRegion).map(item => item.text), ['region 20mm 15mm']);
});
test('SK-095: near loose ends become one point, each end once and the nearest first', () => {
  const solved = { points: { a: [0, 0], b: [.00005, 0], c: [.00006, 0], d: [.02, 0] }, inspect: { loose_ends: ['a', 'b', 'c', 'd'] } };
  const gaps = smallGaps(solved, .0001);
  assert.deepEqual(gaps.map(row => [row.a, row.b]), [['b', 'c']]);
  assert.equal(smallGaps(solved, .000001).length, 0); assert.equal(smallGaps(null, 1).length, 0);
  assert.deepEqual(writeSketch(closeGaps(readSketch(['point a 0mm 0mm']), [{ a: 'b', b: 'c' }])).at(-1), 'coincident b c');
});
test('SK-091: a double arrow runs to both sides of the point', () => {
  assert.match(freeArrow([1, 2], 1, 0, 10), /^M-9 2L11 2M/);
});
test('SK-088: an arc has a middle to snap to, as a line has', () => {
  const model = readSketch(['point c 0mm 0mm', 'point a 10mm 0mm', 'point b 0mm 10mm', 'arc k c a b', 'line l a b', 'circle h c 3mm']), [arc, line, circle] = ['k', 'l', 'h'].map(name => edgesOf(model).find(edge => edge.name === name));
  middleOf(model, arc).forEach(value => assert.ok(Math.abs(value - .01 * Math.SQRT1_2) < 1e-12));
  assert.deepEqual(middleOf(model, line), [.005, .005]); assert.equal(middleOf(model, circle), null);
  assert.ok(holdsPoint('line', {})); assert.ok(holdsPoint('circle', null)); assert.ok(!holdsPoint('circle', {})); assert.ok(!holdsPoint('dimension', null));
  assert.equal(touchingEdges(edgesOf(model), { onEdges: ['mid:l'] }, name => ({ a: [.01, 0], b: [0, .01] })[name]).length, 1, 'a line from there can still go square to it');
});
test('SK-046: the Offset box takes an expression with the parameters', () => {
  const parameters = [{ name: 'wall', type: 'Length', default: '4 mm', value: .004 }], model = readSketch(['rectangle r O 60mm 20mm', 'circle h O 3mm']);
  assert.equal(offsetDistance('2', 'mm', parameters), '2mm'); assert.equal(offsetDistance('-2 in', 'mm', parameters), '-2in');
  const typed = offsetDistance('-wall / 2', 'mm', parameters); assert.equal(typed, '-inputs.wall / 2');
  assert.equal(offsetDistance('nothing / 2', 'mm', parameters), null); assert.equal(offsetDistance('', 'mm', parameters), null);
  const made = offsetStatement(model, ['h'], typed, { parameters });
  assert.match(writeSketch(made).at(-1), /^offset of1 -#0 h$/); assert.deepEqual(made.dims, ['inputs.wall / 2']);
});
test('SK-103: overlapping outlines that were joined offer their areas', () => {
  const answer = { solved: true, closed: true, crosses: [], areas: [...AREAS, { ...AREAS[0] }], inspect: { branches: [] } };
  assert.match(areaOffer(answer).text, /joined into one shape/); assert.match(areaOffer({ ...answer, crosses: [{}] }).text, /crosses itself/);
  assert.equal(areaOffer({ ...answer, areas: [{ ...AREAS[0], statement: 0 }, AREAS[1]] }), null, 'an area is picked already');
});
