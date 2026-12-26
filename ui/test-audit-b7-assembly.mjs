// Design-tools audit, batch 7: the assembly rows (AS-009 .. AS-031, 2026-12-08).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const assemble = COMMAND_TABS.find(tab => tab.id === 'assemble');
const commands = label => assemble.panels.find(panel => panel.label === label).commands;

// Audit AS-028 (2026-12-08): switching contact on or off is not mistaken for making a set; a study says why it stopped
test('AS-028: contact on/off wording and the stopped-by-contact status', async () => {
  const labels = commands('Check').map(command => command.label);
  assert.ok(labels.includes('Turn all contact sets on') && labels.includes('Turn all contact sets off'));
  assert.ok(!labels.some(label => /^Enable contact sets$|^Disable contact$/.test(label)));
  const tabs = read('./src/AssemblyTabs.jsx');
  assert.match(tabs, /stopped by contact/);
  assert.match(tabs, /stopWords\(result\.stop\)/);
});

// Audit AS-029 (2026-12-08): the Positions caret lists the saved positions, each a Revert from the ribbon
test('AS-029: saved positions are Revert rows of the Positions menu', async () => {
  const { positionMembers, withPositions } = await import('./src/positionMenu.js');
  const rows = [{ name: 'Open', changes: { flapAngle: '90 deg' }, moves: {} }, { name: 'Home', changes: {}, moves: {} }, { name: 'Old', changes: {}, missing: ['gone'] }];
  const members = positionMembers(rows);
  assert.deepEqual(members.map(row => [row.label, row.planned]), [['Revert to Open', false], ['Revert to Home', true], ['Revert to Old', true]]);
  assert.equal(members[0].action, 'run:position.revert:{"name":"Open"}');
  assert.match(members[0].tip, /flapAngle → 90 deg/);
  const menu = withPositions({ group: 'Positions', members: commands('Arrange').filter(command => command.group === 'Positions') }, rows);
  assert.deepEqual(menu.members.slice(0, 2).map(row => row.label), ['Capture position', 'Revert position']);
  assert.equal(menu.members.length, 5);
  assert.equal(withPositions(menu, rows).members.length, 5);   // opened again: not listed twice
  assert.match(read('./src/Ribbon.jsx'), /withPositions\(current, found\?\.positions\)/);
});

// Audit AS-024 (2026-12-08): Assemble dialogs in plain words: no "Point output" boxes, Mate set types one row per mate, parts by name not index
test('AS-024: plain words in the Assemble dialogs and the Mate set form', async () => {
  const { readKinds, MATE_KINDS } = await import('./src/mateKinds.js');
  assert.deepEqual(readKinds('["coincident","distance"]'), ['coincident', 'distance']);
  assert.equal(readKinds('inputs.kinds'), null);   // an expression stays text
  assert.ok(MATE_KINDS.includes('flush') && MATE_KINDS.includes('insert'));
  const form = read('./src/ModuleForm.jsx');
  assert.match(form, /<MateKindsList value=\{values\.kinds/);
  assert.doesNotMatch(form, /aria-label="kinds expression"/);
  assert.doesNotMatch(read('./src/AssemblyTabs.jsx'), />Point output</);
  const { LABELS, PROMPTS } = await import('./src/toolPromptsMates.js');
  assert.equal(LABELS.MateSet.kinds, 'Mate types');
  assert.match(PROMPTS.MateSet.toParts, /0 is the fixed part/);
});

// Audit AS-026 (2026-12-08): Reach point and Motion trace take a point picked on the part, not a typed output name
test('AS-026: a picked point rides on its part', async () => {
  const tabs = read('./src/AssemblyTabs.jsx');
  assert.match(tabs, /Pick on part/);
  assert.match(tabs, /point: pointParam\(reach\.point\)/);
  assert.match(tabs, /point: pointParam\(tracePoint\)/);
  // the helpers, read out of the module text (it is JSX): a click on a part gives { mesh, at }
  const pickedPoint = new Function(`return ${/export const pickedPoint = ([\s\S]*?);\r?\n/.exec(tabs)[1]}`)();
  assert.deepEqual(pickedPoint({ objectId: 'geometry_mt_outputs.arm', point: [0.14, 0, 0.01] }), { mesh: 'geometry_mt_outputs.arm', at: [0.14, 0, 0.01] });
  assert.equal(pickedPoint({ point: [0, 0, 0] }), null);   // not on a part
});

// Audit AS-018 (2026-12-08): a joint value typed past its stop is offered "set it at the stop", where it was typed
test('AS-018: a value past a joint stop gets a fix that writes the stop', async () => {
  const { limitFix, readLimit } = await import('./src/jointLimitFix.js');
  const { applyEdits, fixesFor } = await import('./src/mtProblems.js');
  assert.deepEqual(readLimit('flap: The joint angle 120 deg is outside its limits 0 to 100 deg'), { what: 'joint angle', input: 'angle', value: 120, unit: 'deg', stop: 100 });
  assert.equal(readLimit('The slot offset -5 mm is outside its limits 0 to 40 mm').stop, 0);
  const typed = 'steps {\n    flap.angle = 120 deg; flap.angleMin = 0 deg; flap.angleMax = 100 deg;\n}';
  const fix = limitFix('The joint angle 120 deg is outside its limits 0 to 100 deg', 'flap', typed);
  assert.equal(fix.label, 'Set flap.angle to its stop (100 deg)');
  assert.match(applyEdits(typed, fix.edits), /flap\.angle = 100 deg; flap\.angleMin = 0 deg;/);
  const bound = 'parameter Angle flapAngle domain [0 deg,100 deg] default 120 deg;\n  steps {\n    flap.angle = inputs.flapAngle;\n  }';
  const viaParameter = limitFix('The joint angle 120 deg is outside its limits 0 to 100 deg', 'flap', bound);
  assert.match(applyEdits(bound, viaParameter.edits), /domain \[0 deg,100 deg\] default 100 deg;/);
  assert.equal(limitFix('The joint angle 120 deg is outside its limits 0 to 100 deg', 'gear', 'gear.angle = 2 * inputs.a;'), null);   // coupled: no one place
  const fixes = fixesFor({ source: 'build', severity: 'error', module: 'flap', message: 'The joint angle 120 deg is outside its limits 0 to 100 deg' }, { index: { lineStarts: [0] }, classes: new Map(), text: typed });
  assert.equal(fixes[0].id, 'joint-stop');
});

// Audit AS-019 (2026-12-08): a coupling's driver is chosen by joint, and the choice writes the binding
test('AS-019: couplings list the driver joints', async () => {
  const { driverChoices, isDriverPort } = await import('./src/couplingDrivers.js');
  assert.equal(isDriverPort('Geometry.Joints.GearCoupling', 'driverAngle'), true);
  assert.equal(isDriverPort('Geometry.Joints.RackPinion', 'driverOffset'), true);
  assert.equal(isDriverPort('Geometry.Joints.GearCoupling', 'ratio'), false);
  const joints = [{ name: 'crank', type: 'Angle', users: ['hinge', 'gear1'] }, { name: 'lift', type: 'Length', users: ['raise'] }];
  assert.deepEqual(driverChoices(joints, 'Angle', 'gear1'), [{ value: 'inputs.crank', label: 'crank: hinge' }]);
  assert.deepEqual(driverChoices(joints, 'Length').map(row => row.value), ['inputs.lift']);
  const form = read('./src/ModuleForm.jsx');
  assert.match(form, /\{open && driverLine\(row\)\}/);
  assert.match(read('./src/CouplingDriver.jsx'), /onCommand\?\.\('position\.list'/);
});

// Audit AS-023 (2026-12-08): the bill of materials has a column chooser, and the CSV keeps the chosen columns
test('AS-023: BOM column chooser', async () => {
  const { bomQuery, shownBom } = await import('./src/inspectReport.js');
  assert.deepEqual(bomQuery({ columns: ['item', 'quantity'] }), { columns: 'item,quantity' });
  assert.deepEqual(bomQuery({}), {});
  const bom = { header: ['item', 'group', 'quantity'], rows: [['1', 'Leg', '4']], notes: [] };
  assert.deepEqual(shownBom(bom, ['group', 'item']), { header: ['item', 'quantity'], rows: [['1', '4']], notes: [] });
  assert.match(read('./src/InspectDialog.jsx'), /shownBom\(bom, hiddenColumns\)/);
});

// Audit AS-013 (2026-12-08): the Browser says how much motion a mate leaves its part ("1 DOF left: turns about Z")
test('AS-013: degrees of freedom left by each mate, on the mate and on its part', async () => {
  const { mateFreedom, freedomTips, axisWord } = await import('./src/mateFreedom.js');
  const hinge = { name: 'hinge', class: 'Geometry.Joints.RevoluteJoint', bindings: { toNx: '0', toNy: '0', toNz: '1' } };
  assert.equal(axisWord(hinge.bindings), 'Z');
  assert.deepEqual(mateFreedom(hinge), { dof: 1, text: '1 DOF left: turns about Z' });
  assert.equal(mateFreedom({ class: 'Geometry.Joints.RigidJoint', bindings: {} }).text, '0 DOF: fixed to its parent');
  assert.equal(mateFreedom({ class: 'Geometry.Joints.Constrain', bindings: { kind: '"concentric"' } }).dof, 2);
  assert.equal(mateFreedom({ class: 'Geometry.Joints.AsBuiltJoint', bindings: { kind: '"slider"' } }).text, '1 DOF left: slides along its axis line');
  assert.equal(mateFreedom({ class: 'Geometry.Joints.MateSet', bindings: {} }), null);   // it works its own freedom out
  const tips = freedomTips([{ module: hinge, label: 'flap → base' }], row => /^(\S+) → /.exec(row.label)?.[1]);
  assert.equal(tips.get('flap'), '1 DOF left: turns about Z (hinge)');
  assert.equal(tips.get('hinge'), '1 DOF left: turns about Z');
  assert.match(read('./src/BrowserTree.jsx'), /freedomTips\(assembly\?\.mates/);
});

// Audit AS-011 (2026-12-08): one flip wording (aligned / anti-aligned), a flip arrow at the face clicked, Tab in the view flips
test('AS-011: mate flip wording, arrow and Tab', async () => {
  const { LABELS, PROMPTS } = await import('./src/toolPromptsMates.js');
  assert.match(LABELS.MateSolid.flip, /^Anti-aligned/);
  assert.match(LABELS.Constrain.flip, /^Aligned/);
  for (const name of ['MateSolid', 'RevoluteJoint', 'Constrain']) assert.match(PROMPTS[name].flip, /anti-aligned/), assert.match(PROMPTS[name].flip, /press Tab/);
  const { mateFlipFor, tabFlips, flipMeaning } = await import('./src/mateFlip.js');
  assert.equal(mateFlipFor('Geometry.Joints.Constrain'), true);
  assert.equal(mateFlipFor('Geometry.Sheet.EdgeFlange'), false);
  assert.equal(flipMeaning('Geometry.Joints.Constrain'), 'aligned');
  // Tab outside the panel's boxes flips; inside a box it moves on as usual
  const listeners = [];
  globalThis.window = { addEventListener: (type, fn) => listeners.push(fn), removeEventListener: () => {} };
  let flips = 0;
  tabFlips(() => { flips += 1; });
  const press = target => { let stopped = false; listeners[0]({ key: 'Tab', target, preventDefault: () => { stopped = true; } }); return stopped; };
  assert.equal(press({ closest: () => null }), true);
  assert.equal(press({ closest: () => ({}) }), false);
  assert.equal(flips, 1);
  delete globalThis.window;
  assert.match(read('./src/ThreeWireframe.jsx'), /flipState\?\.mate && found\.direction/);
  assert.match(read('./src/ModuleForm.jsx'), /tabFlips\(/);
});

// Audit AS-021 (2026-12-08): one Interference button with its kinds (this pose / across the range), and a way from one to the other
test('AS-021: interference now and across the range are one button', async () => {
  const kinds = commands('Check').filter(command => command.group === 'Interference').map(command => [command.kind, command.action]);
  assert.deepEqual(kinds, [['This pose', 'inspect:interference'], ['Across the range of every joint', 'motion:clashes']]);
  const run = COMMAND_TABS.find(tab => tab.id === 'sim_kinematics').panels.find(panel => panel.label === 'Interference').commands.filter(command => command.group === 'Interference');
  assert.deepEqual(run.map(command => command.action), ['motion:clashes', 'parameters:study']);
  assert.match(read('./src/AnalysisPanel.jsx'), /runAction\('motion:clashes'\)/);   // the review is a panel beside the 3D view since 2026-12-13
});

// Audit AS-016 (2026-12-08): Replace component on the ribbon asks the Browser for the selected module and the new class (module.replace)
test('AS-016: Replace component swaps the class of the selected module', async () => {
  const replace = commands('Make').find(command => command.label === 'Replace component');
  assert.equal(replace.action, 'module:replaceClass');
  const tree = read('./src/BrowserTree.jsx');
  assert.match(tree, /action === 'replaceClass'/);
  assert.match(tree, /startPartWork\(\{ mode: 'replace'/);      // a list of the parts and the mates to click again (AS-017, 2026-12-14)
  const { hintFor } = await import('./src/hints.js');
  assert.match(hintFor('noSelection', 'replaceClass'), /click the command again/);
  assert.match(hintFor('noSelection', 'rename'), /press F2/);
  assert.match(hintFor('noSelection', 'delete'), /press Delete/);
});

// Audit AS-015, one step since the gap audit of 2026-12-13: Component pattern and Mirror component are tools with a panel of their own
test('AS-015: Component pattern and Mirror component open a panel with the rows of the kind chosen', async () => {
  const arrange = commands('Arrange'), by = label => arrange.find(command => command.label === label);
  assert.equal(by('Component pattern').class, 'Geometry.Assembly.ComponentPattern');
  assert.equal(by('Mirror component').class, 'Geometry.Assembly.ComponentMirror');
  const { rowOfOtherKind } = await import('./src/kindRows.js');
  const shown = kind => ['solids', 'kind', 'count', 'dx', 'angle', 'axisAt', 'points', 'holeAt', 'skip'].filter(port => !rowOfOtherKind('Geometry.Assembly.ComponentPattern', port, { kind }));
  assert.deepEqual(shown(''), ['solids', 'kind', 'count', 'dx', 'skip'], 'a row is the first choice');
  assert.deepEqual(shown('"round"'), ['solids', 'kind', 'count', 'angle', 'axisAt', 'skip']);
  assert.deepEqual(shown('"holes"'), ['solids', 'kind', 'holeAt', 'skip']);
  assert.equal(rowOfOtherKind('Geometry.Solids.Box', 'count', {}), false, 'other tools keep every row');
  const { CONSTRUCTION_BODIES, constructionPickFor } = await import('./src/constructionInputs.js');
  assert.equal(constructionPickFor('Geometry.Assembly.ComponentPattern', 'holeAt'), 'face');
  assert.equal(CONSTRUCTION_BODIES.ComponentMirror.faceAt, 'faceSolid');
});

test('AS-015: the parts list counts the copies of a pattern and a mirror', async () => {
  const { assemblyTree } = await import('./src/assemblyTree.js');
  const part = { name: 'a', class: 'Asm.Cfg.Variant_4c6f6e67', bindings: {}, line: 1, part: true };
  const list = (cls, bindings) => assemblyTree([part, { name: 'p', class: `Geometry.Assembly.${cls}`, bindings: { solids: '[a.solid]', ...bindings }, line: 2 }], '').partsList;
  assert.deepEqual(list('ComponentPattern', { count: '4', skip: '[2]' }), [{ part: 'Cfg · Long', class: 'Asm.Cfg.Variant_4c6f6e67', count: 3 }]);
  assert.equal(list('ComponentMirror', {})[0].count, 2);
  assert.deepEqual([list('ComponentPattern', { kind: '"holes"' })[0]].map(row => [row.count, row.more]), [[1, true]], 'the holes are counted in the build');
});

// Audit AS-022 (2026-12-08): Exploded views has a Play button; its frames step the progress of an ordered explosion, else the factor
test('AS-022: exploded view play frames', async () => {
  const { explodeFrames, FACTOR_FRAMES } = await import('./src/p6/explodePlay.js');
  const ordered = explodeFrames([{ name: 'a', bindings: { step: '1' } }, { name: 'b', bindings: { step: '2' } }]);
  assert.deepEqual(ordered.map(frame => frame.a.progress), ['0', '1', '2']);
  assert.deepEqual(ordered[2], { a: { progress: '2' }, b: { progress: '2' } });
  const open = explodeFrames([{ name: 'all', bindings: { factor: '1' } }]);
  assert.equal(open.length, FACTOR_FRAMES + 1);
  assert.deepEqual([open[0].all.factor, open.at(-1).all.factor], ['0', '1']);
  assert.deepEqual(explodeFrames([]), []);
  const dialog = read('./src/p6/P6Dialogs.jsx');
  assert.match(dialog, /tools\.revert\?\.\(group\)/);
  assert.match(dialog, /'Play'/);
});

// Audit AS-012 (2026-12-08): Place on a face puts the inserted part's origin at the clicked point; Apply keeps inserting until Esc
test('AS-012: place an inserted part on a clicked face', async () => {
  const { placementAt } = await import('./src/assemblyInsert.js');
  assert.deepEqual(placementAt([0.1, 0.0255, -0.002], { angle: '90 deg', dx: '20 mm' }), { angle: '90 deg', dx: '100 mm', dy: '25.5 mm', dz: '-2 mm' });
  assert.deepEqual(placementAt(null, { dx: '20 mm' }), { dx: '20 mm' });
  const form = read('./src/ModuleForm.jsx');
  assert.match(form, /Place on a face/);
  assert.match(form, /setPlacement\(old => placementAt\(event\.detail\?\.point, old\)\)/);
  assert.match(form, /keep the command open for the next one/);
});

// Audit AS-009 (2026-12-08): Constrain's Mate type help names the insert and flush mates it now has
test('AS-009: Constrain explains insert and flush', () => {
  const prompts = read('./src/toolPromptsMates.js');
  assert.match(prompts, /insert: a rim of the part onto a rim of the parent/);
  assert.match(prompts, /flush: two flat faces side by side in one plane/);
});

// Audit AS-027 (2026-12-08): the Motion trace table shows speed and acceleration per unit of the joint
test('AS-027: motion trace shows speed and acceleration', () => {
  const tabs = read('./src/AssemblyTabs.jsx');
  assert.match(tabs, /Speed \(mm per \{result\.unit\}\)/);
  assert.match(tabs, /row\.acceleration \* 1000/);
});

// Audit AS-014 (2026-12-08): Rigid / flexible on the ribbon toggles a sub-assembly's lifted joints
test('AS-014: rigid / flexible sub-assembly', async () => {
  const command = commands('Change').find(row => row.label === 'Rigid / flexible');
  assert.equal(command.action, 'module:flexible');
  const { isFlexible } = await import('./src/componentPattern.js');
  assert.equal(isFlexible({ name: 'legs', bindings: { fold: 'inputs.legs_fold' } }), true);
  assert.equal(isFlexible({ name: 'legs', bindings: { fold: '30 deg' } }), false);
  assert.equal(isFlexible({ name: 'legs', bindings: { fold: 'inputs.fold' } }), false);
  assert.match(read('./src/BrowserTree.jsx'), /moduleTools\.run\('component\.flexible'/);
});
