// Picked fields of the feature panel (browser pass 21 Nov): a face fillet's two face rows were both titled "Leave out" and both clicks landed in
// the first row; now each row is named and takes one click, then the form moves on to the next.
import assert from 'node:assert/strict';
import test from 'node:test';
import { guideStep } from './src/featureGuide.js';
import { avoidBodiesFor, carryKindValues, addPick, countPicks, nextPickField, pickLabelFor, pickLimitFor, pickOnlyFor, pickPromptFor, pickSnapFor } from './src/moduleCommands.js';

const FACE = 'Geometry.Operations.FilletBetweenFaces';
const rows = [
  { name: 'solid', type: 'Solid', required: true },
  { name: 'atA', type: 'List<Point>', required: true },
  { name: 'atB', type: 'List<Point>', required: true },
  { name: 'radius', type: 'Length', required: false },
];

test('the rows of a face fillet are named First face and Second face', () => {
  assert.equal(pickLabelFor(FACE, 'atA'), 'First face');
  assert.equal(pickLabelFor(FACE, 'atB'), 'Second face');
  assert.equal(pickLabelFor('Geometry.Hardware.HoleWizard', 'positions'), 'More positions');   // PF-006 live check 2026-12-08: not a second "Faces" row
  assert.equal(pickLabelFor('Geometry.Operations.SurfaceFilletSolids', 'atB'), 'Second face');
});

test('other picked rows keep their names, and a row that is not picked has none', () => {
  assert.equal(pickLabelFor('Geometry.Operations.FilletEdges', 'at'), 'Edges');
  assert.equal(pickLabelFor('Geometry.Operations.PressPullFaces', 'at'), 'Faces');
  assert.equal(pickLabelFor('Geometry.Operations.FilletEdges', 'except'), 'Leave out');
  assert.equal(pickLabelFor('Geometry.Solids.ExtrudeToFace', 'upToAt'), 'Up to face');
  assert.equal(pickLabelFor(FACE, 'radius'), null);
});

test('a face fillet row takes one click; edge and face lists do not limit', () => {
  assert.equal(pickLimitFor(FACE, 'atA'), 1);
  assert.equal(pickLimitFor(FACE, 'atB'), 1);
  assert.equal(pickLimitFor('Geometry.Operations.FilletEdges', 'at'), null);
  assert.equal(pickLimitFor(FACE, 'radius'), null);
});

test('the first click fills atA and the form moves on to atB; a second click on atA replaces it', () => {
  const first = addPick('', 'List<Point>', [0, 0, 0.04], [0, 0, 1]);
  assert.equal(countPicks(first), 1);
  assert.equal(nextPickField(rows, { solid: 'b.solid', atA: first }, 'atA').name, 'atB');
  const again = addPick(countPicks(first) >= pickLimitFor(FACE, 'atA') ? '' : first, 'List<Point>', [0.02, 0, 0.02], [1, 0, 0]);
  assert.equal(countPicks(again), 1);
  assert.notEqual(again, first);
});

test('nothing follows the last empty field, and filled fields are skipped', () => {
  const full = { solid: 'b.solid', atA: '[Pick(0,0,0)]', atB: '[Pick(1,0,0)]' };
  assert.equal(nextPickField(rows, full, 'atB'), null);
  assert.equal(nextPickField(rows, { ...full, atB: '' }, 'atA').name, 'atB');
});

test('Setback corner takes corners by click, titled Corners (its at sat under More with no step)', () => {
  const setback = 'Geometry.Operations.FilletSetback';
  assert.equal(pickOnlyFor(setback, 'at'), 'vertex');
  assert.equal(pickLabelFor(setback, 'at'), 'Corners');
  assert.match(pickPromptFor('vertex', 'at', 'List<Point>'), /corners/);
  assert.equal(pickOnlyFor('Geometry.Operations.FilletEdges', 'at'), 'edge');
  assert.equal(pickSnapFor(setback, 'at'), 'vertex');   // the click snaps to the corner, else the viewer would refuse every click (Corners: a corner or nothing)
  assert.equal(pickSnapFor('Geometry.Operations.FilletEdges', 'at'), null);
});

test('switching Fillet kind drops a pick the new kind reads as another sort of thing, and keeps shared parameters', () => {
  const SETBACK = 'Geometry.Operations.FilletSetback', LAW = 'Geometry.Operations.FilletLaw', EDGES = 'Geometry.Operations.FilletEdges';
  const lawInputs = [{ name: 'solid' }, { name: 'radii' }, { name: 'selector' }, { name: 'at' }, { name: 'radius' }];
  const typed = { solid: 'Body', at: '[corner(1,2,3)]', radius: '3 mm', setback: '9 mm' };
  assert.deepEqual(carryKindValues(typed, SETBACK, LAW, lawInputs), { solid: 'Body', radius: '3 mm' });
  assert.equal(carryKindValues({ at: '[edge(1)]' }, EDGES, LAW, lawInputs).at, '[edge(1)]');
});

test('the step heading of a corner pick says corners', () => {
  const rows = [{ name: 'solid', type: 'Solid' }, { name: 'at', type: 'List<Point>' }];
  assert.equal(guideStep(rows, 'at', row => (row.name === 'at' ? 'vertex' : null)).text, '2 of 2: Select corners');
});

test('a field that names a face takes faces only: Extrude up to a face and the other face classes (a click near a rim sent the edge tangent, -Z, as the face direction and the kernel refused it)', () => {
  for (const name of ['ExtrudeToFace', 'CutToFace', 'OffsetFace', 'ReplaceFace', 'ReshapeFace', 'FaceAppearance', 'SplitFace', 'AxisNormalToFace', 'LayOnFace', 'WrapOnFace', 'PlaneFromFace', 'FaceOutline', 'OffsetFaceSurface', 'LipOnRim', 'DeleteFacesOpen']) {
    assert.equal(pickOnlyFor(`Geometry.Solids.${name}`, 'at'), 'face', `${name} at`);
    assert.equal(pickSnapFor(`Geometry.Solids.${name}`, 'at'), null, `${name} does not snap to a corner`);
  }
  assert.equal(pickLabelFor('Geometry.Solids.ExtrudeToFace', 'at'), 'Faces');
});

test('a weld takes its two faces, or the seam edge: faceA moves on to faceB though neither is required now, and the seam takes one edge', () => {
  const WELD = 'Geometry.Weldments.WeldBeadAtFaces';
  const weldRows = [{ name: 'solid', type: 'Solid', required: true }, { name: 'faceA', type: 'Point' }, { name: 'faceB', type: 'Point' },
    { name: 'other', type: 'Solid' }, { name: 'seam', type: 'Point' }, { name: 'avoid', type: 'List<Solid>' }];
  assert.equal(pickOnlyFor(WELD, 'seam'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Weldments.IntermittentWeldAtFaces', 'seam'), 'edge');
  assert.equal(pickLimitFor(WELD, 'seam'), 1);
  assert.equal(nextPickField(weldRows, { solid: 'c.solid', faceA: 'Pick(0,0,0)' }, 'faceA', WELD).name, 'faceB');
  assert.equal(nextPickField(weldRows, { solid: 'c.solid', faceA: 'Pick(0,0,0)', faceB: 'Pick(1,0,0)' }, 'faceB', WELD), null);
  assert.equal(nextPickField(weldRows, { solid: 'c.solid', seam: 'Pick(0,0,0)' }, 'seam', WELD), null);
});

test('inserting a weld fills avoid with the model bodies no later feature reads, less the ones welded', () => {
  const suggestions = [{ text: 'Origin.O', type: 'Point' }, { text: 'post.solid', type: 'Solid', consumed: true }, { text: 'capped.solid', type: 'Solid' },
    { text: 'gussetX.solid', type: 'Solid' }, { text: 'gussetY.solid', type: 'Solid' }, { text: 'inputs.body', type: 'Solid' }];
  assert.equal(avoidBodiesFor('Geometry.Weldments.WeldBeadAtFaces', suggestions, { solid: 'capped.solid' }), '[gussetX.solid, gussetY.solid]');
  assert.equal(avoidBodiesFor('Geometry.Weldments.IntermittentWeldAtFaces', suggestions, { solid: 'capped.solid', other: 'gussetY.solid' }), '[gussetX.solid]');
  assert.equal(avoidBodiesFor('Geometry.Weldments.GussetAtFaces', suggestions, {}), null);
  assert.equal(avoidBodiesFor('Geometry.Weldments.WeldBeadAtFaces', suggestions.slice(0, 3), { solid: 'capped.solid' }), null);
});
