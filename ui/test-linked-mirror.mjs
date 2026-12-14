import assert from 'node:assert/strict';
import { mirrorEdges, readSketch, removeSelected, rulesOf, writeSketch } from './src/sketch/sketchModel.js';

// linked mirror: one symmetric rule per new point, equal radius for circles, and the copy's own rules left out
const base = ['point a 0.05 0.02', 'point b 0.05 0.06', 'point c 0.08 0.04', 'line l1 a b', 'line l2 b c', 'line l3 c a', 'point m 0 -0.1', 'point n 0 0.1', 'axis ax m n', 'vertical l1'];
const linked = mirrorEdges(readSketch(base), ['l1', 'l2', 'l3'], 'ax', true);
const symmetric = linked.items.filter(i => i.t === 'symmetric');
assert.equal(symmetric.length, 3, 'one for each of a, b and c');
assert.deepEqual(symmetric.map(i => [i.a, i.line]), [['a', 'ax'], ['b', 'ax'], ['c', 'ax']]);
assert.equal(linked.items.filter(i => i.t === 'vertical').length, 1, 'the copy is held by the mirror, not by a second vertical rule');
assert.ok(writeSketch(linked).some(line => line.startsWith('symmetric a ')));
assert.deepEqual(writeSketch(readSketch(writeSketch(linked))), writeSketch(linked));

// a copy-only mirror writes no symmetric rule
assert.equal(mirrorEdges(readSketch(base), ['l1'], 'ax', false).items.some(i => i.t === 'symmetric'), false);

// a point on the mirror line is shared and gets no rule
const onAxis = mirrorEdges(readSketch(['point a 0 0.02', 'point b 0.05 0.06', 'line l1 a b', 'point m 0 -0.1', 'point n 0 0.1', 'axis ax m n']), ['l1'], 'ax', true);
assert.equal(onAxis.items.filter(i => i.t === 'symmetric').length, 1);

// circles keep their radius equal to the original
const discs = mirrorEdges(readSketch(['point c 0.05 0.05', 'circle c1 c 0.01', 'point m 0 -0.1', 'point n 0 0.1', 'axis ax m n']), ['c1'], 'ax', true);
assert.equal(discs.items.some(i => i.t === 'equal'), true);

// deleting the mirror line, or an original point, takes the rule with it
assert.equal(removeSelected(linked, new Set(['e:ax'])).items.some(i => i.t === 'symmetric'), false);
assert.equal(removeSelected(linked, new Set(['p:b'])).items.filter(i => i.t === 'symmetric').length, 2);

// the panel can list them
assert.ok(rulesOf(linked, 'e', 'ax').some(rule => rule.label.startsWith('mirror line')));
assert.ok(rulesOf(linked, 'p', 'a').some(rule => rule.label.startsWith('mirror of')));

console.log('linked mirror ok');
