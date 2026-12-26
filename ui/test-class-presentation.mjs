import assert from 'node:assert/strict';
import test from 'node:test';
import { readdirSync } from 'node:fs';
import { classView, isComponentModule, kindOf, labelOf, wordsOf, isStepOnly, categoryOf } from './src/classPresentation.js';
import { replayFeatures } from './src/featureReplay.js';
import { groupModules } from './src/browserGroups.js';

// Every class of the Standard Library's Geometry folders, named as the catalogue names them (Geometry.<family>.<file>).
const root = new URL('../model_library/Standard Library/Geometry/', import.meta.url);
const classes = readdirSync(root, { withFileTypes: true }).filter(row => row.isDirectory() && !/Interfaces/.test(row.name))
  .flatMap(dir => readdirSync(new URL(`${dir.name}/`, root)).filter(file => file.endsWith('.mt'))
    .map(file => `Geometry.${dir.name.replace(/^\d+/, '')}.${file.slice(0, -3)}`));

test('the walk finds the library', () => assert.ok(classes.length > 400, `${classes.length} classes`));

test('every standard class has a colour kind and a label', () => {
  const plain = classes.filter(cls => kindOf(cls) === 'other');
  assert.deepEqual(plain, [], `no colour: ${plain.join(', ')}`);
  for (const cls of classes) assert.ok(labelOf(cls), cls);
});

test('labels come from the ribbon, else the class name in words', () => {
  // Audit PF-001 (2026-12-08): the ribbon's Extrude is the one Extrude with end conditions; the older blind class is Extrude blind
  assert.equal(labelOf('Geometry.Solids.Extrude'), 'Extrude');
  assert.equal(labelOf('Geometry.Solids.ExtrudeClosedProfile'), 'Extrude blind');
  assert.equal(labelOf('Geometry.Points.PointOffset'), 'Offset point');
  assert.equal(wordsOf('AnnularSectorProfile'), 'Annular sector profile');
  assert.equal(wordsOf('NACAProfile'), 'NACA profile');
  assert.equal(labelOf('FoldingScooter.Parts.Made.ScStrut'), 'ScStrut', 'a project class keeps its own name');
});

test('reference geometry: every plane and single point, never a point set; the roll-back bar steps over the same', () => {
  const view = cls => classView(cls).section;
  for (const cls of classes.filter(cls => /^Geometry\.Planes\./.test(cls))) assert.equal(view(cls), 'reference', cls);
  for (const cls of ['Geometry.Points.DirectedPoint', 'Geometry.Points.PointOnFace', 'Geometry.Points.PointXYZ', 'Geometry.Joints.JointOrigin']) assert.equal(view(cls), 'reference', cls);
  for (const cls of ['Geometry.Points.RectangularGrid', 'Geometry.Points.BoltCircle', 'Geometry.Points.PointsFromLists']) assert.equal(view(cls), 'feature', cls);
  const modules = ['Geometry.Points.DirectedPoint', 'Geometry.Points.RectangularGrid', 'Geometry.Planes.OffsetPlane', 'Geometry.Solids.Box'].map((cls, i) => ({ name: `m${i}`, class: cls }));
  assert.deepEqual(replayFeatures(modules).map(row => row.class), ['Geometry.Points.RectangularGrid', 'Geometry.Solids.Box']);
});

test('components: standard components, fasteners and project parts; never hole tools, helpers or welds', () => {
  const component = (cls, extra = {}) => isComponentModule({ name: 'm', class: cls, ...extra });
  for (const cls of ['Geometry.Hardware.HoleWizard', 'Geometry.Hardware.IsoTappedHole', 'Geometry.Hardware.IsoHoleSeries', 'Geometry.Hardware.ThreadOnFace']) assert.equal(component(cls), false, cls);
  for (const cls of ['Geometry.Hardware.IsoScrew', 'Geometry.Hardware.StandardPart', 'Geometry.Assembly.Component']) assert.equal(component(cls), true, cls);
  assert.equal(component('Collections.Math.SquareRootReal'), false);
  assert.equal(component('FoldingScooter.Parts.Made.ScWeld'), false);
  assert.equal(component('RoadBike.Parts.Made.Frame', { part: true }), true);
  assert.equal(component('ToolBox.Parts.Made.DrillAcross', { part: false }), false, 'the server says it works on a given solid');
});

test('a project class takes the colour of what makes its body', () => {
  assert.equal(kindOf('ToolBox.Parts.Made.DrillAcross', 'Geometry.Boolean.BooleanDifference'), 'cut');
  assert.equal(kindOf('Bicycle.Parts.Made.Strut', 'Geometry.Solids.Cylinder'), 'add');
  assert.equal(kindOf('Bicycle.Parts.Made.Strut'), 'other');
});

test('every hole and fastener class folds into its group', () => {
  const holes = classes.filter(cls => /Hole/.test(cls) && !/Fasteners?InHole/.test(cls));
  for (const cls of holes) assert.equal(categoryOf(cls)?.id, 'holes', cls);
  for (const cls of classes.filter(cls => /^Geometry\.Hardware\.(Iso(Screw|HexBolt|Nut|Washer)|Turned|StandardPart|Fastener)/.test(cls))) assert.equal(categoryOf(cls)?.id, 'fasteners', cls);
  const placed = groupModules([1, 2, 3, 4].map(i => ({ name: `place${String.fromCharCode(96 + i)}`, class: 'Geometry.Operations.PlaceByMatrix' })));
  assert.equal(placed[0].label, 'Placements');
});

test('modules that make no geometry are steps', () => {
  assert.equal(isStepOnly([{ type: 'String' }, { type: 'Integer' }]), true);
  assert.equal(isStepOnly([{ type: 'Port' }]), true);
  assert.equal(isStepOnly([{ type: 'Solid' }]), false);
  assert.equal(isStepOnly([]), false, 'unknown outputs are not called steps');
});

test('the server\'s word wins: a catalogue row or a module carries how its class shows', async () => {
  const { setClassShows } = await import('./src/classPresentation.js');
  const entry = { class: 'Geometry.SheetMetal.Slot', shows: { section: 'feature', kind: 'cut', step: false } };
  assert.equal(classView(entry.class, { entry }).kind, 'cut', 'the old name rule said add');
  assert.equal(classView('Shop.library.Bracket', { module: { name: 'b', class: 'Shop.library.Bracket', part: true, shows: { section: 'feature', kind: 'cut', step: false } } }).kind, 'cut');
  setClassShows([{ class: 'Geometry.Points.BoltCircle', shows: { section: 'feature', kind: 'layout', step: false } }]);
  assert.equal(kindOf('Geometry.Points.BoltCircle'), 'layout', 'a helper that only has the class name reads the catalogue');
  assert.equal(isComponentModule({ name: 'h', class: 'Geometry.Hardware.IsoScrew', shows: { section: 'feature', kind: 'add' } }), false, 'a class that says it is not a component');
  assert.equal(isComponentModule({ name: 'h', class: 'Geometry.Hardware.IsoScrew', shows: { section: 'component', kind: 'add' } }), true);
});
