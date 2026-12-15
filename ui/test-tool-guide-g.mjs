// Tool guide re-check batch G (2026-12-09, docs/audits/TOOL_GUIDE_RECHECK_2026-12-09.md): tips that were short, unchanged or in jargon now say
// what to click and what you get; rows that had no hint (ratios, factor, perRadian, setback, side, continuity, drive/place) have one; panels with
// too many options keep the common case in sight and fold the rest (panelGroups.js). Run: node --test test-tool-guide-g.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';
import { toolLabelFor, toolPromptFor } from './src/toolPrompts.js';
import { groupedNames, groupsFor } from './src/panelGroups.js';
import { panelGroupsFor } from './src/extrudeGroups.js';
import { glossaryProblem } from './src/uiGlossary.js';

const commands = COMMAND_TABS.flatMap(tab => tab.panels.map(panel => panel.commands.map(command => ({ ...command, tab: tab.label })))).flat();
const tipsOf = cls => commands.filter(command => command.class === cls).map(command => command.tip || '');

// One file per class, found anywhere under Geometry; its parameters as the panel reads them
const LIB = new URL('../model_library/Standard Library/Geometry/', import.meta.url);
const fileOf = name => { for (const dir of readdirSync(LIB)) { try { return readFileSync(new URL(`${dir}/${name}.mt`, LIB), 'utf8'); } catch { /* next folder */ } } throw new Error(name); };
const classRows = name => {
  const text = fileOf(name), config = text.slice(text.indexOf('parameters {'));
  return [...config.matchAll(/parameter (\S+) (\w+)([^;]*);/g)].map(([, type, row, rest]) => ({ name: row, type, required: /\brequired\b/.test(rest), default: /default (.+?)(?:$| optional)/.exec(rest)?.[1] }));
};

// The batch's tools and the extra severity 2/3 tips that were under 60 characters
const TIPPED = {
  'Geometry.Assembly.ExplodeSolid': 'TG-100', 'Geometry.Joints.MotionLink': 'TG-106', 'Geometry.Joints.ContactSet': 'TG-107',
  'Geometry.Hardware.IsoHoleSeries': 'TG-118', 'Geometry.Hardware.IsoTappedHoleSeries': 'TG-120', 'Geometry.Operations.StockSize': 'TG-134',
  'Geometry.Import.PcbFromGerber': 'TG-136', 'Geometry.Curves.FitSectionCurve': 'TG-162', 'Geometry.Curves.FitMeshFileSection': 'TG-165',
  'Geometry.SheetMetal.BaseFlange': 'TG-182', 'Geometry.Operations.CutUpToNext': 'TG-201', 'Geometry.Solids.ExtrudeDrafted': 'TG-205',
  'Geometry.Solids.ExtrudeThin': 'TG-206', 'Geometry.Solids.ExtrudeTwoSides': 'TG-209', 'Geometry.Solids.LoftOptions': 'TG-221',
  'Geometry.Operations.PressPullFaces': 'TG-230', 'Geometry.Solids.Rib': 'TG-236', 'Geometry.Operations.FilletSetback': 'TG-239',
  'Geometry.Solids.SweepSections': 'TG-244', 'Geometry.Hardware.ThreadOnFace': 'TG-245', 'Geometry.Operations.TrimByPlane': 'TG-246',
  'Geometry.Surfaces.BoundarySurface': 'TG-248', 'Geometry.Surfaces.SewSurfaces': 'TG-262', 'Geometry.Surfaces.StitchSurfaces': 'TG-264',
  'Geometry.Hardware.IsoThreadedRod': 'TG-272',
  'Geometry.Pipes.PortAt': 'TG-016', 'Geometry.Pipes.PipeRoute': 'TG-017', 'Geometry.Pipes.PipeReducer': 'TG-036',
  // TG-030 Cursor route and TG-038 Turn left the ribbon in batch D (All modules only)
  'Geometry.SheetMetal.Slot': 'TG-054', 'Geometry.Surfaces.InsertMesh': 'TG-125', 'Geometry.Pipes.PipePiece': 'TG-139',
  'Geometry.SheetMetal.SheetMetalFlange': 'TG-184', 'Geometry.SheetMetal.Hem': 'TG-187', 'Geometry.Solids.GuidedLoft': 'TG-215',
  'Geometry.Curves.FitCurve': 'TG-254', 'Geometry.Surfaces.PointCloudSurface': 'TG-265',
};

test('TG batch G: every tip says what to do and what you get, at least 60 characters, in glossary words', () => {
  for (const [cls, id] of Object.entries(TIPPED)) {
    const tips = tipsOf(cls);
    assert.ok(tips.length, `${id} ${cls} has a ribbon button`);
    for (const tip of tips) {
      assert.ok(tip.length >= 60, `${id} ${cls}: ${tip}`);
      assert.match(tip, /^(Click|Choose|Bind|Browse)\b/, `${id} starts with what to do: ${tip}`);
      assert.match(tip, /you get/i, `${id} says what you get: ${tip}`);
      assert.equal(glossaryProblem(tip), null, `${id}: ${tip}`);
    }
  }
  // TG-118: the hole series leads to Bolt circle; TG-201: no more "next run of material"
  assert.match(tipsOf('Geometry.Hardware.IsoHoleSeries')[0], /Bolt circle/);
  assert.doesNotMatch(tipsOf('Geometry.Operations.CutUpToNext')[0], /run of material/);
  // TG-136: the one file that is needed is named
  assert.match(tipsOf('Geometry.Import.PcbFromGerber')[0], /the one file needed/);
  // Audit SM (b7 sheet): the Base flange tip still points an open sketch to Path flange
  assert.match(tipsOf('Geometry.SheetMetal.BaseFlange')[0], /open sketch: Path flange/);
});

test('TG-262 / TG-264: Sew and Stitch each say what they make and send you to the other', () => {
  const [sew] = tipsOf('Geometry.Surfaces.SewSurfaces'), [stitch] = tipsOf('Geometry.Surfaces.StitchSurfaces');
  assert.match(sew, /one surface that may stay open/);
  assert.match(sew, /use Stitch/);
  assert.match(stitch, /one closed solid/);
  assert.match(stitch, /use Sew/);
});

// TG id -> [class, rows that must have a hint]
const HINTED = {
  'TG-099': ['CamFollower', ['followerType', 'followerRadius']],
  'TG-100': ['ExplodeSolid', ['centre', 'factor']],
  'TG-104': ['GearCoupling', ['ratio', 'driverRadius', 'followerRadius']],
  'TG-106': ['MotionLink', ['perRadian', 'ratio', 'offsetAngle', 'offsetLength']],
  'TG-107': ['ContactSet', ['solid', 'solids', 'enabled']],
  'TG-110': ['RackPinion', ['radius', 'pitchCircle']],
  'TG-111': ['ScrewJoint', ['pitch', 'hand']],
  'TG-118': ['IsoHoleSeries', ['at']],
  'TG-120': ['IsoTappedHoleSeries', ['at']],
  'TG-134': ['StockSize', ['kind', 'margin']],
  'TG-162': ['FitSectionCurve', ['plane']],
  'TG-193': ['AnglePlane', ['angle']],
  'TG-199': ['Coil', ['drive', 'place', 'height', 'diameter']],
  'TG-205': ['ExtrudeDrafted', ['angle', 'distance2', 'angle2', 'corners']],
  'TG-206': ['ExtrudeThin', ['side', 'wall2']],
  'TG-209': ['ExtrudeTwoSides', ['distance', 'distance2']],
  'TG-212': ['FeatureExtrude', ['operation', 'extent', 'draft']],
  'TG-221': ['LoftOptions', ['ruled', 'continuity', 'compatible', 'startPoint', 'startTangent', 'startDirection']],
  'TG-229': ['PipeAlongCurve', ['diameter', 'radius', 'wall']],
  'TG-230': ['PressPullFaces', ['distance', 'selector', 'at']],
  'TG-236': ['Rib', ['direction', 'side']],
  'TG-239': ['FilletSetback', ['setback', 'radius', 'at']],
  'TG-244': ['SweepSections', ['scales', 'law', 'profiles']],
  'TG-245': ['ThreadOnFace', ['size', 'detail', 'form', 'starts']],
  'TG-246': ['TrimByPlane', ['keep']],
  'TG-248': ['BoundarySurface', ['continuity', 'method', 'continuities']],
  'TG-262': ['SewSurfaces', ['surfaces', 'tolerance']],
  'TG-264': ['StitchSurfaces', ['surfaces', 'tolerance']],
  'TG-272': ['IsoThreadedRod', ['size', 'tolerance', 'chamfer', 'form']],
};

test('TG batch G: the rows the re-check named have a hint of their own', () => {
  for (const [id, [cls, rows]] of Object.entries(HINTED)) {
    const names = new Set(classRows(cls).map(row => row.name));
    for (const row of rows) {
      assert.ok(names.has(row), `${id}: ${cls} has no input ${row}`);
      assert.ok(toolPromptFor(cls, row).length > 20, `${id}: ${cls}.${row} has a hint`);
    }
  }
  // the hints added beside rows other files already gave are merged row by row: Coil keeps its axis click, Trim its plane
  assert.match(toolPromptFor('Geometry.Solids.Coil', 'axisAt'), /round face/);
  assert.match(toolPromptFor('Geometry.Solids.Coil', 'drive'), /pitch and turns/);
  assert.match(toolPromptFor('Geometry.Joints.CamFollower', 'axisAt'), /cam/);
  assert.equal(toolLabelFor('Geometry.Solids.LoftOptions', 'centreline'), 'Centreline');
  // the jargon is said in words: perRadian, setback, G1/G2, the explode factor
  assert.match(toolPromptFor('MotionLink', 'perRadian'), /for each radian/);
  assert.match(toolPromptFor('FilletSetback', 'setback'), /along each edge/);
  assert.match(toolPromptFor('BoundarySurface', 'continuity'), /G1 tangent \(no crease\)/);
  assert.match(toolPromptFor('ExplodeSolid', 'factor'), /0 leaves it in place/);
  assert.equal(toolLabelFor('MotionLink', 'perRadian'), 'Length per radian turned');
  assert.equal(toolLabelFor('ExtrudeTwoSides', 'distance2'), 'Depth side 2');
});

// What the panel shows open: the rows no group holds (a required input with no default is never folded)
const openRows = cls => { const rows = classRows(cls), grouped = groupedNames(groupsFor(cls, rows)); return rows.filter(row => !grouped.has(row.name)).map(row => row.name); };
const titles = cls => groupsFor(cls, classRows(cls)).map(group => group.title);

test('TG-205, 212, 221, 245, 272: panels with many options keep the common case and fold the rest', () => {
  assert.deepEqual(openRows('ExtrudeDrafted'), ['profile', 'plane', 'distance', 'angle', 'operation', 'targets']);
  assert.deepEqual(titles('ExtrudeDrafted'), ['Direction 2', 'Corners when widening']);
  assert.equal(groupsFor('ExtrudeDrafted', classRows('ExtrudeDrafted'))[0].optional, true);   // ticked on: unticked it writes nothing
  assert.deepEqual(openRows('FeatureExtrude'), ['solid', 'profile', 'plane', 'operation', 'extent', 'at', 'distance', 'flip']);
  assert.deepEqual(titles('FeatureExtrude'), ['Draft', 'Stop face on another body']);
  assert.deepEqual(openRows('LoftOptions'), ['profiles', 'operation', 'targets', 'centreline']);   // thin is the tick of Thin feature
  assert.deepEqual(titles('LoftOptions'), ['Selected contours', 'Skin', 'Ends', 'Thin feature']);
  assert.equal(panelGroupsFor('Geometry.Solids.LoftOptions'), null);   // its Thin feature moved here with its other groups (Audit PF-025)
  const thin = groupsFor('LoftOptions', classRows('LoftOptions')).find(group => group.title === 'Thin feature');
  assert.equal(thin.switch, 'thin');
  assert.deepEqual(openRows('ThreadOnFace'), ['solid', 'at', 'size', 'length', 'detail']);
  assert.deepEqual(titles('ThreadOnFace'), ['Thread form', 'Start and end']);
  assert.deepEqual(openRows('IsoThreadedRod'), ['axis', 'size', 'length', 'detail', 'axisSolid', 'axisAt']);
  assert.deepEqual(titles('IsoThreadedRod'), ['Thread form', 'Ends and look']);
});

test('TG-182, 199, 229, 244, 248: one size row, one list, the rest folded under a title that says what it is for', () => {
  assert.deepEqual(titles('BaseFlange'), ['Bend table', 'Sheet rules']);
  assert.ok(openRows('BaseFlange').includes('kFactor'));   // the part's K-factor stays in sight (b7 sheet test)
  assert.ok(!openRows('Coil').some(name => ['drive', 'place', 'height', 'diameter'].includes(name)));
  assert.ok(!openRows('PipeAlongCurve').includes('radius') && openRows('PipeAlongCurve').includes('diameter'));
  assert.deepEqual(titles('SweepSections'), ['Size along the path']);
  assert.ok(!openRows('SweepSections').includes('scales'));
  assert.ok(openRows('BoundarySurface').includes('continuity') && !openRows('BoundarySurface').includes('continuities'));
  // kept to their classes: other tools with a hand, form, side or radius are unchanged
  assert.deepEqual(groupsFor('Geometry.Joints.ScrewJoint', classRows('ScrewJoint')).map(group => group.id), ['limits']);
  assert.deepEqual(groupsFor('Geometry.Solids.ExtrudeThin', classRows('ExtrudeThin')), []);
});
