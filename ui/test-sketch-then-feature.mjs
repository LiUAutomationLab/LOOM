// Hands-on HS-08 and HS-09 (2026-12-08): a feature command and a sketch, one after the other.
// Run: node --test test-sketch-then-feature.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { bindingsAfterSketch, finishesSketchFirst, keepOnStart, openAfterSketch, pendingFor, wantsSketch } from './src/sketchThenFeature.js';
import { suggestionsFor } from './src/moduleCommands.js';
import { readSource } from './testSource.mjs';

const baseFlange = { class: 'Geometry.SheetMetal.BaseFlange', inputs: [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'plane', type: 'Plane', required: true },
  { name: 'thickness', type: 'Length', required: false }] };
const extrude = { class: 'Geometry.Solids.Extrude', inputs: [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'plane', type: 'Plane', required: false }] };
const profileRow = baseFlange.inputs[0];
const catalog = [{ class: 'Geometry.Sketches.Sketch', outputs: [{ name: 'profile', type: 'ClosedProfile' }, { name: 'plane', type: 'Plane' }] }];

test('HS-08: an empty profile row on a part with no sketch offers Sketch it now', () => {
  assert.equal(wantsSketch(profileRow, {}, suggestionsFor([], catalog, [])), true);
  // a sketch in the model: the row is filled by clicking it, no button
  assert.equal(wantsSketch(profileRow, {}, suggestionsFor([{ name: 'sketch_1', class: 'Geometry.Sketches.Sketch' }], catalog, [])), false);
  assert.equal(wantsSketch(profileRow, { profile: 'sketch_1.profile' }, []), false);                       // already filled
  assert.equal(wantsSketch({ name: 'plane', type: 'Plane', required: true }, {}, []), false);               // only profile rows
  assert.equal(wantsSketch({ name: 'profile', type: 'ClosedProfile', required: false }, {}, []), false);    // an optional profile is not a step
  // a sketch already used up by another feature does not fill the row
  assert.equal(wantsSketch(profileRow, {}, [{ text: 'sketch_1.profile', type: 'ClosedProfile', consumed: true }]), true);
});

test('HS-08: the panel comes back with the new sketch as its profile, its plane when required, and what was typed', () => {
  assert.deepEqual(bindingsAfterSketch(baseFlange, { thickness: '1.5 mm', rule: '', profile: '' }, 'sketch_1'),
    { thickness: '1.5 mm', profile: 'sketch_1.profile', plane: 'sketch_1.plane' });
  assert.deepEqual(bindingsAfterSketch(extrude, {}, 'sketch_2'), { profile: 'sketch_2.profile' });      // Extrude's plane follows the sketch on its own
  assert.deepEqual(bindingsAfterSketch(baseFlange, { thickness: '3 mm' }, ''), { thickness: '3 mm' });   // no sketch name heard: the panel guesses as usual
  const pending = pendingFor(baseFlange, { thickness: '1.5 mm' }, 'sketch', 1000);
  assert.deepEqual(openAfterSketch(pending, { sketch: 'sketch_1', now: 600000 }), { thickness: '1.5 mm', profile: 'sketch_1.profile', plane: 'sketch_1.plane' });   // however long the drawing took
  assert.equal(openAfterSketch(pending, { cancelled: true, sketch: 'sketch_1', now: 2000 }), null);   // the sketch was thrown away: nothing opens
  assert.equal(keepOnStart(pending, 5000), true);
  assert.equal(keepOnStart(pending, 1000 + 121000), false);   // the plane chooser was left and a sketch started much later: not for this command
});

test('HS-09: a feature command pressed with a sketch open finishes the sketch first and opens after it', () => {
  const command = { label: 'Base flange', class: baseFlange.class, entry: baseFlange };
  assert.equal(finishesSketchFirst(command, true), true);
  assert.equal(finishesSketchFirst(command, false), false);
  assert.equal(finishesSketchFirst({ label: 'Line', sketching: true, action: 'sketch:line' }, true), false);   // a sketch tool works inside the sketch
  assert.equal(finishesSketchFirst({ label: 'Fit', action: 'view:fit' }, true), false);
  const pending = pendingFor(baseFlange, {}, 'finish', 1000);
  assert.deepEqual(openAfterSketch(pending, { sketch: 'sketch_3', now: 3000 }), { profile: 'sketch_3.profile', plane: 'sketch_3.plane' });
  assert.equal(openAfterSketch(pending, { sketch: 'sketch_3', now: 1000 + 16000 }), null);   // the sketch could not finish then; finished by hand later, it opens nothing
  assert.equal(keepOnStart(pending, 999999), true);
});

test('the ribbon and the panel are wired to it', () => {
  const ribbon = readSource(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
  assert.match(ribbon, /if \(finishesSketchFirst\(command, sketchMode\.active\)\) \{/);
  assert.match(ribbon, /detail: \{ command: 'finish' \}/);
  assert.match(ribbon, /openAfterSketch\(waiting, \{ cancelled: cancelled\.current, sketch: finishedSketch\.current \}\)/);
  assert.match(ribbon, /window\.addEventListener\(SKETCH_FOR_FEATURE, onAsk\)/);
  assert.match(ribbon, /detail: \{ command: 'new' \}/);
  const form = readSource(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /inserting && wantsSketch\(row, values, suggestions\) && <button/);
  assert.match(form, />Sketch it now<\/button>/);
  // the sketch editor understands the finish command the ribbon sends
  const editor = readSource(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8');
  assert.match(editor, /if \(name === 'finish'\) finish\(\);/);
  // and the finished sketch names itself, which is how the ribbon learns its name
  const workspace = readSource(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8');
  assert.match(workspace, /if \(finished\) window\.dispatchEvent\(new CustomEvent\('mt-select-feature', \{ detail: \{ name: finished \} \}\)\); const framed = sketchFrame\(sketch\.plane, bounds\); setSketch\(null\);/);
});
