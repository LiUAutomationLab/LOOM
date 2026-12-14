import assert from 'node:assert/strict';
import { dimensionIndexOf, measure, readSketch, removeRule, rulesOf, setFixed, setSize, writeSketch } from './src/sketch/sketchModel.js';

const model = readSketch(['point a 0 0', 'point b 0.04 0.03', 'point c 0.1 0', 'line l1 a b', 'line l2 b c', 'circle k1 c 0.01', 'horizontal l2', 'perpendicular l1 l2', 'midpoint a l2'], []);
const edge = name => model.items.find(item => item.name === name);

// measuring
const l1 = measure(model, edge('l1'));
assert.ok(Math.abs(l1.length - 0.05) < 1e-12);
assert.ok(Math.abs(l1.angle - 36.8699) < 1e-3);
assert.equal(measure(model, edge('k1')).radius, 0.01);
assert.deepEqual(measure(model, edge('k1')).centre, [0.1, 0]);

// the rules on an edge, by name, with the other edge they relate to
assert.deepEqual(rulesOf(model, 'e', 'l2').map(r => r.label), ['horizontal', 'perpendicular to l1', 'middle at a']);
assert.deepEqual(rulesOf(model, 'e', 'l1').map(r => r.label), ['perpendicular to l2']);
assert.deepEqual(rulesOf(model, 'p', 'a').map(r => r.label), ['midpoint of l2']);

// deleting a rule leaves the others
const without = removeRule(model, rulesOf(model, 'e', 'l1')[0].index);
assert.equal(without.items.some(i => i.t === 'perpendicular'), false);
assert.equal(without.items.some(i => i.t === 'horizontal'), true);

// giving a line a length adds a dimension, and the next time edits it instead
const sized = setSize(model, edge('l1'), '60 mm');
assert.equal(sized.dims.length, 1);
assert.equal(dimensionIndexOf(sized, edge('l1')), 0);
const resized = setSize(sized, edge('l1'), 'reach = 70 mm');
assert.equal(resized.dims.length, 1);
assert.equal(resized.dims[0], 'reach = 70 mm');
assert.equal(resized.items.filter(i => i.t === 'dim').length, 1);
assert.ok(writeSketch(resized).includes('dim distance a b #0'));

// a radius works the same way, and a circle and a line do not share dimensions
const rounder = setSize(resized, edge('k1'), '12 mm');
assert.equal(rounder.dims.length, 2);
assert.equal(dimensionIndexOf(rounder, edge('k1')), 1);
assert.equal(dimensionIndexOf(rounder, edge('l1')), 0);
assert.ok(writeSketch(rounder).includes('dim radius k1 #1'));
// the other way round counts as the same line
assert.equal(dimensionIndexOf(readSketch(['point a 0 0', 'point b 1 0', 'line l1 a b', 'dim distance b a #0'], ['5 mm']), { t: 'line', name: 'l1', a: 'a', b: 'b' }), 0);

// fixing a point writes `fixed`
assert.ok(writeSketch(setFixed(model, 'b', true)).includes('point b 40mm 30mm fixed'));
assert.ok(!writeSketch(setFixed(setFixed(model, 'b', true), 'b', false)).includes('fixed'));

console.log('sketch properties ok');

// Typed positions move the rule-linked group (hand build item 8): p1-p2 a vertical line, p2-p3 a horizontal one. Across moves p1 and p2
// together (p3 stays), Up moves p1 alone (p2 and p3 keep their height)... and the held targets name each moved point.
{
  const { moveTyped, ruleGroup, readSketch: read, pointAt: at } = await import('./src/sketch/sketchModel.js');
  const m = read(['point p1 0.01 0.05', 'point p2 0.01 0', 'point p3 0.06 0', 'line l1 p1 p2', 'line l2 p2 p3', 'vertical l1', 'horizontal l2']);
  assert.deepEqual(ruleGroup(m, 'p1', 'u').sort(), ['p1', 'p2']);
  assert.deepEqual(ruleGroup(m, 'p2', 'v').sort(), ['p2', 'p3']);
  const across = moveTyped(m, 'p1', 0.078, 0.05);
  assert.equal(at(across.model, 'p1').u, 0.078); assert.equal(at(across.model, 'p2').u, 0.078); assert.equal(at(across.model, 'p3').u, 0.06);
  assert.deepEqual(Object.keys(across.targets).sort(), ['p1', 'p2']);
  const up = moveTyped(m, 'p2', 0.01, 0.02);
  assert.equal(at(up.model, 'p3').v, 0.02, 'the horizontal partner rises with it'); assert.equal(at(up.model, 'p1').v, 0.05, 'the vertical partner keeps its height');
  console.log('typed positions move the rule-linked group: ok');
}

// item 31: typed points stay held in later solves; a deleted point's hold is dropped, and this edit's own targets win
{
  const { heldTargets, readSketch: read } = await import('./src/sketch/sketchModel.js');
  const m = read(['point p1 0.01 0', 'point p2 0.02 0']);
  assert.deepEqual(heldTargets(m, { p1: [0.01, 0], gone: [1, 1] }), { p1: [0.01, 0] });
  assert.deepEqual(heldTargets(m, { p1: [0.01, 0] }, { p1: [0.03, 0], p2: [0.02, 0.01] }), { p1: [0.03, 0], p2: [0.02, 0.01] });
  assert.equal(heldTargets(m, {}), null, 'nothing typed: a plain solve');
  console.log('typed points are held: ok');
}
