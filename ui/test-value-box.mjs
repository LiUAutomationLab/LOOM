// One value box and one number formatter (design tools audit, 2026-12-08). Pure parts are run; the UI-only parts are checked in the source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { angleNumber, angleShown, angleValue, displayUnit, lengthNumber, lengthValue, parseLength } from './src/format.js';
import { angleLabel, dimensionLabel, dimensionText, evalDimension } from './src/sketch/sketchModel.js';
import { dimensionHints } from './src/sketch/sketchExprHint.js';
import { liveReadout, typedFields } from './src/sketch/sketchTyped.js';
import { arcReadoutText } from './src/sketch/sketchDimKinds.js';
import { sketchChecks } from './src/sketch/sketchChecks.js';
import { nextPairKind, obliquePair, pairMeasure, promptAvoidBoxes, promptSpot } from './src/sketch/sketchInput.js';
import { lengthText } from './src/moduleCommands.js';
import { readSource } from './testSource.mjs';

const source = file => readSource(new URL(file, import.meta.url), 'utf8');
const editor = source('./src/sketch/SketchEditor.jsx'), panels = source('./src/sketch/SketchPanels.jsx'), box = source('./src/ValueBox.jsx');
const view3d = source('./src/ThreeWireframe.jsx'), props = source('./src/sketch/SketchProperties.jsx');
const INCH = { units: 'in', decimals: 3 }, MM2 = { units: 'mm', decimals: 2 };

// Audit X-002 / SK-007 (2026-12-08): one formatter, driven by Document Settings units and precision.
test('X-002: lengths and angles are shown in the document units and decimals', () => {
  assert.equal(lengthValue(0.125821, MM2), '125.82 mm');
  assert.equal(lengthValue(0.125821), '125.821 mm');                 // no settings: the old reading (mm, 3 decimals)
  assert.equal(lengthValue(0.0254 * 4.95312, INCH), '4.953 in');
  assert.equal(lengthNumber(0.12, MM2), '120');                       // trailing zeros dropped, as the sketch always wrote them
  assert.equal(lengthNumber(-0.0000001, MM2), '0');                   // no "-0"
  assert.equal(lengthValue(0.5, { units: 'cm', decimals: 0 }), '50 cm');
  assert.equal(displayUnit({ units: 'furlong' }), 'mm');
  assert.equal(angleValue(30.4567, MM2), '30.46 deg');
  assert.equal(angleShown(30.4567, { decimals: 0 }), '30°');
  assert.equal(angleNumber(12.5, MM2), '12.5');
  assert.equal(lengthText(0.04, 'mm', 2), '40 mm');                   // the feature side's formatter is now the same one
});

test('X-002: a bare number typed in a box is in the document unit; a written unit wins', () => {
  assert.equal(parseLength('5', INCH), 0.127);
  assert.equal(parseLength('12 mm', INCH), 0.012);
  assert.ok(Number.isNaN(parseLength('a + b', INCH)));
  assert.equal(dimensionText('5', 'in'), '5 in');
  assert.equal(dimensionText('w = 10 + 5', 'in'), 'w = 10 in + 5 in');
  assert.equal(dimensionText('45'), '45 mm');                         // the default stays millimetres
  assert.ok(Math.abs(evalDimension(dimensionText('2', 'in')) - 0.0508) < 1e-12);
  assert.equal(dimensionHints('2 + 1', 'Length', [], 'in').shown.value, '= 3 in');      // the box's "= ..." reads a bare number the same way
});

test('SK-007: sketch labels, readouts, chips and Inspect follow the document settings', () => {
  assert.equal(dimensionLabel('125.821 mm', [], MM2), '125.82 mm');
  assert.equal(dimensionLabel('w = 1 in', [], INCH), 'w = 1 in');
  assert.equal(dimensionLabel('125.821 mm'), '125.821 mm');
  assert.equal(angleLabel({ angles: [] }, { value: '30.456' }, [], { decimals: 1 }), '30.5°');
  assert.deepEqual(typedFields('line', {}, { start: { at: [0, 0] } }, INCH).map(f => f.unit), ['in', 'degrees, optional']);
  assert.deepEqual(typedFields('slot', {}, { first: { at: [0, 0] } }, INCH).map(f => f.unit), ['in, between the end centres']);
  assert.equal(liveReadout('circle', {}, { center: { at: [0, 0] } }, [0.0254, 0], INCH), 'R 1 in');
  assert.equal(arcReadoutText({ radius: 0.0254, degrees: null }, INCH), 'R 1 in');
  const open = { items: [{ t: 'point', name: 'A', u: 0.0254, v: 0 }, { t: 'point', name: 'B', u: 0.0508, v: 0 }, { t: 'line', name: 'L', a: 'A', b: 'B' }] };
  const found = sketchChecks(open, {}, { display: INCH }).find(row => row.kind === 'open');
  if (found) assert.match(found.message, / in\b/);
  assert.doesNotMatch(editor, /toFixed\(3\)\)\} mm`/, 'no value box opens with a hard-coded 3-decimal mm text');
  assert.match(editor, /lengthValue\(Number\(item\.value\), unitsFor\(item\)\)/);
  assert.match(props, /label=\{`Length \(\$\{unit\}\)`\}/, 'Properties name the document unit');
  assert.match(view3d, /lengthShown\(metres, \{ units: displayUnit\.current, decimals: displayDecimals\.current, dual:/, 'the 3D pill uses the same formatter (with the dual unit and inch fractions, audit PF-062)');
});

// Audit X-001 / SK-008 (2026-12-08): one value box for the dimension box, the AskBox (Offset ...), the typed values and the 3D handle pill.
test('X-001 / SK-008: one ValueBox component is used by every floating value box', () => {
  assert.match(box, /export function ValueBox\(/);
  assert.match(editor, /\{prompt && <DimPromptBox /, 'the dimension, fillet, pattern and angle box');
  assert.match(source('./src/sketch/DimPromptBox.jsx'), /return <ValueBox formRef=\{promptForm\}/);      // the box moved out of the editor (audit SK-046)
  assert.match(source('./src/sketch/TypedHud.jsx'), /<ValueBox className="sk-typed"/, 'the typed values while drawing');      // moved out of the editor (audit SK-046)
  assert.match(panels, /return <ValueBox className="sk-ask"/, 'the Offset and other tool boxes');
  assert.match(view3d, /<ValueBox compact className=/, 'the 3D handle pill');
  assert.doesNotMatch(panels, /sk-ask-buttons/, 'the OK / Cancel pills are gone: the box header has them');
  assert.doesNotMatch(editor + source('./src/sketch/DimPromptBox.jsx'), /<form className="sk-prompt/, 'no box of its own left in the sketch editor');
});

// Audit SK-005 (2026-12-08): ✓ and ✗ in the header; a click on the drawing accepts.
test('SK-005: the box has accept and cancel buttons, and a click on the canvas accepts', () => {
  assert.match(box, /type="submit" className="vb-ok" aria-label=\{acceptLabel\}/);
  assert.match(box, /className="vb-cancel" aria-label="Cancel"/);
  assert.match(box, /event\.key === 'Escape'[^\n]*onCancel\?\.\(\)/);
  assert.match(source('./src/sketch/sketchPointer.js'), /if \(event\.button === 0 && prompt && !prompt\.pick\) \{ submitPrompt\(\); return; \}/);      // moved out of the editor (audit SK-046)
  // it runs after the pattern box's own pick, which must still take the click
  const pointer = source('./src/sketch/sketchPointer.js');      // the pointer handlers moved out of the editor (audit SK-046)
  assert.ok(pointer.indexOf('prompt?.pattern && prompt.pick') >= 0 && pointer.indexOf('prompt?.pattern && prompt.pick') < pointer.indexOf('prompt && !prompt.pick) { submitPrompt()'));
});

// Audit SK-004 (2026-12-08): the kind choice only for an oblique pair, as icons, Space cycles, arrow keys move along it.
test('SK-004: Horizontal / Vertical / Aligned only where it means something', () => {
  assert.equal(obliquePair([0, 0], [0.02, 0]), false);         // a level pair: only the horizontal answer
  assert.equal(obliquePair([0, 0], [0, 0.02]), false);
  assert.equal(obliquePair([0, 0], [0.03, 0.04]), true);
  assert.equal(nextPairKind('dx'), 'dy');
  assert.equal(nextPairKind('distance'), 'dx');
  assert.equal(pairMeasure([0, 0], [0.03, 0.04], 'distance'), 0.05);
  assert.equal(pairMeasure([0, 0], [0.03, 0.04], 'dy'), 0.04);
  assert.match(source('./src/sketch/DimPromptBox.jsx'), /\{kindChoice && <KindSwitch /);      // the box moved out of the editor (audit SK-046)
  assert.match(editor, /obliquePair\(pairAt\(prompt\.a\), pairAt\(prompt\.b\)\)/);
  assert.match(editor, /event\.key === ' ' && kindChoice && whole/, 'Space over the whole value switches the kind');
  assert.match(source('./src/sketch/DimPromptBox.jsx'), /ArrowRight[^\n]*step\(event, 1\)/, 'the arrow keys move along the switch');      // the box moved out of the editor (audit SK-046)
  assert.doesNotMatch(editor + source('./src/sketch/DimPromptBox.jsx'), /\['distance', 'Aligned'\]\]\.map\(\(\[id, label\]\) => <button/, 'no three text tabs');
});

// Audit SK-006 (2026-12-08): the box keeps clear of a level line and of its own value, and is placed by its measured size.
test('SK-006: a level line is a band the box keeps off, and the value placed counts', () => {
  const view = { w: 1200, h: 800 }, size = { w: 220, h: 130 };
  const line = [[100, 300], [500, 300]], click = [300, 300];        // a value put on the line itself
  const avoid = promptAvoidBoxes(line, { x: click[0], y: click[1], text: '125.82 mm' });
  assert.equal(avoid.length, 2);
  assert.ok(avoid[0].y1 - avoid[0].y0 >= 28, 'the line has height to keep clear of');
  const [left, top] = promptSpot(click, view, avoid, size);
  const overlaps = r => Math.min(left + size.w, r.x1) > Math.max(left, r.x0) && Math.min(top + size.h, r.y1) > Math.max(top, r.y0);
  assert.ok(!overlaps(avoid[0]), `the box (${left}, ${top}) is clear of the line`);
  assert.ok(!overlaps(avoid[1]), 'and of the value');
  assert.equal(promptAvoidBoxes([], null), null);
  assert.deepEqual(promptSpot([300, 200], view, { x0: 100, y0: 100, x1: 200, y1: 150 }, { w: 232, h: 240 }), [310, 210]);   // one box: as before
  assert.match(editor, /promptSize\?\.key === promptKey \? promptSize : undefined/, 'the real size of the box is used');
});
