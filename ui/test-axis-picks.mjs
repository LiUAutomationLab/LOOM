// The axis tools take a click for their axis (tool guide audit 2026-11-21): the axisAt row is the step, one click (another moves it), with
// its own name and hint; the axis Line and the axis body wait under More.
import assert from 'node:assert/strict';
import test from 'node:test';
import { axisPickRole, pickLimitFor, pickOnlyFor, pickSnapFor } from './src/moduleCommands.js';
import { toolLabelFor, toolPromptFor } from './src/toolPrompts.js';
import { COMMAND_TABS } from './src/commandMap.js';

const FIRST = ['Geometry.Solids.Cylinder', 'Geometry.Solids.Cone', 'Geometry.Operations.RotateSolid', 'Geometry.Operations.CircularPattern', 'Geometry.Operations.CircularFeaturePattern'];
// the second round (2026-11-23): every other tool with an axis Line (Cam's is camAxis, checked on its own below)
const SECOND = ['Geometry.Solids.RectBeam', 'Geometry.Solids.Coil', 'Geometry.Operations.RevolveCut', 'Geometry.Operations.FeatureRevolve',
  'Geometry.Operations.RevolvedRib', 'Geometry.Surfaces.RevolveSurface', 'Geometry.Joints.AsBuiltJoint', 'Geometry.Joints.GearCoupling',
  'Geometry.Joints.ScrewJoint', 'Geometry.Joints.RackPinion', 'Geometry.Hardware.StandardPart', 'Geometry.Hardware.IsoFastenerStack',
  'Geometry.Hardware.IsoScrew', 'Geometry.Hardware.IsoHexBolt', 'Geometry.Hardware.IsoNut', 'Geometry.Hardware.IsoWasher', 'Geometry.Hardware.IsoThreadedRod'];
// the third round: Perpendicular plane, Spun profile, Place (Rotate joint has no ribbon button, so no tip)
const THIRD = ['Geometry.Planes.PerpendicularPlane', 'Geometry.Curves.SpunProfile', 'Geometry.Operations.PlaceSolid', 'Geometry.Joints.RotateJoint'];
const CLASSES = [...FIRST, ...SECOND, ...THIRD];

test('the axis tools ask for a click on a round face or an edge, once', () => {
  for (const name of CLASSES) {
    assert.equal(axisPickRole(name, 'axisAt'), 'step', name);
    assert.equal(axisPickRole(name, 'axis'), 'more', name);
    assert.equal(axisPickRole(name, 'axisSolid'), 'more', name);
    assert.equal(pickLimitFor(name, 'axisAt'), 1, name);
    assert.equal(pickOnlyFor(name, 'axisAt'), null, `${name}: a face or an edge`);
    assert.equal(pickSnapFor(name, 'axisAt'), null, `${name}: no snap to a corner`);
    assert.equal(toolLabelFor(name, 'axisAt'), 'Axis');
    assert.match(toolPromptFor(name, 'axisAt'), /round face|rim/);
  }
  assert.equal(axisPickRole('Geometry.Solids.RevolveProfile', 'axisAt'), null);    // other classes keep their rows
  assert.equal(pickLimitFor('Geometry.Solids.RevolveProfile', 'axisAt'), 1);        // but an axis is one click everywhere
});

test('their ribbon tips say what to click', () => {
  const commands = COMMAND_TABS.flatMap(tab => tab.panels || []).flatMap(panel => panel.commands || []);
  for (const name of CLASSES.filter(item => item !== 'Geometry.Joints.RotateJoint')) {
    const command = commands.find(row => row.class === name);
    assert.ok(command, name);
    assert.match(command.tip || '', /[Cc]lick/, `${name} tip`);
  }
});

test('a Cylinder axis click sizes it to the face or rim clicked; other tools and rows do not', async () => {
  const { fitsClickedRadius } = await import('./src/moduleCommands.js');
  assert.equal(fitsClickedRadius('Geometry.Solids.Cylinder', 'axisAt'), true);
  assert.equal(fitsClickedRadius('Geometry.Solids.Cylinder', 'axis'), false);
  assert.equal(fitsClickedRadius('Geometry.Solids.Cone', 'axisAt'), false, 'a cone has two radii: they stay as typed');
  assert.equal(fitsClickedRadius('Geometry.Operations.RotateSolid', 'axisAt'), false);
});

test('the second round keeps the hints each tool had for its other rows', () => {
  assert.match(toolPromptFor('Geometry.Solids.Coil', 'pitch'), /[Rr]ise per turn/);
  assert.match(toolPromptFor('Geometry.Solids.RectBeam', 'wall'), /solid bar/);
  assert.match(toolPromptFor('Geometry.Operations.RevolvedRib', 'points'), /free edge/);
  assert.match(toolPromptFor('Geometry.Hardware.IsoFastenerStack', 'grip'), /thickness/);
  assert.match(toolPromptFor('Geometry.Hardware.IsoScrew', 'axisAt'), /rim of the hole/);
  assert.equal(toolLabelFor('Geometry.Hardware.IsoScrew', 'axis'), 'Axis line');
});

test('Cam takes its cam axis from a click; its axis line is camAxis, under More; the follower line is a click on the follower (followerAt), its drawn line under More', () => {
  const cam = 'Geometry.Joints.CamFollower';
  assert.equal(axisPickRole(cam, 'axisAt'), 'step');
  assert.equal(axisPickRole(cam, 'camAxis'), 'more');
  assert.equal(axisPickRole(cam, 'axisSolid'), 'more');
  assert.equal(axisPickRole(cam, 'follower'), 'more');
  assert.equal(axisPickRole(cam, 'followerAt'), 'step');
  assert.equal(pickLimitFor(cam, 'followerAt'), 1);
  assert.match(toolPromptFor(cam, 'followerAt'), /Click the follower/);
  assert.equal(pickLimitFor(cam, 'axisAt'), 1);
  assert.equal(toolLabelFor(cam, 'axisAt'), 'Cam axis');
  assert.match(toolPromptFor(cam, 'axisAt'), /round face.*circular edge.*straight edge/);
  const commands = COMMAND_TABS.flatMap(tab => tab.panels || []).flatMap(panel => panel.commands || []);
  assert.match(commands.find(row => row.class === cam).tip, /[Cc]lick/);
});

test('the third round: Perpendicular plane, Spun profile, Place and Rotate joint take the axis from a click', () => {
  for (const name of THIRD) {
    assert.equal(axisPickRole(name, 'axisAt'), 'step', name);
    assert.equal(axisPickRole(name, 'axis'), 'more', name);
    assert.equal(axisPickRole(name, 'axisSolid'), 'more', name);
    assert.equal(toolLabelFor(name, 'axisAt'), 'Axis');
    assert.match(toolPromptFor(name, 'axisAt'), /round face/);
  }
  // the classes with their own click rows keep them: Plane through axis and point (solid, at) and Move copy (aboutAt) are not axisAt tools
  assert.equal(axisPickRole('Geometry.Planes.PlaneThroughAxisPoint', 'axisAt'), null);
  assert.equal(axisPickRole('Geometry.Operations.MoveCopy', 'aboutAt'), null);
});
