import assert from 'node:assert/strict';
import test from 'node:test';
import { deleteDialog, deleteParams } from './src/moduleCommands.js';

// The Delete dialog of the Browser (and of the History strip and the 3D view, which ask the Browser): a feature in the middle of the history goes on
// its own, the next feature working on what it worked on (module.delete bridge, 2026-12-09); taking what reads it too is the second answer.
const chain = { module: 'cut2', dependants: [{ name: 'rounded' }], outputs: ['output Solid solid source steps.rounded.solid;'], handed_back: [],
  blocked: "used by rounded; it would take the model's last output",
  bridge: { possible: true, rewires: [{ reader: 'rounded', from: 'cut2.solid', to: 'cut1.solid' }], reason: '' } };

test('a feature in the middle is deleted on its own: the next feature works on its input', () => {
  const ask = deleteDialog(chain, 'cut2');
  assert.equal(ask.confirmLabel, 'Delete cut2');
  assert.deepEqual(ask.params, { name: 'cut2', bridge: true });
  assert.match(ask.message, /rounded works on cut1\.solid instead/);
  assert.equal(ask.alternative, null);         // taking rounded too would take the model's last output: no second answer
});

test('when the readers can go too, deleting them is the second answer', () => {
  const ask = deleteDialog({ ...chain, dependants: [{ name: 'rounded' }, { name: 'drilled' }], blocked: 'used by rounded' }, 'cut2');
  assert.equal(ask.confirmLabel, 'Delete cut2');
  assert.deepEqual(ask.alternative, { label: 'Delete 3 modules', params: { name: 'cut2', cascade: true } });
  assert.match(ask.message, /Or delete rounded and drilled with it \(3 modules\)/);
});

test('when it cannot go on its own the dialog says why, and offers what it offered before', () => {
  const reason = 'rounded reads cut2.face, which is not a solid cut2 passes on';
  const refused = deleteDialog({ ...chain, bridge: { possible: false, rewires: [], reason } }, 'cut2');
  assert.equal(refused.title, 'Cannot delete cut2');
  assert.equal(refused.params, null);
  assert.ok(refused.message.includes(`cut2 cannot go on its own: ${reason}.`));
  const cascade = deleteDialog({ ...chain, blocked: 'used by rounded', bridge: { possible: false, rewires: [], reason } }, 'cut2');
  assert.deepEqual([cascade.confirmLabel, cascade.params], ['Delete 2 modules', { name: 'cut2', cascade: true }]);
  assert.ok(cascade.message.includes('rounded reads cut2, so it goes with it. cut2 cannot go on its own'));
});

test('the last feature and a leaf are deleted as before', () => {
  const last = deleteDialog({ module: 'rounded', dependants: [], outputs: ['output Solid solid source steps.rounded.solid;'], handed_back: ['cut2.solid'], blocked: '',
    bridge: { possible: false, rewires: [], reason: 'nothing reads it' } }, 'rounded');
  assert.deepEqual([last.confirmLabel, last.params], ['Delete', { name: 'rounded' }]);
  assert.match(last.message, /The model's output goes back to cut2\.solid\./);
  assert.doesNotMatch(last.message, /nothing reads it/);
});

test('what only the deleted feature used is offered with it, ticked, and sent as absorbed', () => {
  const plan = { ...chain, module: 'cut_1', bridge: { possible: true, rewires: [{ reader: 'hole_1', from: 'cut_1.solid', to: 'union_2.solid' }], reason: '' },
    absorbed: [{ name: 'sketch_3', class: 'Geometry.Sketches.Sketch' }] };
  const ask = deleteDialog(plan, 'cut_1');
  assert.deepEqual(ask.check, { label: 'Also delete sketch_3 (only cut_1 used it)', checked: true });
  assert.deepEqual(deleteParams(ask, true), { name: 'cut_1', bridge: true, absorbed: true });
  assert.deepEqual(deleteParams(ask, false), { name: 'cut_1', bridge: true });
  const two = deleteDialog({ ...plan, absorbed: [{ name: 'extrude_2' }, { name: 'sketch_2' }] }, 'union_1');
  assert.equal(two.check.label, 'Also delete extrude_2 and sketch_2 (only union_1 used them)');
  const leaf = deleteDialog({ module: 'peg', dependants: [], outputs: [], handed_back: [], blocked: '', bridge: { possible: false, rewires: [], reason: 'nothing reads it' },
    absorbed: [{ name: 'sketch_9' }] }, 'peg');
  assert.deepEqual(deleteParams(leaf, true), { name: 'peg', absorbed: true });         // a plain delete takes them too
  assert.equal(deleteDialog(chain, 'cut2').check, null);                                 // nothing absorbed: no tick box
  assert.equal(deleteParams(deleteDialog({ ...chain, bridge: { possible: false, rewires: [], reason: 'x' } }, 'cut2'), true), null);   // "Cannot delete": OK only closes
});

test('a part that followed the deleted one is said to stay, as a fixed copy', () => {
  const kept = { links_kept: [{ name: 'arm', input: 'plate_edge', reads: 'plate' }] };
  assert.match(deleteDialog({ module: 'plate', ...kept }, 'plate').message, /arm followed it and keeps its place as a fixed copy\. Undo/);
  assert.match(deleteDialog({ module: 'plate', dependants: [{ name: 'on_top' }], ...kept }, 'plate').message, /on_top reads plate, so it goes with it\..* arm followed it/);
});
