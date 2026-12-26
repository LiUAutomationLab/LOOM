// Audit PF-007 (2026-12-08): a radius box per picked edge, in the panel and beside the edge in the 3D view, and Multiple radius as a tick of the
// Fillet panel (FilletEdges <-> FilletMultiRadius; the classes are unchanged). Run: node test-multi-radius.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { carryRadius, edgeCallouts, edgeRadiusRows, fitRadii, listItems, perEdgeRow, radiusToggleFor, setEdgeRadius } from './src/multiRadius.js';
import { readSource } from './testSource.mjs';

const pick = (x, y, z) => `Pick(${x}, ${y}, ${z}, 1, 0, 0)`;
const AT3 = `[${pick(0.01, 0, 0)}, ${pick(0, 0.02, 0)}, ${pick(0, 0, 0.03)}]`, AT2 = `[${pick(0.01, 0, 0)}, ${pick(0, 0.02, 0)}]`;

test('the tick switches between one radius and a radius per edge, carrying the radius across', () => {
  assert.deepEqual(radiusToggleFor('Geometry.Operations.FilletEdges'), { label: 'Multiple radius', on: false, other: 'Geometry.Operations.FilletMultiRadius' });
  assert.equal(radiusToggleFor('Geometry.Operations.FilletMultiRadius').on, true);
  assert.equal(radiusToggleFor('Geometry.Operations.ChamferEdges'), null);
  assert.equal(carryRadius('Geometry.Operations.FilletEdges', { radius: '3 mm', at: AT2 }).radii, '[3 mm]');
  assert.equal(carryRadius('Geometry.Operations.FilletMultiRadius', { radii: '[4 mm, 2 mm]' }).radius, '4 mm');
  assert.ok(perEdgeRow('Geometry.Operations.FilletMultiRadius', 'radii'));
  assert.ok(!perEdgeRow('Geometry.Operations.FilletEdges', 'radius'));
});

test('each picked edge shows the radius that applies to it', () => {
  assert.deepEqual(listItems('[5 mm, 3 mm]'), ['5 mm', '3 mm']);
  assert.equal(listItems('sizes.radii'), null);
  assert.deepEqual(edgeRadiusRows(AT3, '[2 mm]').map(row => row.shown), ['2 mm', '2 mm', '2 mm']);    // one radius for every edge
  assert.deepEqual(edgeRadiusRows(AT2, '', '5 mm').map(row => row.shown), ['5 mm', '5 mm']);          // the class default
  assert.deepEqual(edgeRadiusRows(AT2, '[1 mm, 4 mm]').map(row => row.shown), ['1 mm', '4 mm']);
});

test('a box changed writes one radius per edge, so the kernel rule (one per point, or one for all) holds', () => {
  assert.equal(setEdgeRadius(AT3, '[2 mm]', 1, '4 mm'), '[2 mm, 4 mm, 2 mm]');
  assert.equal(setEdgeRadius(AT3, '', 2, '1 mm', '5 mm'), '[5 mm, 5 mm, 1 mm]');
  assert.equal(setEdgeRadius(AT3, '[2 mm, 4 mm, 2 mm]', 1, '2 mm'), '[2 mm]');    // all the same again: written once
  assert.equal(setEdgeRadius(AT2, '[2 mm]', 5, '9 mm'), '[2 mm]');               // no such edge
});

test('a pick taken out drops its radius', () => {
  assert.equal(fitRadii(AT2, '[1 mm, 2 mm, 3 mm]'), '[1 mm, 2 mm]');
  assert.equal(fitRadii(AT3, '[1 mm, 2 mm]'), '[1 mm, 2 mm, 1 mm]');
  assert.equal(fitRadii('', '[1 mm, 2 mm]'), '[1 mm]');
  assert.equal(fitRadii(AT3, '[1 mm]'), '[1 mm]');
});

test('the 3D view gets a callout per picked edge, at the pick, with its radius', () => {
  const callouts = edgeCallouts(AT2, '[1 mm, 4 mm]');
  assert.deepEqual(callouts.map(item => [item.index, item.label, item.value]), [[0, 'Edge 1', '1 mm'], [1, 'Edge 2', '4 mm']]);
  assert.deepEqual(callouts[1].at.map(value => Number(value.toFixed(3))), [0, 0.02, 0]);
  assert.deepEqual(edgeCallouts('', '[1 mm]'), []);
});

test('the panel draws the boxes and the tick, and the 3D view draws and answers the callouts', () => {
  const form = readSource(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /return <EdgeRadii at=\{values\.at\} radii=\{values\[row\.name\]\}/);
  assert.match(form, /new CustomEvent\('mt-pick-callouts'/);
  assert.match(form, /const isStep = row => perEdgeRow\(module\.class, row\.name\) \|\| isPrimary\(row\)/);
  assert.match(form, /addEventListener\('mt-pick-callout-value'/);
  assert.match(form, /aria-label="Multiple radius" checked=\{radiusToggleFor\(module\.class\)\.on\}/);
  const view = readSource(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /window\.addEventListener\('mt-pick-callouts', onCallouts\)/);
  assert.match(view, /new CustomEvent\('mt-pick-callout-value'/);
  assert.match(view, /drawCallouts\(\); \};/);      // follows the camera every frame
});
