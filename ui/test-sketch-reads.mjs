// The mark on a sketch that reads another part (gap audit SK-140), what a skeleton gives out (SK-138) and Put on the layout (SK-136).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { broughtFrom, lockItems, partsRead, readMark, shareItems } from './src/sketchReads.js';
import { partWorkItems } from './src/partWork.js';

const MODULES = [
  { name: 'plate', class: 'Asm.Plate', bindings: { w: 'inputs.w' } },
  { name: 'mate', class: 'Geometry.Assembly.MateSolid', bindings: { solid: 'plate.solid' } },
  { name: 'top', class: 'Geometry.Planes.PlaneFromFace', bindings: { solid: 'mate.mated', at: '[Pick(0 mm, 0 mm, 1 mm, "box.top")]' } },
  { name: 's', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'top.plane', entities: '["point arm.x 0 0"]' } },
  { name: 'own', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'xy.plane', marks: '[inputs.corner[0]]' } },
];

test('the parts a sketch reads, through the steps in between; words in quotes are not reads', () => {
  assert.deepEqual(partsRead('s', MODULES), ['plate']);
  assert.match(readMark(MODULES[3], MODULES).title, /^Reads plate: it changes when that does/);
  assert.equal(readMark(MODULES[4], MODULES), null);
  const place = { links: [{ input: 'corner', reads: 'plate' }], pending: [{ input: 'edge', picked: { target: 'frame.rail' } }] };
  assert.deepEqual(broughtFrom(place), { corner: 'plate', edge: 'frame' });
  assert.deepEqual(readMark(MODULES[4], MODULES, broughtFrom(place)).parts, ['plate']);
});

test('lock and unlock', () => {
  const mark = readMark({ ...MODULES[3], bindings: { ...MODULES[3].bindings, held: '["plane 0 0 1 0 0 1 1 0 0"]' } }, MODULES);
  assert.equal(mark.locked, true);
  assert.equal(lockItems(mark)('s')[0].run.command, 'sketch.unlock');
  assert.equal(lockItems(readMark(MODULES[3], MODULES))('s')[0].run.command, 'sketch.lock');
  assert.deepEqual(lockItems(null)('s'), []);
});

test('a skeleton gives out its planes; another file has no such row', () => {
  const skeleton = 'MT S { descriptor { role Part; skeleton true; } outputs { output Plane base source steps.base.plane; } }', plane = { name: 'base', class: 'Geometry.Planes.StandardPlane' };
  assert.deepEqual(shareItems(plane, skeleton)[0].run.params, { name: 'base', off: true });
  assert.deepEqual(shareItems({ ...plane, name: 'side' }, skeleton)[0].run.params, { name: 'side' });
  assert.deepEqual(shareItems(plane, 'MT P { descriptor { role Part; } }'), []);
});

test('a part can be put on the layout; a layout part itself cannot', () => {
  assert.ok(partWorkItems('rod').some(row => row.id === 'onto'));
  assert.ok(!partWorkItems('frame', { layout: true }).some(row => row.id === 'onto'));
  assert.match(readFileSync(new URL('./src/PartWorkPanel.jsx', import.meta.url), 'utf8'), /component\.onto_layout/);
});
