// F10: dragging a flat face writes or edits one Press pull line. Pure helpers only (the drag in the 3D view is not exercised here).
import assert from 'node:assert/strict';
import test from 'node:test';
import { faceDragCommand, lastFaceMove, snapFaceDistance } from './src/faceDrag.js';

const TOP = { solid: 'block.solid', point: [0.02, 0.02, 0.02], direction: [0, 0, 1] };

test('a first drag inserts a Press pull of that face with the distance', () => {
  const out = faceDragCommand([{ name: 'block', class: 'Geometry.Solids.Box', bindings: {} }], { ...TOP, metres: 0.005 }, { units: 'mm' });
  assert.equal(out.command, 'module.insert');
  assert.equal(out.params.class, 'Geometry.Operations.PressPullFaces');
  assert.deepEqual(out.params.bindings, { solid: 'block.solid', at: '[Pick(0.02, 0.02, 0.02, 0, 0, 1)]', distance: '5 mm', selector: '""' });
});

test('pulling inwards writes a negative distance', () => {
  assert.equal(faceDragCommand([], { ...TOP, metres: -0.0035 }, { units: 'mm' }).params.bindings.distance, '-3.5 mm');
});

test('a zero drag, or no solid, writes nothing', () => {
  assert.equal(faceDragCommand([], { ...TOP, metres: 0 }), null);
  assert.equal(faceDragCommand([], { ...TOP, solid: '', metres: 0.005 }), null);
  assert.equal(faceDragCommand([], { ...TOP, metres: NaN }), null);
});

const MOVED = { name: 'moved', class: 'Geometry.Operations.PressPullFaces', bindings: { solid: 'block.solid', at: '[Pick(20 mm, 20 mm, 20 mm, 0, 0, 1)]', distance: '5 mm', selector: '""' } };

test('dragging the same face again edits that feature: the distances add', () => {
  const again = { solid: 'moved.solid', point: [0.02, 0.01, 0.025], direction: [0, 0, 1], metres: 0.003 };   // the face now stands 5 mm higher
  const out = faceDragCommand([{ name: 'block', class: 'Geometry.Solids.Box', bindings: {} }, MOVED], again, { units: 'mm' });
  assert.equal(out.command, 'module.edit');
  assert.deepEqual(out.params, { name: 'moved', bindings: { distance: '8 mm' } });
});

test('a different face, or a body the newest feature did not make, gets a new feature', () => {
  const side = { solid: 'moved.solid', point: [0.04, 0.02, 0.01], direction: [1, 0, 0], metres: 0.002 };
  assert.equal(faceDragCommand([MOVED], side, { units: 'mm' }).command, 'module.insert');
  const stale = { solid: 'block.solid', point: [0.02, 0.02, 0.025], direction: [0, 0, 1], metres: 0.002 };   // not the newest module's output
  assert.equal(faceDragCommand([MOVED], stale, { units: 'mm' }).command, 'module.insert');
  const parallel = { solid: 'moved.solid', point: [0.02, 0.02, 0.0], direction: [0, 0, 1], metres: 0.002 };   // the bottom, not the moved top
  assert.equal(faceDragCommand([MOVED], parallel, { units: 'mm' }).command, 'module.insert');
});

test('a Press pull that moves other faces too is not edited', () => {
  const wide = { ...MOVED, bindings: { ...MOVED.bindings, selector: '"top, vertical"' } };
  assert.equal(lastFaceMove([wide], 'moved.solid', [0.02, 0.02, 0.025], [0, 0, 1], 'mm'), null);
  const two = { ...MOVED, bindings: { ...MOVED.bindings, at: '[Pick(20 mm, 20 mm, 20 mm, 0, 0, 1), Pick(0, 0, 0, 0, 0, -1)]' } };
  assert.equal(lastFaceMove([two], 'moved.solid', [0.02, 0.02, 0.025], [0, 0, 1], 'mm'), null);
});

test('a suppressed newest feature is skipped, and a distance that is an expression is not edited', () => {
  assert.equal(lastFaceMove([MOVED, { name: 'x', class: 'Geometry.Solids.Box', suppressed: true, bindings: {} }], 'moved.solid', [0.02, 0.02, 0.025], [0, 0, 1], 'mm')?.distance, 0.005);
  const named = { ...MOVED, bindings: { ...MOVED.bindings, distance: 'inputs.lift + 1 mm' } };
  assert.equal(lastFaceMove([named], 'moved.solid', [0.02, 0.02, 0.025], [0, 0, 1], 'mm'), null);
});

test('the drag steps in half millimetres, sticks to a nearby face, and Alt frees it', () => {
  assert.ok(Math.abs(snapFaceDistance(0.00517) - 0.005) < 1e-12);
  assert.equal(snapFaceDistance(0.00537, { free: true }), 0.00537);
  assert.equal(snapFaceDistance(0.0121, { stops: [0.0125, 0.03], reach: 0.001 }), 0.0125);
  assert.ok(Math.abs(snapFaceDistance(0.0121, { stops: [0.03], reach: 0.001 }) - 0.012) < 1e-12);
});
