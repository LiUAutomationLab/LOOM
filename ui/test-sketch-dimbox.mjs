// The sketch dimension value box and dimensions, design tools audit batch 7 (2026-12-08): rows SK-021..028, SK-053, 054, 056, 057, 058, 060,
// 061, 062. The pure parts (sketchDimBox.js, sketchDimDraw.js, sketchTyped.js, sketchModel.js) are run; what only the UI shows is checked in the source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  DIM_WORDS, FLIP_KINDS, dimBoxKeys, dimBoxTitle, dimensionReference, dragPlaced, editedPair, freshDimName, insertAtCaret, isAngleBox, lineAngleDegrees,
  lockPlacing, lockablePlacing, movedRuns, nameProblem, previewModel, rekind, setDimFlag, settleBox, showAllDims, sketchParameters, splitName, toDriven, toDriving, withName, hiddenDims,
} from './src/sketch/sketchDimBox.js';
import { addDimension, addDriven, addEdge, addPoint, emptySketch, evalDimension, readSketch, writeSketch, setAngle } from './src/sketch/sketchModel.js';
import { markMenuItems } from './src/sketch/sketchDimKinds.js';
import { bracketDimension, gapDimension } from './src/sketch/sketchDimDraw.js';
import { liveReadout, stepFor, stepText, typedFields, wheelStep } from './src/sketch/sketchTyped.js';
import { typedTarget } from './src/sketch/sketchTypedPreview.js';
import { BY_ID } from './src/settings.js';

const source = file => readFileSync(new URL(file, import.meta.url), 'utf8');
const editor = source('./src/sketch/SketchEditor.jsx'), dimBox = source('./src/sketch/DimPromptBox.jsx'), box = source('./src/sketch/DimensionBox.jsx'), valueBox = source('./src/ValueBox.jsx');
const css = source('./src/sketch/dimensionBox.css') + source('./src/valueBox.css'), props = source('./src/sketch/SketchProperties.jsx');
const mm = metres => `${Number((metres * 1000).toFixed(3))} mm`;

// a line L from p (0, 0) to q (40, 30) mm, with its aligned length dimension #0 = 50 mm
function slanted() {
  let m = emptySketch(), p, q, l;
  [m, p] = addPoint(m, 0, 0); [m, q] = addPoint(m, 0.04, 0.03); [m, l] = addEdge(m, 'line', { a: p, b: q });
  m = addDimension(m, { kind: 'distance', a: p, b: q }, '50 mm');
  return { m, p, q, l, dim: m.items.length - 1 };
}

test('SK-021: the live preview solves the model Enter would make', () => {
  const { m, p, q, l } = slanted();
  const edited = previewModel(m, { index: 0, kind: 'distance', text: '60' }, [], 'mm');
  assert.equal(edited.dims[0], '60 mm');                                                      // the value typed, in the box's unit
  const across = previewModel(m, { a: q, b: p, kind: 'dx', text: '25' }, [], 'mm');          // written so the value is positive: p is left of q
  assert.deepEqual(across.items.at(-1), { t: 'dim', kind: 'dx', a: p, b: q, value: '#1' });
  assert.equal(previewModel(m, { index: 0, kind: 'distance', text: 'nonsense *' }), null, 'nothing that does not read');
  assert.equal(previewModel(m, { index: 0, driven: true, text: '60' }), null, 'a driven value moves nothing');
  const angled = previewModel(m, { angleLine: l, text: '30 deg' }, []);
  assert.equal(writeSketch(angled).at(-1), `dim angle ${l} 30`);
  assert.deepEqual(movedRuns({ a: [[0, 0], [1, 0]], b: [[0, 0], [0, 1]] }, { a: [[0, 0], [1, 0]], b: [[0, 0], [0, 2]] }), [[[0, 0], [0, 2]]]);
  assert.match(box, /setTimeout\(async \(\) => \{[\s\S]*\/api\/sketch\/solve[\s\S]*\}, 150\)/, 'debounced 150 ms, solved by the server');
  assert.match(editor, /dimPreview\.ghost\.map\([^\n]*className="sk-preview sk-dim-preview"/, 'drawn ghosted');
});

test('SK-022: Driven is a toggle in the box header, in create and in edit; a driven value is greyed', () => {
  const { m, dim } = slanted();
  const driven = toDriven(m, dim);
  assert.equal(writeSketch(driven).at(-1), `ref distance ${m.items[dim].a} ${m.items[dim].b}`);
  assert.equal(settleBox(m, { index: 0, driven: true, kind: 'distance', text: '50 mm' }).model.items.at(-1).driven, true, 'Enter in the edit box makes it driven');
  const back = settleBox(driven, { drivenEdit: driven.items.length - 1, driven: false, kind: 'distance', text: '55' }, [], 'mm').model;
  assert.equal(back.dims.at(-1), '55 mm', 'a driven one opened and switched off is driving with the value typed');
  assert.ok(settleBox(driven, { drivenEdit: driven.items.length - 1, driven: false, kind: 'distance', text: 'what' }).problem);
  assert.match(box, /className=\{`dim-driven\$\{driven \? ' on' : ''\}`\} aria-pressed=\{driven\}/);
  assert.match(dimBox, /readOnly=\{Boolean\(prompt\.driven && !prompt\.pattern && !prompt\.fillet\)\}/);
  assert.doesNotMatch(editor + dimBox, /> Reference only<\/label>/, 'the passive corner tick box is gone');
  assert.match(css, /\.sk-step-field\.read-only input \{[^}]*color: var\(--sc-dim\)/);
  assert.match(editor, /else if \(item\.driven\) \{[^\n]*setPrompt\(\{ drivenEdit:/, 'a double-click opens a driven one too');
});

test('SK-023: 24 px step buttons, the Preferences step shown, the wheel steps a focused field', () => {
  assert.equal(stepFor({}, 0.5), 0.5); assert.equal(stepFor({ shiftKey: true }, 0.5), 5); assert.equal(stepFor({ altKey: true }, 2), 0.2); assert.equal(stepFor({}), 1);
  assert.equal(wheelStep({ deltaY: -100 }, '45 mm', 1), '46 mm');
  assert.equal(wheelStep({ deltaY: 100, shiftKey: true }, '45 mm', 1), '35 mm');
  assert.equal(wheelStep({ deltaY: -100 }, '45 mm', 1, false), null, 'a field not being typed in leaves the wheel to the drawing');
  assert.equal(BY_ID.get('design.stepSize').default, 1);
  assert.match(css, /\.value-box:not\(\.compact\) \.sk-step button \{[^}]*width: 24px; height: 24px/);
  assert.match(valueBox, /className="vb-step-size"[^>]*>±\{/);
  assert.match(valueBox, /addEventListener\('wheel', element\.wheelStep, \{ passive: false \}\)/);
  assert.equal(stepText('45 mm', 1, stepFor({}, 0.25)), '45.25 mm');
});

test('SK-024: the header says what is measured, and a name field names the value', () => {
  const { m, p, q, l } = slanted();
  assert.equal(dimBoxTitle(m, { a: p, b: q, line: l, kind: 'distance' }), `Length · ${l}`);
  assert.equal(dimBoxTitle(m, { a: p, b: q, line: l, kind: 'dx' }), `Horizontal · ${l}`);
  assert.equal(dimBoxTitle(m, { index: 0, kind: 'distance' }), `Length · ${l}`, 'the edit box too');
  assert.equal(dimBoxTitle(m, { pattern: true }), null);
  assert.deepEqual(splitName('w = 20 mm'), { name: 'w', body: '20 mm' });
  assert.equal(withName('20 mm', 'D1'), 'D1 := 20 mm', 'the name of the size in the sketch'); assert.equal(withName('w = 20 mm', 'D1'), 'D1 = 20 mm', 'a typed model parameter stays one'); assert.equal(withName('w = 20 mm', ''), '20 mm'); assert.equal(withName('20', '2x'), null);
  const named = { ...m, dims: ['D1 = 50 mm'] };
  assert.equal(freshDimName(named, [{ name: 'D2' }]), 'D3');
  const params = sketchParameters([], named);
  assert.deepEqual(params, [{ name: 'D1', type: 'Length', default: '50 mm' }]);
  assert.equal(evalDimension('inputs.D1 / 2', params), 0.025, 'a name made in this sketch reads in its other dimensions');
  assert.ok(nameProblem(named, { a: p, b: q, nameDraft: 'D1', text: 'D1 = 3' }, []), 'a name in use is refused');
  assert.equal(nameProblem(named, { index: 0, nameDraft: 'D1', text: 'D1 = 3' }, []), null, 'its own name is fine');
  assert.ok(nameProblem(m, { nameDraft: 'two words' }, []));
  assert.match(editor, /<title>\{dimHover\(item, number, label\)\}<\/title>/, 'shown on hover');
});

test('SK-025: a dimension clicked while a box is open puts its name at the caret', () => {
  const { m, dim } = slanted();
  const done = dimensionReference(m, dim, [], false);
  assert.equal(done.reference, 'D1'); assert.equal(done.model.dims[0], 'D1 := 50 mm'); assert.equal(done.named, 'D1');
  assert.equal(dimensionReference(done.model, dim, [], false).reference, 'D1', 'named once');
  assert.equal(evalDimension('D1 / 2', sketchParameters([], done.model)), 0.025, 'and it reads in another size');
  assert.ok(dimensionReference(m, dim, [], true).problem, 'a length is not put in an angle box');
  assert.ok(dimensionReference(toDriven(m, dim), m.items.length - 1).problem, 'a driven one has no value');
  assert.deepEqual(insertAtCaret('2 * ', 4, 4, 'inputs.D1'), { text: '2 * inputs.D1', caret: 13 });
  assert.deepEqual(insertAtCaret('45 mm', 0, 5, 'inputs.D1'), { text: 'inputs.D1', caret: 9 }, 'a selected value is replaced');
  assert.match(editor, /takeDimension\(model\.items\.indexOf\(item\)\); return; \}      \/\/ SK-025/);
});

test('SK-026: Tab goes between the value and the name; Enter accepts from a focused button', () => {
  const focused = []; const field = name => ({ name, focus: () => focused.push(name), select() {} });
  const value = field('value'), name = field('name');
  let prevented = 0; const key = (k, target, extra = {}) => ({ key: k, target, preventDefault: () => { prevented += 1; }, stopPropagation() {}, ...extra });
  assert.equal(dimBoxKeys(key('Tab', value), { value, name }), true); assert.deepEqual(focused, ['name']);
  dimBoxKeys(key('Tab', name, { shiftKey: true }), { value, name }); assert.deepEqual(focused, ['name', 'value']);
  dimBoxKeys(key('Tab', value), { value, name: null }); assert.deepEqual(focused, ['name', 'value'], 'with no name field Tab stays on the value');
  let submitted = 0; const button = { tagName: 'BUTTON', type: 'button', classList: { contains: () => false }, form: { requestSubmit: () => { submitted += 1; } } };
  assert.equal(dimBoxKeys(key('Enter', button), { value, name }), true); assert.equal(submitted, 1);
  const cancel = { ...button, classList: { contains: cls => cls === 'vb-cancel' } };
  assert.equal(dimBoxKeys(key('Enter', cancel), { value, name }), false, 'Enter on ✗ still cancels');
  assert.match(dimBox, /onBoxKeyDown=\{prompt\.pattern \? undefined : event => dimBoxKeys\(event, \{ value: promptBox\.current, name: promptName\.current \}\)\}/);
  assert.match(editor, /event\.key === ' ' && kindChoice && whole/, 'Space over the whole value switches the kind');
});

test('SK-027: the edit box switches kind; dragging the value across switches H, V, aligned', () => {
  const { m, p, q, dim } = slanted();
  assert.deepEqual(editedPair(m, { index: 0 }), { a: p, b: q, kind: 'distance' });
  const turned = rekind(m, dim, 'dy');
  assert.equal(turned.items[dim].kind, 'dy');
  assert.equal(settleBox(m, { index: 0, text: '50 mm' }), null, 'a plain edit goes the editor\'s own way (it rekinds there)');
  assert.match(source('./src/sketch/sketchSubmitPrompt.js'), /rekind\(held, at, prompt\.kind\)/);      // moved out of the editor (audit SK-046)
  assert.match(editor, /const editPair = prompt && \(prompt\.index !== undefined \|\| prompt\.drivenEdit !== undefined\) \? editedPair/);
  // dragged to beside the points (x past both, y between): vertical, measured again; to above them (x between): horizontal
  const side = dragPlaced(m, dim, [0.05, 0], mm);
  assert.equal(side.items[dim].kind, 'dy'); assert.equal(side.dims[0], '30 mm');
  assert.equal(dragPlaced(m, dim, [0.05, 0], mm, false).items[dim].kind, 'distance', 'without Shift the kind stays (DM-087)');
  const above = dragPlaced(m, dim, [0, 0.04], mm);
  assert.equal(above.items[dim].kind, 'dx'); assert.equal(above.dims[0], '40 mm');
  const held = dragPlaced({ ...m, dims: ['inputs.len'] }, dim, [0.05, 0], mm);
  assert.equal(held.items[dim].kind, 'distance', 'a value held by a parameter keeps its kind');
  assert.deepEqual(held.items[dim].at, [0.05, 0]);
  assert.match(source('./src/sketch/sketchPointer.js'), /turn = event\.shiftKey; setModel\(old => dragPlaced\(old, row\.index, at, shownLength, turn\)\)/);      // moved out of the editor (audit SK-046)
});

test('SK-028: plain text with a halo, sized in Preferences, driven grey in brackets', () => {
  assert.match(css, /\.sk-dim > g > rect \{ fill: transparent; stroke: none; \}/);
  assert.match(css, /\.sk-dim > g > text \{[^}]*font-family: system-ui[^}]*paint-order: stroke; stroke: var\(--sc-panel\)/);
  assert.match(css, /\.sk-dim\.driven > g > text \{ fill: var\(--sc-dim\)/);
  assert.equal(BY_ID.get('sketch.dimTextSize').default, 'normal');
  assert.match(editor, /<text x=\{width \/ 2\} y=\{14 \* dimScale\} style=\{\{ fontSize: dimSize \}\}>/);
});

test('SK-053: suggestions open as a list over the box, not a row that grows it', () => {
  assert.match(box, /<ul className="dim-hint-list" role="listbox"/);
  assert.match(css, /\.dim-hint-anchor \{ position: relative; display: block; height: 0;/);
  assert.match(css, /\.dim-hint-list \{ position: absolute;/);
  assert.doesNotMatch(editor, /className="mf-suggest" role="group" aria-label="Dimension suggestions"/);
});

test('SK-054: one glossary of short words', () => {
  assert.equal(DIM_WORDS.distance, 'Aligned'); assert.equal(DIM_WORDS.doubled, 'Doubled (Ø across axis)'); assert.equal(DIM_WORDS.flip, 'Flip');
  assert.match(dimBox, /\{DIM_WORDS\.doubled\}<\/label>/);
  assert.equal((dimBox.match(/\{DIM_WORDS\.flip\}<\/button>/g) || []).length, 2, 'both Other side buttons say Flip');
  assert.doesNotMatch(editor + dimBox, />Other side</);
  assert.match(props, /label=\{`\$\{DIM_WORDS\.distance\} \(\$\{unit\}\)`\}/, 'Properties says Aligned too');
});

test('SK-056: a right-click while placing holds the kind', () => {
  const { m, p, q } = slanted();
  assert.equal(lockablePlacing({ a: p, b: q }), true); assert.equal(lockablePlacing({ edge: 'c1' }), false); assert.equal(lockablePlacing({ a: p, b: q, toLine: 'l' }), false);
  const held = lockPlacing(m, { a: p, b: q, line: 'l' }, [0.02, 0.06]);
  assert.deepEqual(held, { a: p, b: q, line: 'l', kind: 'dx', locked: true });
  assert.deepEqual(lockPlacing(m, held, [0, 0]), { a: p, b: q, line: 'l' }, 'a second right-click lets it go');
  assert.match(source('./src/sketch/sketchPointer.js'), /if \(tool === 'dimension' && lockablePlacing\(draft\?\.placing\)\) \{[^\n]*lockPlacing\(/);      // moved out of the editor (audit SK-046)
  assert.match(source('./src/sketch/SketchStatusBar.jsx'), /className="sk-lock-badge"/);      // the badge moved out of the editor (audit SK-046)
});

test('SK-057: the line box measures the angle to the horizontal', () => {
  const { m, l } = slanted();
  assert.ok(Math.abs(lineAngleDegrees(m, l) - 36.8699) < 1e-3);
  const done = settleBox(m, { angleLine: l, text: '30 deg' }, []);
  assert.equal(writeSketch(done.model).at(-1), `dim angle ${l} 30`);
  assert.equal(writeSketch(settleBox(m, { angleLine: l, driven: true, text: '' }).model).at(-1), `ref angle ${l}`);
  assert.ok(settleBox(m, { angleLine: l, text: 'thirty' }).problem);
  assert.equal(isAngleBox(m, { angleLine: l }), true);
  assert.match(box, /export function LineMeasureSwitch/);
  assert.match(dimBox, /<LineMeasureSwitch model=\{model\} prompt=\{prompt\}/);
});

test('SK-058: a flipped dimension turns its arrowheads; written `at DU DV flip`', () => {
  const inside = bracketDimension([0, 0], [100, 0], [0, -20], [100, -20]);
  const flipped = bracketDimension([0, 0], [100, 0], [0, -20], [100, -20], true);
  assert.equal(inside.inside, true); assert.equal(flipped.inside, false);
  assert.notEqual(gapDimension([0, 0], [0, 80], true).line, gapDimension([0, 0], [0, 80]).line);
  const read = readSketch(['point p 0 0', 'point q 40mm 0', 'dim dx p q #0 at 0mm 6mm flip'], ['40 mm']);
  assert.equal(read.items[2].flip, true);
  assert.deepEqual(writeSketch(read).at(-1), 'dim dx p q #0 at 0mm 6mm flip');
  const { m, dim } = slanted();
  assert.equal(setDimFlag(m, dim, 'flip', true), m, 'no place yet: nothing to write it after');
  assert.match(writeSketch(setDimFlag(m, dim, 'flip', true, [0, 0.01])).at(-1), / at 0mm 10mm flip$/);
  assert.ok(FLIP_KINDS.includes('dx') && !FLIP_KINDS.includes('radius'));
  assert.match(editor, /onPointerDown=\{ghostMark \? undefined : event => flipFromArrow\(event, item\)\}/);
});

test('SK-060: one dimension hidden from its menu, and shown again', () => {
  const { m, dim } = slanted();
  const hidden = setDimFlag(m, dim, 'hidden', true, [0, 0.01]);
  assert.match(writeSketch(hidden).at(-1), / at 0mm 10mm hidden$/);
  assert.deepEqual(hiddenDims(hidden), [dim]);
  assert.equal(readSketch(writeSketch(hidden), hidden.dims).items[dim].hidden, true, 'read back');
  assert.deepEqual(hiddenDims(showAllDims(hidden)), []);
  const names = markMenuItems(hidden, dim).map(item => item.label);
  assert.ok(names.includes('Hide this dimension') && names.includes('Show hidden dimensions (1)') && names.includes('Hide all dimension values'));
  assert.match(editor, /dimsOf\(model\)\.filter\(\(item, index, all\) => !item\.hidden && /);
  assert.match(source('./src/sketch/sketchPointer.js'), /label: `Show hidden dimensions \(\$\{hiddenCount\}\)`/, 'the drawing\'s own menu brings them back');      // moved out of the editor (audit SK-046)
  // both words after one place, read in either order, are the drawing's only
  const both = readSketch(['point p 0 0', 'point q 4mm 0', 'dim dx p q #0 at 0mm 6mm hidden flip'], ['4 mm']).items[2];
  assert.equal(both.hidden && both.flip, true);
  assert.equal(readSketch(['point p 0 0', 'point q 4mm 0', 'dim dx p q #0 hidden'], ['4 mm']).items[2].t, 'raw', 'not after a place: kept as typed');
});

test('SK-061: the keep-length offer is off by default', () => {
  assert.equal(BY_ID.get('sketch.keepLength').default, false);
  assert.match(BY_ID.get('sketch.keepLength').help, /rounded to the document's decimals/);
});

test('SK-062: a circle can be typed and read out by its diameter', () => {
  const draft = { center: { at: [0, 0] } };
  assert.deepEqual(typedFields('circle', { circleSize: 'diameter' }, draft).map(field => field.label), ['Diameter']);
  assert.deepEqual(typedFields('circle', { circleSize: 'radius' }, draft).map(field => field.label), ['Radius']);
  assert.equal(liveReadout('circle', { circleSize: 'diameter' }, draft, [0.01, 0]), 'Ø 20 mm');
  assert.equal(liveReadout('circle', {}, draft, [0.01, 0]), 'R 10 mm', 'the default stays the radius, as SolidWorks');
  assert.deepEqual(typedTarget('circle', { circleSize: 'diameter' }, draft, [0.02], [1, 0]), [0.01, 0]);
  assert.match(source('./src/sketch/sketchFinishTyped.js'), /addDimension\(m, \{ kind: across \? 'diameter' : 'radius', edge: name \}, text\)/);      // moved out of the editor (audit SK-046)
  assert.equal(BY_ID.get('sketch.circleTyped').default, 'radius');
});

test('batch 7: driven and driving keep every field of a dimension (the class of bug)', () => {
  const read = readSketch(['point p 0 0', 'point q 40mm 0', 'point r 0 10mm', 'circle c r 2mm', 'dim distance p q #0 condition min c at 0mm 6mm flip'], ['40 mm']);
  const index = read.items.length - 1, driven = toDriven(read, index);
  assert.equal(writeSketch(driven).at(-1), 'ref distance p q condition min c at 0mm 6mm flip');
  assert.equal(writeSketch(toDriving(driven, driven.items.length - 1, '41 mm')).at(-1), 'dim distance p q #0 condition min c at 0mm 6mm flip');
  assert.doesNotMatch(editor, /\['kind', 'a', 'b', 'c', 'edge', 'at'\]\.filter/);
  const angle = setAngle(slanted().m, { name: slanted().l }, null, '30');
  assert.ok(angle.items.some(item => item.kind === 'angle'));
  assert.ok(addDriven);
});

test('SK-060: a hidden dimension is not written in the 3D view either', async () => {
  const { dimensionMarks } = await import('./src/sketchProfiles.js');
  const rows = ['point p 0 0', 'point q 40mm 0', 'line l p q', 'dim dx p q #0 at 0mm 6mm hidden'];
  assert.equal(dimensionMarks(rows, ['40 mm']).length, 0);
  assert.equal(dimensionMarks(rows.slice(0, 3).concat('dim dx p q #0 at 0mm 6mm'), ['40 mm']).length, 1);
});
