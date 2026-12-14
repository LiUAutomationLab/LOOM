// P14 pick inputs: what a click in the 3D view names for the new fields (edges for edgeAt and pathAt, faces for upToAt, anything with no
// corner snap for axisAt / aboutAt / bends / along), and that the old fields keep their rules.
import assert from 'node:assert/strict';
import { pickKeepsDirection, pickOnlyFor, pickSnapFor } from './src/moduleCommands.js';

assert.equal(pickOnlyFor('Geometry.Hardware.HoleWizard', 'edgeAt'), 'edge');
assert.equal(pickOnlyFor('Geometry.Solids.Sweep', 'pathAt'), 'edge');
assert.equal(pickOnlyFor('Geometry.Hardware.ThreadOnFace', 'upToAt'), 'face');
for (const port of ['axisAt', 'aboutAt', 'bends', 'along']) {
  assert.equal(pickOnlyFor('Geometry.Solids.RevolveProfile', port), null, port);
  assert.equal(pickSnapFor('Geometry.Solids.RevolveProfile', port), null, port);
  assert.ok(pickKeepsDirection('Geometry.Solids.RevolveProfile', port), port);
}
assert.equal(pickSnapFor('Geometry.Solids.RevolveProfile', 'upTo'), 'vertex', 'up to a vertex snaps to corners');
assert.equal(pickOnlyFor('Geometry.Hardware.HoleWizard', 'at'), 'face');
assert.equal(pickSnapFor('Geometry.Solids.Box', 'corner'), 'vertex');
console.log('p14 picks: ok');
