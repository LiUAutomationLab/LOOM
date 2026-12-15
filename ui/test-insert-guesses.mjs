// Tool guide re-check 2026-12-09 (docs/audits/TOOL_GUIDE_RECHECK_2026-12-09.md), batches A, B, C, E, H and J: what a new insert panel guesses
// from the model and what it leaves to a click (ui/src/insertGuesses.js, commandMap.prefillBindings, preselect.js).
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { prefillBindings, guessedBindings, insertBindings, COMMAND_TABS, commandKeys } from './src/commandMap.js';
import { preselectBindings } from './src/preselect.js';
import { pickOnlyFor, pickSnapFor, pickKeepsDirection, pickLimitFor, fileAcceptFor, suggestionsFor } from './src/moduleCommands.js';
import { lineOfClick, explodeTrailClick, shellNeedsOpening, artworkExpression, plasticRuleOptions, withExtraChoices, bodyFilledByPick, mayGuess } from './src/insertGuesses.js';
import { insertLengths } from './src/modelScale.js';

const S = (text, type, extra = {}) => ({ text, type, ...extra });
// a model with the origin, two sketches (the newest on a plane of its own), two bodies, two surfaces, curves and a line
const MODEL = [S('Origin.O', 'Point'), S('Origin.XY', 'Plane'), S('Origin.XZ', 'Plane'), S('Origin.YZ', 'Plane'), S('Origin.Z', 'Line'),
  S('Sketch1.plane', 'Plane', { consumed: true }), S('Sketch1.profile', 'ClosedProfile', { consumed: true }), S('Plane1.plane', 'Plane', { consumed: true }),
  S('Sketch2.plane', 'Plane'), S('Sketch2.profile', 'ClosedProfile'), S('a.solid', 'Solid'), S('b.solid', 'Solid'), S('p1.point', 'Point'),
  S('c1.curve', 'Curve'), S('c2.curve', 'Curve'), S('s1.surface', 'Surface'), S('s2.surface', 'Surface'), S('l1.line', 'Line')];
const entry = (cls, inputs) => ({ class: cls, inputs: inputs.map(([name, type, required]) => ({ name, type, required: Boolean(required) })) });

// Every library class with a Plane input (its required inputs and its planes), from the class contracts on 2026-12-09
const PLANE_CLASSES = [
  ["Geometry.Curves.AxisThroughPlanes", [["planeA","Plane",1],["planeB","Plane",1]]],
  ["Geometry.Curves.FairedCurve", [["startPoint","Point",1],["endPoint","Point",1],["plane","Plane",1]]],
  ["Geometry.Curves.FitMeshFileSection", [["file","String",1],["plane","Plane",1]]],
  ["Geometry.Curves.FitSectionCurve", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Curves.OutlineProjection", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Curves.SectionCurve", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Curves.Spiral", [["plane","Plane"]]],
  ["Geometry.Curves.SplineCurve", [["points","List<Point>",1],["startTangencyPlane","Plane"],["endTangencyPlane","Plane"]]],
  ["Geometry.Curves.SpunProfile", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.CoreCavity", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.CutToFace", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1],["at","List<Point>",1]]],
  ["Geometry.Operations.CutUpToNext", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Operations.DraftFaces", [["solid","Solid",1],["neutral","Plane",1]]],
  ["Geometry.Operations.Emboss", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Operations.Engrave", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Operations.ExtrudeCut", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Operations.ExtrudeCutThroughAll", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Operations.FeatureExtrude", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Operations.HalfSpaceTrim", [["solid","Solid",1],["plane","Plane",1],["keep","Point",1]]],
  ["Geometry.Operations.LinearFeaturePattern", [["feature","Solid",1],["plane","Plane"]]],
  ["Geometry.Operations.MirrorFeature", [["feature","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.MirrorFeatures", [["features","List<Solid>",1],["plane","Plane",1]]],
  ["Geometry.Operations.MirrorSolid", [["solid","Solid",1],["plane","Plane"]]],
  ["Geometry.Surfaces.PartingSurface", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.ReplaceFace", [["solid","Solid",1],["at","List<Point>",1],["plane","Plane"]]],
  ["Geometry.Operations.Rest", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.SplitBySurface", [["solid","Solid",1],["plane","Plane"]]],
  ["Geometry.Operations.SplitFace", [["solid","Solid",1],["at","List<Point>",1],["plane","Plane",1]]],
  ["Geometry.Operations.SplitSolid", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.TrimByPlane", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Operations.Web", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Planes.AnglePlane", [["plane","Plane",1]]],
  ["Geometry.Planes.OffsetPlane", [["plane","Plane",1]]],
  ["Geometry.Planes.PerpendicularPlane", [["plane","Plane"]]],
  ["Geometry.Planes.PlaneThroughPoint", [["point","Point",1],["referencePlane","Plane",1]]],
  ["Geometry.Points.PointAtEdgePlane", [["solid","Solid",1],["at","List<Point>",1],["plane","Plane",1]]],
  ["Geometry.Points.PointThroughPlanes", [["planeA","Plane",1],["planeB","Plane",1],["planeC","Plane",1]]],
  ["Geometry.Profiles.CircleProfile", [["centerPoint","Point",1],["plane","Plane",1]]],
  ["Geometry.SheetMetal.BaseFlange", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.SheetMetal.FlangedCutout", [["sheet","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.SheetMetal.NormalCut", [["sheet","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.SheetMetal.SheetFromDxf", [["path","String",1],["plane","Plane",1]]],
  ["Geometry.Sketches.ReferenceSketch", [["plane","Plane",1],["entities","List<String>",1]]],
  ["Geometry.Sketches.TextProfile", [["plane","Plane",1],["text","String",1]]],
  ["Geometry.Solids.Extrude", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeClosedProfile", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeDrafted", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeSymmetric", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeThin", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeToBody", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeToFace", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1],["at","List<Point>",1]]],
  ["Geometry.Solids.ExtrudeToPlane", [["profile","ClosedProfile",1],["plane","Plane",1],["toPlane","Plane",1]]],
  ["Geometry.Solids.ExtrudeToPoint", [["profile","ClosedProfile",1],["plane","Plane",1],["point","Point",1]]],
  ["Geometry.Solids.ExtrudeTwoSides", [["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.ExtrudeUpToNext", [["solid","Solid",1],["profile","ClosedProfile",1],["plane","Plane",1]]],
  ["Geometry.Solids.Rib", [["path","Curve",1],["plane","Plane",1]]],
  ["Geometry.Solids.Torus", [["center","Point",1],["plane","Plane"]]],
  ["Geometry.Surfaces.ExtendSurface", [["surface","Surface",1],["upTo","Plane"]]],
  ["Geometry.Surfaces.ExtrudeSurface", [["plane","Plane"]]],
  ["Geometry.Surfaces.MeshPlaneCut", [["mesh","Surface",1],["plane","Plane",1]]],
  ["Geometry.Surfaces.PartingSurface", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Surfaces.SectionSolid", [["solid","Solid",1],["plane","Plane",1]]],
  ["Geometry.Surfaces.TrimSurface", [["surface","Surface",1],["keep","Point",1],["plane","Plane"]]],
  ["Geometry.Weldments.TrimExtendMember", [["member","Solid",1],["plane","Plane"]]],
];

// TG re-check batch A (TG-160, TG-171, TG-208)
test('batch A: two plane rows never start with the same plane, and the end plane of an extrude is not its sketch plane', () => {
  const two = entry('Geometry.Curves.AxisThroughPlanes', [['planeA', 'Plane', 1], ['planeB', 'Plane', 1]]);
  assert.deepEqual(prefillBindings(two, MODEL), {}, 'which two planes meet is a click each');
  const three = entry('Geometry.Points.PointThroughPlanes', [['planeA', 'Plane', 1], ['planeB', 'Plane', 1], ['planeC', 'Plane', 1]]);
  assert.deepEqual(prefillBindings(three, MODEL), {});
  const toPlane = entry('Geometry.Solids.ExtrudeToPlane', [['profile', 'ClosedProfile', 1], ['plane', 'Plane', 1], ['toPlane', 'Plane', 1]]);
  assert.deepEqual(prefillBindings(toPlane, MODEL), { profile: 'Sketch2.profile', plane: 'Sketch2.plane' }, 'toPlane is clicked: the profile plane would be a zero-length extrude');
  // the sibling path: a selection before the command (preselect.js) had the same rule
  assert.deepEqual(preselectBindings(two, ['Plane1'], MODEL), { planeA: 'Plane1.plane' });
  assert.deepEqual(preselectBindings(toPlane, ['Sketch2'], MODEL), { profile: 'Sketch2.profile', plane: 'Sketch2.plane' });
});

test('batch A guard: over every class with a plane, no two plane rows start alike and a meaning-bearing plane is not guessed', () => {
  for (const [cls, inputs] of PLANE_CLASSES) {
    const row = entry(cls, inputs), values = insertBindings(row, MODEL, null, [], {}, {});
    const planes = row.inputs.filter(input => input.type === 'Plane' && values[input.name]).map(input => values[input.name]);
    assert.equal(new Set(planes).size, planes.length, `${cls}: ${JSON.stringify(values)}`);
    for (const input of row.inputs.filter(item => item.type === 'Plane' && values[item.name])) {
      const why = /Mirror/.test(cls) ? 'mirror' : row.inputs.some(item => item.required && /Profile|Curve/.test(item.type)) && input.name === 'plane' ? 'profile'
        : row.inputs.filter(item => item.required).every(item => item === input) ? 'base' : null;
      assert.ok(why, `${cls}.${input.name} was guessed as ${values[input.name]}`);
    }
  }
});

test('batch A: the plane that pairs with a profile, and the plane a new plane starts from, are still filled', () => {
  const extrude = entry('Geometry.Solids.Extrude', [['profile', 'ClosedProfile', 1], ['plane', 'Plane', 1]]);
  assert.deepEqual(prefillBindings(extrude, MODEL), { profile: 'Sketch2.profile', plane: 'Sketch2.plane' });
  assert.deepEqual(prefillBindings(entry('Geometry.Planes.OffsetPlane', [['plane', 'Plane', 1]]), MODEL), { plane: 'Sketch2.plane' });
  assert.equal(prefillBindings(entry('Geometry.Operations.MirrorFeatures', [['features', 'List<Solid>', 1], ['plane', 'Plane', 1]]), MODEL).plane, 'Origin.YZ');
});

// TG re-check batch B (TG-027, TG-031, TG-036, TG-037, TG-043, TG-046, TG-047, TG-057, TG-073, TG-114, TG-141, TG-184)
test('batch B: a point that belongs on geometry starts empty, and the pipe-end fittings and Port are a click on a face', () => {
  for (const cls of ['Geometry.Pipes.PipeCap', 'Geometry.Pipes.PipeFlange', 'Geometry.Pipes.PipeReducer', 'Geometry.Pipes.PipeTee', 'Geometry.Pipes.Port',
    'Geometry.Planes.PlaneThroughAxisPoint', 'Geometry.SheetMetal.SheetMetalFlange']) {
    const name = /SheetMetalFlange/.test(cls) ? 'origin' : /Plane/.test(cls) ? 'point' : 'at';
    assert.deepEqual(prefillBindings(entry(cls, [[name, 'Point', 1]]), MODEL), {}, cls);
  }
  assert.deepEqual(prefillBindings(entry('Geometry.Planes.PlaneThroughPoint', [['point', 'Point', 1], ['referencePlane', 'Plane', 1]]), MODEL), {});
  assert.deepEqual(prefillBindings(entry('Geometry.Profiles.CircleProfile', [['centerPoint', 'Point', 1], ['plane', 'Plane', 1]]), MODEL), {});
  assert.deepEqual(prefillBindings(entry('Geometry.Solids.Box', [['corner', 'Point', 1]]), MODEL), { corner: 'Origin.O' }, 'a part made on its own still starts at the origin');
  for (const cls of ['PipeCap', 'PipeFlange', 'PipeReducer', 'Port']) {
    assert.equal(pickOnlyFor(`Geometry.Pipes.${cls}`, 'at'), 'face', cls);
    assert.equal(pickSnapFor(`Geometry.Pipes.${cls}`, 'at'), 'centre', `${cls}: on the middle of the ring clicked`);
  }
});

// TG re-check batch C
test('batch C: surfaces, sections, bend lines, the feature to mirror and an explode trail are clicked, not the newest', () => {
  assert.deepEqual(prefillBindings(entry('Geometry.Assembly.DiagridOnSurface', [['surface', 'Surface', 1]]), MODEL), {});
  assert.deepEqual(prefillBindings(entry('Geometry.Assembly.SolidSpaceFrame', [['upperSurface', 'Surface', 1], ['lowerSurface', 'Surface', 1]]), MODEL), {});
  assert.deepEqual(prefillBindings(entry('Geometry.Surfaces.MultiSectionSurface', [['startProfile', 'Profile', 1], ['endProfile', 'Profile', 1], ['guideA', 'Curve', 1], ['guideB', 'Curve', 1]]), MODEL), {});
  assert.deepEqual(prefillBindings(entry('Geometry.SheetMetal.SketchedBend', [['sheet', 'Solid', 1], ['path', 'Line', 1], ['hold', 'Point', 1]]), MODEL), { sheet: 'b.solid' });
  assert.deepEqual(prefillBindings(entry('Geometry.Operations.MirrorFeature', [['feature', 'Solid', 1], ['plane', 'Plane', 1]]), MODEL), { plane: 'Origin.YZ' });
  assert.deepEqual(prefillBindings(entry('Geometry.Assembly.ExplodeTrail', [['solid', 'Solid', 1], ['exploded', 'Solid', 1]]), MODEL), {});
  for (const [cls, plane] of [['Geometry.Operations.DraftFaces', 'neutral'], ['Geometry.Operations.CoreCavity', 'plane'], ['Geometry.Surfaces.PartingSurface', 'plane'],
    ['Geometry.Operations.Rest', 'plane'], ['Geometry.Curves.OutlineProjection', 'plane'], ['Geometry.Curves.SpunProfile', 'plane'], ['Geometry.Operations.SplitFace', 'plane']]) {
    assert.equal(prefillBindings(entry(cls, [['solid', 'Solid', 1], [plane, 'Plane', 1]]), MODEL)[plane], undefined, cls);
  }
  for (const cls of ['Geometry.Sketches.TextProfile', 'Geometry.Curves.FairedCurve']) assert.equal(prefillBindings(entry(cls, [['plane', 'Plane', 1], ['text', 'String', 1]]), MODEL).plane, undefined, cls);
});

test('batch C: the body each face click lands on fills its own row, so those rows are not guessed', () => {
  const pairs = { 'Geometry.Operations.AlignSolid': [['solid', 'Solid', 1], ['at', 'List<Point>', 1], ['target', 'Solid', 1], ['targetAt', 'List<Point>', 1]],
    'Geometry.Surfaces.SurfaceFilletSolids': [['solidA', 'Solid', 1], ['atA', 'Point', 1], ['solidB', 'Solid', 1], ['atB', 'Point', 1]],
    'Geometry.Curves.SurfaceIntersection': [['solidA', 'Solid', 1], ['atA', 'List<Point>', 1], ['solidB', 'Solid', 1], ['atB', 'List<Point>', 1]],
    'Geometry.Surfaces.BlendSurface': [['surfaceA', 'Surface', 1], ['surfaceB', 'Surface', 1], ['nearA', 'Point', 1], ['nearB', 'Point', 1]] };
  for (const [cls, inputs] of Object.entries(pairs)) {
    assert.deepEqual(prefillBindings(entry(cls, inputs), MODEL), {}, cls);
    for (const [name, type] of inputs) if (/Solid|Surface/.test(type)) assert.ok(bodyFilledByPick(cls, name), `${cls}.${name}`);
  }
  assert.equal(pickOnlyFor('Geometry.Curves.SurfaceIntersection', 'atA'), 'face');
  assert.equal(pickLimitFor('Geometry.Surfaces.BlendSurface', 'nearA'), 1, 'one click each, then on to the second');
  assert.ok(pickKeepsDirection('Geometry.Operations.AlignSolid', 'targetAt'), "Align's second click keeps the face's direction, as its first");
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /\.\.\.PICK_BODIES[,\s}]/, 'ModuleForm BODY_OF_PICK takes the new entries');
  assert.match(form, /referenceFor\(madeBy, \(info\?\.parameters \|\| \[\]\)\.find\(row => row\.name === bodyField\)\?\.type \|\| 'Solid'/, "a Blend surface click fills a Surface row, not a Solid");
  assert.match(form, /bodyFilledByPick\(module\.class, row\.name\)/, 'the rows the clicks fill wait under More');
});

test('batch C: a profile worked into the one body of the model takes it; with two bodies it is a click', () => {
  const cut = entry('Geometry.Operations.ExtrudeCut', [['solid', 'Solid', 1], ['profile', 'ClosedProfile', 1], ['plane', 'Plane', 1]]);
  const oneBody = MODEL.filter(item => item.text !== 'b.solid');
  assert.equal(prefillBindings(cut, oneBody).solid, 'a.solid');
  assert.equal(guessedBindings(cut, oneBody).solid, undefined, 'the only body is no guess');
  assert.equal(prefillBindings(cut, MODEL).solid, undefined, 'two bodies: the body is clicked, not the newest');
  const upToNext = entry('Geometry.Solids.ExtrudeUpToNext', [['solid', 'Solid', 1], ['profile', 'ClosedProfile', 1], ['plane', 'Plane', 1]]);
  assert.equal(prefillBindings(upToNext, MODEL).solid, undefined);
  assert.equal(mayGuess(entry('Geometry.Operations.FilletEdges', [['solid', 'Solid', 1]]), { name: 'solid', type: 'Solid', required: true }), true, 'a Fillet still takes the newest body');
});

test('batch C: a click on a sketch fills a bend line with the line drawn in it; a click on an exploded part fills Explode trail', () => {
  const sketch = [S('crease.lines', 'List<Line>'), S('crease.axis', 'Line'), S('crease.plane', 'Plane')];
  assert.equal(lineOfClick({ name: 'path', type: 'Line' }, 'crease', sketch), 'crease.lines[0]');
  assert.equal(lineOfClick({ name: 'axis', type: 'Line' }, 'crease', sketch), null, "a revolve's axis keeps the sketch's centre line");
  const modules = [{ name: 'cap', class: 'Geometry.Solids.Box' }, { name: 'capOut', class: 'Geometry.Assembly.ExplodeSolid', bindings: { solid: 'cap.solid', centre: 'Origin.O' } }];
  const catalog = [{ class: 'Geometry.Solids.Box', outputs: [{ name: 'solid', type: 'Solid' }] }, { class: 'Geometry.Assembly.ExplodeSolid', outputs: [{ name: 'solid', type: 'Solid' }] }];
  const suggestions = suggestionsFor(modules, catalog);
  assert.deepEqual(explodeTrailClick('Geometry.Assembly.ExplodeTrail', 'capOut', suggestions), { exploded: 'capOut.solid', solid: 'cap.solid' });
  assert.equal(explodeTrailClick('Geometry.Assembly.ExplodeTrail', 'cap', suggestions), null);
});

// TG re-check batch E (TG-066, TG-072, TG-222, TG-240)
test('batch E: no silent defaults: Cylinder radius, Fillet radius law edges, Mirror bodies plane, Shell openings', () => {
  assert.equal(insertLengths('Geometry.Solids.Cylinder', [{ name: 'radius', metres: 0.08 }, { name: 'height', metres: 0 }], 0.2).radius, 0.02);
  assert.equal(pickOnlyFor('Geometry.Operations.FilletLaw', 'at'), 'edge', 'edges clicked or named, so the panel does not write selector "all"');
  const mirror = entry('Geometry.Operations.MirrorSolid', [['solid', 'Solid', 1], ['plane', 'Plane']]);
  assert.equal(prefillBindings(mirror, MODEL).plane, 'Origin.YZ', 'the plane is stated, not the +Y normal unseen');
  assert.ok(shellNeedsOpening('Geometry.Operations.ShellSolid', {}), 'no face and no Open: not ready');
  assert.ok(!shellNeedsOpening('Geometry.Operations.ShellSolid', { open: '"top"' }), 'Open chosen');
  assert.ok(!shellNeedsOpening('Geometry.Operations.ShellSolid', { at: '[Pick(0, 0, 0.01, 0, 0, 1)]' }), 'a face clicked');
  assert.ok(!shellNeedsOpening('Geometry.Operations.ShellSolid', {}, false), 'an edit keeps what the file says');
  const library = readFileSync(new URL('../model_library/Standard Library/Geometry/07Operations/ShellSolid.mt', import.meta.url), 'utf8');
  assert.match(library, /parameter String open domain \["top", "bottom", "both"\] default "top";/, 'the class default is not changed');
});

// TG re-check batch H (TG-020, TG-021, TG-135, TG-145) and the choice list of Align's axes (TG-058)
test('batch H: artwork has Browse and plain words, plastic rules are a list, Align axes are a list', () => {
  for (const cls of ['SurfaceDecal', 'FaceCanvas']) assert.match(fileAcceptFor(`Geometry.Decals.${cls}`, 'artwork'), /\.png.*\.svg/);
  assert.equal(artworkExpression('Geometry.Decals.SurfaceDecal', 'artwork', 'SALE 20%'), '"text:SALE 20%"');
  assert.equal(artworkExpression('Geometry.Decals.SurfaceDecal', 'artwork', '"User Library/Bracket/reference/logo.png"'), '"User Library/Bracket/reference/logo.png"');
  assert.equal(artworkExpression('Geometry.Decals.SurfaceDecal', 'artwork', '"text:LOGO"'), '"text:LOGO"');
  assert.equal(artworkExpression('Geometry.Decals.SurfaceDecal', 'artwork', 'inputs.brand'), 'inputs.brand');
  assert.equal(artworkExpression('Geometry.Solids.Box', 'artwork', 'SALE'), 'SALE');
  assert.deepEqual(plasticRuleOptions([{ name: 'ABS general', values: { wall_min: 1.5, wall_max: 3, draft_min: 1 } }, { name: 'bare' }]),
    [{ value: '"ABS general"', label: 'ABS general: wall 1.5 to 3 mm, draft at least 1°' }, { value: '"bare"', label: 'bare' }]);
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.ok(form.includes("row.name === 'rule') return <PlasticRuleChoice"), 'the rule row of Assign plastic rule is the list');
  const axes = withExtraChoices('Geometry.Operations.AlignSolid', { parameters: [{ name: 'axes', type: 'String', default: 'xyz' }] }).parameters[0];
  assert.deepEqual(axes.domain.options, ['xyz', 'xy', 'xz', 'yz', 'x', 'y', 'z']);
  const upload = readFileSync(new URL('../mtstudio/studio/reference_upload.py', import.meta.url), 'utf8');
  for (const suffix of ['.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg']) assert.ok(upload.includes(`'${suffix}'`), `the server keeps ${suffix} files`);
});

// TG re-check batch J (TG-044, TG-169)
test('batch J: the Reference tab holds Two point line and Point XYZ once each; L still makes a line', () => {
  const reference = COMMAND_TABS.find(tab => tab.id === 'geometry');
  const classes = reference.panels.flatMap(panel => [...panel.commands, ...(panel.more || [])]).map(command => command.class).filter(Boolean);
  for (const cls of ['Geometry.Curves.TwoPointLine', 'Geometry.Points.PointXYZ']) assert.equal(classes.filter(item => item === cls).length, 1, cls);
  assert.equal(commandKeys([{ class: 'Geometry.Curves.TwoPointLine' }]).l, 'insert:Geometry.Curves.TwoPointLine');
});

// TG re-check batch H (TG-177): Reference sketch asks for bodies and, for each, what it brings in; the statements are written from that
test('batch H: Reference sketch writes its reference statements from the bodies clicked and a choice for each', async () => {
  const { referenceRows, referenceEntities, referenceStepRow, listItems } = await import('./src/insertGuesses.js');
  assert.deepEqual(listItems('[a.solid, b.solid]'), ['a.solid', 'b.solid']);
  assert.deepEqual(referenceRows('["circle k O 0.005"]', '[a.solid, b.solid]'), [{ index: 0, body: 'a.solid', kind: '', profile: false }, { index: 1, body: 'b.solid', kind: '', profile: false }]);
  const rows = [{ index: 0, body: 'a.solid', kind: 'project', profile: false }, { index: 1, body: 'b.solid', kind: 'intersect', profile: true }];
  const written = referenceEntities('["circle k O 0.005", "project old 0"]', rows);
  assert.equal(written, '["circle k O 0.005", "project ref0 0", "intersect ref1 1 profile"]', 'the hand-typed circle stays; the old statement for body 0 is replaced');
  assert.deepEqual(referenceRows(written, '[a.solid, b.solid]'), rows, 'read back as chosen');
  assert.ok(referenceStepRow('Geometry.Sketches.ReferenceSketch', 'references'), 'the bodies are a step of their own');
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.ok(form.includes('<ReferenceEntities values={values}') && /row\.name === 'entities' && \/\(\?:\^\|\\.\)ReferenceSketch\$\//.test(form), 'the entities row of Reference sketch has the builder');
});

// Audit TR-064 (2026-12-13): the grip of a new Fastener stack is measured from the bodies it goes through, not typed once and left behind
test('a new Fastener stack starts with the bodies of the model as the parts it clamps, without the fasteners', () => {
  const stack = entry('Geometry.Hardware.IsoFastenerStack', [['axis', 'Line'], ['axisSolid', 'Solid'], ['clamped', 'List<Solid>']]);
  const model = [...MODEL, S('screw1.solid', 'Solid', { from: 'Geometry.Hardware.IsoScrew' }), S('old.solid', 'Solid', { consumed: true })];
  assert.deepEqual(prefillBindings(stack, model), { clamped: '[a.solid, b.solid]' });
  assert.deepEqual(prefillBindings(stack, []), {}, 'an empty model: the typed grip');
  const older = entry('Geometry.Hardware.IsoFastenerStack', [['axis', 'Line']]);
  assert.deepEqual(prefillBindings(older, model), {});
  const seen = suggestionsFor([{ name: 'plate', class: 'P', bindings: {} }, { name: 'screw', class: 'Geometry.Hardware.FastenerInHole', bindings: { solid: 'plate.solid' } }],
    [{ class: 'P', outputs: [{ name: 'solid', type: 'Solid' }] }, { class: 'Geometry.Hardware.FastenerInHole', outputs: [{ name: 'solid', type: 'Solid' }, { name: 'axis', type: 'Line' }] }]);
  assert.equal(prefillBindings(stack, seen).clamped, '[plate.solid]', 'a plate with a screw in it is still a part to clamp');
});

test('a piping tool starts on the route that carries the class of the line, not on the curve under it', () => {
  const valve = entry('Geometry.Pipes.PipeValve', [['route', 'Curve', 1]]), plain = [S('way.curve', 'Curve', { consumed: true })];
  const model = [...plain, S('cls.route', 'Route', { consumed: true, from: 'Geometry.Pipes.PipeSpec' }), S('other.curve', 'Curve')];
  assert.deepEqual(prefillBindings(valve, model), { route: 'cls.route' });
  assert.deepEqual(prefillBindings(entry('Geometry.Pipes.PipeSpec', [['route', 'Curve', 1]]), plain), { route: 'way.curve' });
  assert.deepEqual(prefillBindings(valve, [...plain, S('r.route', 'Route', { from: 'Geometry.Pipes.PipeRoute' })]), { route: 'way.curve' });
});

test('a strength check waits for the welds, bolts or bond to be clicked', () => {
  for (const name of ['Weld', 'Bolt', 'Rivet', 'Bond', 'Point']) {
    const joint = { name: 'joint', type: 'List<Solid>', required: true };
    assert.equal(mayGuess({ class: `Geometry.Weldments.${name}Strength`, inputs: [joint] }, joint), false, name);
  }
});
