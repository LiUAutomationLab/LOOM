import assert from 'node:assert/strict';
import { effectiveGhost, ghostOthers, groupsHolding, hideBodies, hideOthers, reminderText } from './src/bodyVisibility.js';
import { filterPreviewOutputs } from './src/previewOutputs.js';

const group = (key, ...ids) => ({ key, ids: new Set(ids) });
const groups = [group('a:solid', 'a1', 'a2'), group('b:solid', 'b1'), group('c:solid', 'c1')];

assert.deepEqual(groupsHolding(groups, ['b1']).map(g => g.key), ['b:solid']);
assert.deepEqual(groupsHolding(groups, ['a2', 'c1']).map(g => g.key), ['a:solid', 'c:solid']);
assert.deepEqual(groupsHolding(groups, ['nothing']), []);

// hide: adds, and keeps what was hidden
assert.deepEqual([...hideBodies(new Set(['c:solid']), groupsHolding(groups, ['a1']))].sort(), ['a:solid', 'c:solid']);
// hide others: everything but the targets
assert.deepEqual([...hideOthers(new Set(), groups, groupsHolding(groups, ['b1']))].sort(), ['a:solid', 'c:solid']);
// ... and with no target it changes nothing
const none = new Set(['x']);
assert.equal(hideOthers(none, groups, []), none);

// ghost others: not the targets, not what is hidden
assert.deepEqual([...ghostOthers(groups, groupsHolding(groups, ['b1']), new Set(['c:solid']))], ['a:solid']);
assert.equal(ghostOthers(groups, [], new Set()).size, 0);

// the setting: only while something is selected
const manual = new Set();
assert.equal(effectiveGhost(manual, groups, ['b1'], new Set(), false), manual);
assert.equal(effectiveGhost(manual, groups, [], new Set(), true), manual);
assert.deepEqual([...effectiveGhost(manual, groups, ['b1'], new Set(), true)].sort(), ['a:solid', 'c:solid']);

assert.equal(reminderText(0, 0), '');
assert.equal(reminderText(1, 0), '1 body hidden');
assert.equal(reminderText(3, 2), '3 bodies hidden · 2 faded');
assert.equal(reminderText(0, 2), '2 faded');

// the view: a faded body's mesh is marked, a hidden one is gone, the rest is untouched
const wire = { meshes: [1, 2, 3].map(n => ({ id: `m${n}`, provenance: { producer_method_instance_id: `p${n}`, output_port: 'solid' } })) };
const data = { points: new Map(), segments: [], meshes: wire.meshes };
const shown = filterPreviewOutputs(data, wire, new Set(['p1:solid']), new Set(['p2:solid']));
assert.deepEqual(shown.meshes.map(m => m.id), ['m2', 'm3']);
assert.equal(shown.meshes.find(m => m.id === 'm2').ghost, true);
assert.equal(shown.meshes.find(m => m.id === 'm3').ghost, undefined);
assert.equal(filterPreviewOutputs(data, wire, new Set()).meshes[0], wire.meshes[0], 'with nothing faded the rows are the same objects (no churn)');
console.log('body visibility ok');
