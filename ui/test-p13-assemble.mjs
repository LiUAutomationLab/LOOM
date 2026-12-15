// P13: configurations kept in the MT file with feature, material and appearance columns; rules with a condition and an enabled flag; frame joints
// picked on faces and edges in the 3D view.
import assert from 'node:assert/strict';
import test from 'node:test';
import { activeRules, checkRules, columnModules, configurationChangeRows, configurationDiff, renamedRows, sameAsEarlier, updatedRow, variedFirst, evaluateRule, extraCell, extraColumns, setExtraCell, tableCsv, tableSource, withRow } from './src/p6/configTools.js';
import { pickEntityField, pickKeepsDirection } from './src/moduleCommands.js';

const PARAMETERS = [{ name: 'width', default: '40 mm' }, { name: 'wall', default: '2 mm' }];
const MODULES = [
  { name: 'fillet1', class: 'Geometry.Operations.FilletEdges', suppressed: false, bindings: {} },
  { name: 'mat', class: 'Geometry.Operations.AssignMaterial', suppressed: false, bindings: { material: '"Steel"' } },
  { name: 'paint', class: 'Geometry.Operations.BodyAppearance', suppressed: false, bindings: { colour: '"#d23c32"' } },
];

test('the file table wins over rows a browser kept, which are shown until moved', () => {
  const legacy = [{ name: 'Old', values: { width: '20 mm' } }];
  assert.deepEqual(tableSource({ configurations: [], configuration_rules: [] }, legacy, ['width > 0 mm']), { inFile: false, rows: legacy, rules: [{ rule: 'width > 0 mm', enabled: true }] });
  const file = { configurations: [{ name: 'Small', values: {} }], configuration_rules: [] };
  assert.equal(tableSource(file, legacy, []).inFile, true);
  assert.deepEqual(tableSource(file, legacy, []).rows, file.configurations);
  assert.deepEqual(withRow(file.configurations, ' Big ', { width: '80 mm' }).map(row => row.name), ['Small', 'Big']);
});

test('the window says what a configuration changes, which are twins, and what varies', () => {
  const rows = [{ name: 'Small', values: { length: '80 mm', width: '50 mm' } }, { name: 'Copy', values: { width: '50 mm', length: '80 mm ' } }, { name: 'Large', values: { length: '120 mm', width: '50 mm' }, features: { rib: true } }];
  const parameters = [{ name: 'width', default: '50 mm' }, { name: 'length', default: '80 mm' }];
  assert.deepEqual(configurationChangeRows(rows[0], parameters), []);
  assert.deepEqual(configurationChangeRows(rows[2], parameters, [{ name: 'rib' }]), [{ kind: 'values', name: 'length', from: '80 mm', to: '120 mm' }, { kind: 'features', name: 'rib', from: 'built', to: 'suppressed' }]);
  assert.deepEqual(configurationDiff(rows[2], parameters, [{ name: 'rib' }]), ['length → 120 mm', 'suppress rib']);
  assert.deepEqual(rows.map(row => sameAsEarlier(rows, row.name)), ['', 'Small', '']);
  assert.deepEqual(variedFirst(rows, ['width', 'length']), ['length', 'width']);
  assert.deepEqual(updatedRow(rows, 'Large', { length: '130 mm' })[2], { name: 'Large', values: { length: '130 mm' }, features: { rib: true } });   // its place and its features stay
  assert.match(renamedRows(rows, 'Copy', 'Large').error, /already/);
  assert.match(renamedRows(rows, 'Copy', '  ').error, /needs a name/);
  assert.deepEqual(renamedRows(rows, 'Copy', ' Mid ').rows.map(row => row.name), ['Small', 'Mid', 'Large']);
});

test('feature, material and appearance columns', () => {
  const rows = [{ name: 'A', values: {}, features: { fillet1: true } }, { name: 'B', values: {} }];
  const columns = extraColumns(rows, [{ kind: 'materials', module: 'mat' }]);
  assert.deepEqual(columns, [{ kind: 'features', module: 'fillet1' }, { kind: 'materials', module: 'mat' }]);
  assert.equal(extraCell(rows[0], columns[0]), 'suppressed');
  assert.equal(extraCell(rows[1], columns[0]), '');
  let next = setExtraCell(rows, 'B', columns[0], 'built');
  assert.equal(next[1].features.fillet1, false);
  next = setExtraCell(next, 'B', columns[1], 'Brass');
  assert.equal(next[1].materials.mat, 'Brass');
  next = setExtraCell(next, 'B', columns[1], '');
  assert.equal(next[1].materials, undefined);   // an empty cell is not configured
  assert.match(tableCsv(next, ['width'], columns), /^configuration,width,Suppress fillet1,Material mat\nA,,suppressed,\nB,,built,\n$/);
  assert.deepEqual(columnModules('materials', MODULES), ['mat']);
  assert.deepEqual(columnModules('appearances', MODULES), ['paint']);
  assert.equal(columnModules('features', MODULES).length, 3);
});

test('what applying a configuration changes now', () => {
  const config = { name: 'A', values: { width: '20 mm', wall: '2 mm' }, features: { fillet1: true }, materials: { mat: 'Steel' }, appearances: { paint: '#00ff00' } };
  assert.deepEqual(configurationDiff(config, PARAMETERS, MODULES), ['width → 20 mm', 'suppress fillet1', 'paint colour → #00ff00']);
  assert.deepEqual(configurationDiff({ name: 'B', values: { wall: '2 mm' } }, PARAMETERS, MODULES), []);
});

test('rules with a condition and an action, and disabled rules', () => {
  assert.equal(evaluateRule('if width > 50 mm then wall >= 3 mm', { width: 0.04, wall: 0.002 }), true);    // the condition does not hold
  assert.equal(evaluateRule('if width > 50 mm then wall >= 3 mm', { width: 0.06, wall: 0.002 }), false);
  assert.equal(evaluateRule('width > 50 mm implies wall >= 1 mm', { width: 0.06, wall: 0.002 }), true);
  assert.throws(() => evaluateRule('if width then wall >= 1 mm', { width: 0.06, wall: 0.002 }), /must compare/);
  const rules = [{ rule: 'width < 30 mm', enabled: false }, { rule: 'wall > 1 mm', enabled: true }, 'width > 0 mm'];
  assert.deepEqual(activeRules(rules), ['wall > 1 mm', 'width > 0 mm']);
  assert.equal(checkRules(rules, { values: {} }, PARAMETERS).every(row => row.ok), true);
});

test('frame joints are picked on faces and edges, setting fromEntity and toEntity; a joint origin sets snap', () => {
  for (const name of ['RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint']) {
    assert.equal(pickKeepsDirection(`Geometry.Joints.${name}`, 'fromPoint'), true, name);
    assert.equal(pickEntityField(`Geometry.Joints.${name}`, 'toPoint'), 'toEntity', name);
  }
  assert.equal(pickEntityField('Geometry.Joints.JointOrigin', 'at'), 'snap');
  assert.equal(pickEntityField('Geometry.Joints.Constrain', 'fromPoint'), 'fromEntity');
  assert.equal(pickEntityField('Geometry.Solids.Box', 'corner'), null);
});

test('the material and appearance dialogs insert an own card, a body appearance or a face appearance with opacity', async () => {
  const { paintBindings } = await import('./src/p6/paintBindings.js');
  const plain = paintBindings({ material: true, solid: 'box.solid', choice: 'Brass' });
  assert.deepEqual(plain, { class: 'Geometry.Operations.AssignMaterial', bindings: { solid: 'box.solid', material: '"Brass"' } });
  const card = paintBindings({ material: true, solid: 'box.solid', choice: 'Brass', custom: true, density: '8000', colour: '#112233', opacity: 0.5 });
  assert.deepEqual(card.bindings, { solid: 'box.solid', material: '"Brass"', density: '8000', colour: '"#112233"', opacity: '0.5' });
  const body = paintBindings({ solid: 'box.solid', colour: '#00ff00', opacity: 1 });
  assert.deepEqual(body, { class: 'Geometry.Operations.BodyAppearance', bindings: { solid: 'box.solid', colour: '"#00ff00"' } });
  const face = paintBindings({ solid: 'box.solid', point: [0.01, 0, 0.02], choice: 'Oak', fromMaterial: true, opacity: 0.4 });
  assert.equal(face.class, 'Geometry.Operations.FaceAppearance');
  assert.deepEqual(face.bindings, { solid: 'box.solid', at: '[Pick(10 mm, 0 mm, 20 mm)]', colour: '"Oak"', opacity: '0.4' });
});

test('parameters are filtered and exported', async () => {
  const { filterParameters, parametersCsv, parametersJson } = await import('./src/p6/configTools.js');
  const rows = [{ name: 'width', type: 'Length', default: '40 mm', users: ['box'] }, { name: 'tilt', type: 'Angle', default: '5 deg', users: [] }, { name: 'count', type: 'Integer', default: '3', users: ['row'] }];
  assert.deepEqual(filterParameters(rows, 'unused').map(row => row.name), ['tilt']);
  assert.deepEqual(filterParameters(rows, 'used').map(row => row.name), ['width', 'count']);
  assert.deepEqual(filterParameters(rows, 'other').map(row => row.name), ['count']);
  assert.deepEqual(filterParameters(rows, 'all', '40').map(row => row.name), ['width']);
  assert.equal(parametersCsv(rows.slice(0, 1)), 'name,type,expression,used by\nwidth,Length,40 mm,box\n');
  assert.deepEqual(JSON.parse(parametersJson(rows.slice(1, 2))), [{ name: 'tilt', type: 'Angle', expression: '5 deg', usedBy: [] }]);
});

test('mates ask for a face, hole or edge on each part (tool audit 2026-11-21): one click per side, the rows say what to click', async () => {
  const { pickLimitFor, pickOnlyFor, pickSetsFlip, pickSetsAxisEnds, typedFrameRow } = await import('./src/moduleCommands.js');
  const { toolLabelFor, toolPromptFor } = await import('./src/toolPrompts.js');
  for (const cls of ['Geometry.Assembly.MateSolid', 'Geometry.Assembly.MateSolids', 'Geometry.Joints.RigidJoint', 'Geometry.Joints.RevoluteJoint', 'Geometry.Joints.PinSlotJoint']) {
    assert.equal(pickEntityField(cls, 'fromPoint'), 'fromEntity', cls);     // a click sets face or edge
    assert.equal(pickLimitFor(cls, 'fromPoint'), 1, cls);                   // and moves on to the parent's row
    assert.equal(pickSetsFlip(cls), true, cls);                             // two faces clicked go against each other
    assert.equal(pickSetsAxisEnds(cls), true, cls);                         // two round picks: the clicks choose the way round
    assert.equal(typedFrameRow(cls, 'fromNx'), true, cls);                  // the typed axis waits under More
    assert.match(toolPromptFor(cls, 'fromPoint'), /^Click/, cls);
    assert.ok(toolLabelFor(cls, 'toPoint'), cls);
  }
  assert.equal(pickOnlyFor('Geometry.Joints.MateFaces', 'fromPoint'), 'face');
  assert.equal(pickLimitFor('Geometry.Joints.MateFaces', 'toPoint'), 1);
  assert.equal(pickLimitFor('Geometry.Joints.Constrain', 'toPoint'), 1);
  assert.equal(pickSetsFlip('Geometry.Joints.Constrain'), false);           // its flip means flush: left as typed
  assert.equal(pickSetsAxisEnds('Geometry.Joints.Constrain'), true);       // a pin into a hole: the clicked ends meet
  assert.equal(pickSetsAxisEnds('Geometry.Joints.MateFaces'), false);      // flat faces only
  assert.equal(typedFrameRow('Geometry.Joints.Constrain', 'fromNx'), false);
  assert.equal(toolLabelFor('Geometry.Joints.MateFaces', 'kind'), 'Type of mate');
  assert.equal(pickLimitFor('Geometry.Solids.Box', 'corner'), null);
  assert.equal(typedFrameRow('Geometry.Assembly.Component', 'atNz'), true);   // New component asks for its parts; the placement waits under More
  assert.equal(typedFrameRow('Geometry.Assembly.Component', 'name'), false);
});

test('Physical material lists the features that make a solid, not a plane or a point', async () => {
  const { paintableModules } = await import('./src/p6/paintBindings.js');
  const catalog = [{ class: 'Geometry.Planes.OffsetPlane', outputs: [{ name: 'plane', type: 'Plane' }] }, { class: 'Geometry.Solids.Extrude', outputs: [{ name: 'solid', type: 'Solid' }] }];
  const modules = [{ name: 'body', class: 'Geometry.Solids.Extrude' }, { name: 'P1', class: 'Geometry.Planes.OffsetPlane' }, { name: 'leg', class: 'Demo.library.Leg', outputs: [{ name: 'solid', type: 'Solid' }] },
    { name: 'off', class: 'Geometry.Solids.Extrude', suppressed: true }, { name: 'unknown', class: 'Demo.Other' }];
  assert.deepEqual(paintableModules(modules, catalog).map(row => row.name), ['body', 'leg', 'unknown']);
});
