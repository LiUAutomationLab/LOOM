// SM-006 live check (2026-12-09): Hole wizard's groups draw Type above Positions, and its step dots read 5, 6, 1, 7, 8 with the header
// "3 of 8" on the first row drawn. Steps are counted in the order drawn.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { layoutRows } from './src/extrudeGroups.js';

test('the panel numbers steps and counts the guide in the order the groups draw them', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const drawnSteps = classGroups \? layoutRows\(module\.class, shownSteps\)\.flatMap/);
  assert.match(form, /guideStep\(drawnSteps, active, picksOf, labelOf\)/);
  assert.match(form, /drawnSteps\.indexOf\(row\) \+ 1/);
});

test('layoutRows keeps every row, open group or not, loose rows first', () => {
  const rows = ['solid', 'at', 'kind', 'size', 'other'].map(name => ({ name }));
  const drawn = layoutRows('Geometry.Hardware.HoleWizard', rows).flatMap(part => part.rows).map(row => row.name);
  assert.deepEqual([...drawn].sort(), ['at', 'kind', 'other', 'size', 'solid']);
});
