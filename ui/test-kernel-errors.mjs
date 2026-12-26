// Audit PF-012 (2026-12-08): kernel error wording reaches the user as a cause and a fix, the kernel's own text under Details.
// Run: node test-kernel-errors.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync, readdirSync } from 'node:fs';
import { explainError, errorLine, messagesLine } from './src/kernelErrors.js';
import { readSource } from './testSource.mjs';

const KERNEL = new URL('../mtstudio/kernel/', import.meta.url);
const kernelText = readdirSync(KERNEL, { recursive: true }).filter(name => String(name).endsWith('.py')).map(name => readSource(new URL(String(name).replace(/\\/g, '/'), KERNEL), 'utf8')).join('\n');

// Real messages raised in mtstudio/kernel (the fixed part of each, before any {value} is filled in)
const SAMPLES = [
  'Open CASCADE extrusion has an open shell',
  'Closed polygon requires 3..128 ordered vertices, without repeating the first',
  'Extrusion requires a nonzero distance',
  'Closed polygon is invalid, self-intersecting or degenerate',
  'Open CASCADE extrusion has no triangulation',
  'Cylinder requires a finite positive radius',
  'Sweep path requires at least two distinct consecutive points',
  'Open CASCADE loft construction failed',
  'Open CASCADE could not fillet the edges at that corner with that radius',
  'Open CASCADE could not split the solid',
  'Open CASCADE could not intersect the planes',
  'Open CASCADE could not thicken the face',
  'STEP translation failed',
  'Torus requires minorRadius smaller than majorRadius',
];

test('every sample is a message the kernel really raises', () => {
  for (const sample of SAMPLES) assert.ok(kernelText.includes(sample), `not in mtstudio/kernel: ${sample}`);
});

test('each kernel message gets a plain cause and fix, and keeps the raw text', () => {
  for (const sample of SAMPLES) {
    const explained = explainError(`make_output.extrude1: ${sample}`);
    assert.ok(explained, `no explanation for: ${sample}`);
    assert.doesNotMatch(`${explained.cause} ${explained.fix}`, /Open CASCADE|vertices|triangulation|tessellation|shell/i, sample);
    assert.match(explained.raw, new RegExp(sample.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  }
  assert.match(explainError('Open CASCADE extrusion has an open shell').cause, /closed solid/);
  assert.match(explainError('Closed polygon requires 3..128 ordered vertices, without repeating the first').cause, /3 and 128 corners/);
});

test('a message that is plain already is left as it is', () => {
  assert.equal(explainError('The wall is too thick for this profile: the inside disappears. Use a thinner wall.'), null);
  assert.equal(explainError(''), null);
});

test('an unlisted kernel message loses the kernel name and keeps its own advice', () => {
  const line = explainError('Open CASCADE could not build the evolved sweep: try a smaller height or a simpler outline');
  assert.equal(line.cause, 'Could not build the evolved sweep.');
  assert.equal(line.fix, 'Try a smaller height or a simpler outline.');
  assert.match(explainError('Fillet failed in Open CASCADE').cause, /could not be built/);
});

test('a failed live preview says so and that the view keeps the last good one', () => {
  const line = errorLine('Preview failed: Open CASCADE extrusion has an open shell (the 3D view still shows the last preview that worked)');
  assert.match(line.text, /^Preview failed\. The profile does not make a closed solid/);
  assert.match(line.text, /still shows the last preview that worked\.$/);
  assert.match(line.raw, /^Preview failed: Open CASCADE/);
});

test('the feature panel and the Problems list show errors through it', () => {
  const form = readSource(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /<KernelError className="three-group-error module-action-error" role="alert" text=\{error\} \/>/);
  assert.match(form, /<KernelError [^>]*module-preview-error[^>]*text=\{previewError\} \/>/);
  const problems = readSource(new URL('./src/ProblemsPanel.jsx', import.meta.url), 'utf8');
  assert.match(problems, /errorLine\(item\.message\)/);
  const view = readSource(new URL('./src/KernelError.jsx', import.meta.url), 'utf8');
  assert.match(view, /<summary>Details<\/summary>/);
});

// Round 3 PF-012 (2026-12-09): the 3D view's message strip (the build's warnings joined with "; ") is in plain words too, each warning on its own.
test('the 3D message strip explains each joined warning and keeps plain ones', () => {
  const line = messagesLine('extrude_1: Open CASCADE extrusion has an open shell; 2 picks were found again after the change');
  assert.match(line.text, /^The profile does not make a closed solid/);
  assert.match(line.text, /2 picks were found again after the change$/);
  assert.equal(line.raw, 'extrude_1: Open CASCADE extrusion has an open shell; 2 picks were found again after the change');
  assert.equal(messagesLine('Nothing to show yet'), null, 'plain text stays as it is');
  assert.equal(messagesLine(''), null);
  const three = readSource(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(three, /<KernelError className="three-message" joined text=\{untold\} \/>/);
  assert.match(three, /<KernelError as="span" joined text=\{untold\} \/>/);
});

test('a fillet that does not meet names its part first and keeps the step and the places for Details', () => {
  const raw = 'f2024: Fillet in ArmrestPadRight: the rounded edges do not meet at 14 corners (up to 0.63 mm apart). Make the outline smooth there: tangent pieces, arcs or one closed spline. Near (238.3, 73.49, 719), (311.7, 74.12, 719) mm and 12 more';
  const line = errorLine(raw);
  assert.equal(line.text, 'ArmrestPadRight: the rounded edges do not meet at 14 corners (up to 0.63 mm apart). Make the outline smooth there: tangent pieces, arcs or one closed spline.');
  assert.equal(line.raw, raw);
});
