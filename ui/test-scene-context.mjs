// Right-click menus that fit the target (ui/src/sceneContext.js). Run: node test-scene-context.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bodyModules, facePlanar, outputMaker, sceneMenu, shapeRowMenu, solidOf } from './src/sceneContext.js';

const OPEN = 'User Library/Table/SimpleTable.mt';
const CHAIN = [
  { source_path: 'Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt', instance_path: 'make_output.top.plate', output_port: 'solid' },
  { source_path: 'Standard Library/Geometry/06Solids/PlanarQuadPlate.mt', instance_path: 'make_output.top', output_port: 'solid' },
  { source_path: 'Standard Library/Geometry/07Operations/AssignMaterial.mt', instance_path: 'make_output.topWood', output_port: 'solid' },
  { source_path: OPEN, instance_path: 'make_output', output_port: 'top' },
];
const ids = items => items.filter(item => !item.rule).map(item => item.id);
const allIds = items => items.filter(item => !item.rule).flatMap(item => [item.id, ...(item.id === 'more' ? ids(item.children) : [])]);   // the menu and its More rows
const find = (items, id) => items.find(item => item.id === id) || items.find(item => item.id === 'more')?.children.find(item => item.id === id);

test('the modules of the open file that made a body, newest first, and the solid a new feature reads', () => {
  assert.deepEqual(bodyModules(CHAIN, OPEN), ['topWood', 'top']);
  assert.equal(solidOf(CHAIN, OPEN), 'topWood.solid');
  const weldments = 'Standard Library/Geometry/13Weldments';      // one member of a frame: the tool takes that member, not the list (TR-009)
  const member = [{ source_path: `${weldments}/FrameMember.mt`, instance_path: 'make_output.frame.each_i[2].member', output_port: 'solid' },
    { source_path: `${weldments}/StructuralMember.mt`, instance_path: 'make_output.frame', output_port: 'members' },
    { source_path: OPEN, instance_path: 'make_output', output_port: 'frame' }];
  assert.equal(solidOf(member, OPEN), 'frame.members[2]');
  const joint = ['solid', 'solids'].map(port => ({ source_path: 'Standard Library/Geometry/14Joints/Constrain.mt', instance_path: 'make_output.seat', output_port: port }));      // a mated part is one body, not the list (DM-121)
  assert.equal(solidOf([...joint, { source_path: OPEN, instance_path: 'make_output', output_port: 'top' }], OPEN), 'seat.solid');
  assert.deepEqual(bodyModules(CHAIN, 'User Library/Other/Other.mt'), []);
});

test('a flat face and a curved one are told apart from the mesh', () => {
  // two triangles of the square z = 0, then two of a crease
  const positions = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 1, 1];
  const flat = [0, 1, 2, 0, 2, 3], bent = [4, 5, 6, 0, 1, 2];
  assert.equal(facePlanar(positions, flat, [0, 2]), true);
  assert.equal(facePlanar(positions, bent, [0, 2]), false);
});

test('empty space offers the view and model-wide commands, not body commands', () => {
  const items = sceneMenu({ kind: 'empty' }, { hidden: true });
  assert.deepEqual(ids(items).slice(0, 4), ['create-sketch', 'navigate', 'fit', 'home']);
  for (const id of ['show-all', 'origin', 'extrude', 'fillet', 'undo', 'redo']) assert.ok(ids(items).includes(id), id);
  assert.ok(!ids(items).includes('delete'));
});

test('a flat face: sketch, extrude, plane, edit the feature that made it, and the face is passed as a pick', () => {
  const target = { kind: 'face', planar: true, id: 'b1', point: [0.01, 0.02, 0.03], direction: [0, 0, 1], modules: bodyModules(CHAIN, OPEN), solid: solidOf(CHAIN, OPEN) };
  const items = sceneMenu(target, { hits: [{ id: 'b1' }, { id: 'b2', label: 'leg' }] });
  for (const id of ['select-other', 'create-sketch', 'offset-plane', 'shell', 'press-pull', 'edit-feature', 'edit-profile', 'normal-to', 'section', 'print-face',
    'appearance', 'properties', 'measure', 'save-mesh', 'delete', 'hide', 'find-browser', 'find-timeline']) assert.ok(allIds(items).includes(id), id);
  const press = find(items, 'press-pull').run;
  assert.equal(press.class, 'Geometry.Operations.PressPullFaces');
  assert.equal(press.bindings.solid, 'topWood.solid');
  assert.equal(press.bindings.at, '[Pick(0.01, 0.02, 0.03, 0, 0, 1)]');
  assert.deepEqual(items.find(item => item.id === 'edit-feature').children.map(child => child.label), ['topWood', 'top']);
  assert.equal(items.find(item => item.id === 'delete').run.name, 'topWood');
  assert.deepEqual(items.find(item => item.id === 'measure').run.target.point, [0.01, 0.02, 0.03]);
});

test('a curved face and an edge get their own menus', () => {
  const curved = ids(sceneMenu({ kind: 'face', planar: false, id: 'b1', point: [0, 0, 0], modules: ['m'], solid: 'm.solid' }));
  assert.ok(curved.includes('press-pull') && !curved.includes('create-sketch') && !curved.includes('normal-to'));
  const edge = sceneMenu({ kind: 'edge', id: 'b1', point: [0, 0, 0], direction: [1, 0, 0], modules: ['m'], solid: 'm.solid' });
  assert.deepEqual(ids(edge).slice(0, 2), ['fillet', 'chamfer']);
  assert.equal(edge[0].run.bindings.selector, '""');
});

test('no rule starts, ends or doubles a menu', () => {
  for (const target of [{ kind: 'empty' }, { kind: 'face', planar: true, point: [0, 0, 0] }, { kind: 'vertex', point: [0, 0, 0] }]) {
    const items = sceneMenu(target);
    assert.ok(!items[0].rule && !items[items.length - 1].rule);
    items.forEach((item, index) => assert.ok(!(item.rule && items[index + 1]?.rule)));
  }
});

test('a History chip: edit, group, suppress, roll the marker here and back, copy and paste', async () => {
  const { historyMenu } = await import('./src/sceneContext.js');
  const module = { name: 'boss', class: 'Geometry.Solids.ExtrudeClosedProfile' };
  const items = historyMenu(module, { selected: ['boss', 'hole'], canPaste: false });
  assert.deepEqual(ids(items), ['edit', 'edit-profile', 'rename', 'group', 'suppress', 'marker', 'find', 'copy', 'paste', 'delete']);
  assert.deepEqual(items.find(item => item.id === 'group').run.names, ['boss', 'hole']);
  assert.equal(items.find(item => item.id === 'marker').run.name, 'boss');
  assert.equal(historyMenu(module, { marker: 'boss' }).find(item => item.id === 'marker').run.name, null);
  assert.ok(items.find(item => item.id === 'paste').disabled);
  assert.equal(historyMenu({ name: 's', class: 'Geometry.Sketches.Sketch' }).find(item => item.id === 'edit').label, 'Edit Sketch');
});

test('a module written inside a loop is found for its bodies (ChessSet: clicking whitePawn in the Browser lit nothing)', () => {
  const chain = [
    { source_path: 'User Library/ChessSet/Parts/Made/Pawn.mt', instance_path: 'make_output.pawn' },
    { source_path: 'Standard Library/Geometry/07Operations/AssignMaterial.mt', instance_path: 'make_output.whitePawnWood' },
    { source_path: 'Standard Library/Geometry/07Operations/SetProperty.mt', instance_path: 'make_output.each_i[3].whitePawn.each_item[0].named' },
    { source_path: 'Standard Library/Geometry/09Assembly/Component.mt', instance_path: 'make_output.each_i[3].whitePawn' },
    { source_path: 'User Library/ChessSet/ChessSet.mt', instance_path: 'make_output' },
  ];
  assert.deepEqual(bodyModules(chain, 'User Library/ChessSet/ChessSet.mt'), ['whitePawn', 'whitePawnWood', 'pawn']);
});

// Audit PF-018 (2026-12-08): the flat-face menu had ~30 rows in one list and ran off the window. Every face, edge and corner menu keeps to about ten rows,
// the commonest first, and the rest are under More.
test('face, edge and corner menus keep to about ten rows; the rest are under More', () => {
  const at = { id: 'b1', point: [0, 0, 0], direction: [0, 0, 1], modules: ['m'], solid: 'm.solid' };
  for (const target of [{ ...at, kind: 'face', planar: true }, { ...at, kind: 'face', planar: false }, { ...at, kind: 'edge' }, { ...at, kind: 'vertex' }]) {
    const items = sceneMenu(target, { hits: [{ id: 'b1' }, { id: 'b2' }] }), rows = ids(items);
    assert.ok(rows.length <= 12, `${target.kind}${target.planar ? ' (flat)' : ''}: ${rows.length} rows`);   // ten, Select Other when bodies overlap, and More
    assert.equal(rows[rows.length - 1], 'more');
    for (const id of ['measure', 'appearance', 'hide', 'delete', 'edit-feature']) assert.ok(rows.includes(id), `${target.kind}: ${id} on the menu`);
    for (const id of ['material', 'properties', 'save-mesh', 'find-browser']) assert.ok(ids(items.at(-1).children).includes(id), `${target.kind}: ${id} under More`);
    const children = items.at(-1).children;
    assert.ok(!children[0].rule && !children.at(-1).rule && children.every((row, index) => !(row.rule && children[index + 1]?.rule)));
    assert.ok(children.every(row => row.rule || !row.children), 'More has no sub-menus of its own');
  }
  assert.deepEqual(ids(sceneMenu({ ...at, kind: 'face', planar: true })).slice(0, 3), ['create-sketch', 'press-pull', 'hole']);
});

// Audit PF-008 (2026-12-08): Select Loop and Tangent Chain from an edge's right-click, Select Loop and Tangent Faces from a face's, as the pick bar has them.
test('an edge offers Select Loop and Tangent Chain; a face Select Loop and Tangent Faces under More', () => {
  const at = { id: 'b1', point: [0, 0, 0], direction: [1, 0, 0], modules: ['m'], solid: 'm.solid' };
  const edge = sceneMenu({ ...at, kind: 'edge' });
  assert.deepEqual(find(edge, 'select-loop').run, { type: 'entity', action: 'loop' });
  assert.deepEqual(find(edge, 'tangent-chain').run, { type: 'entity', action: 'tangent' });
  assert.ok(ids(edge).includes('select-loop') && ids(edge).includes('tangent-chain'), 'on the edge menu itself, not under More');
  for (const planar of [true, false]) {
    const face = sceneMenu({ ...at, kind: 'face', planar });
    assert.deepEqual(find(face, 'select-loop').run, { type: 'entity', action: 'loop' });
    assert.deepEqual(find(face, 'tangent-faces').run, { type: 'entity', action: 'tangent' });
  }
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /run\.type==='entity'\)fire\('mt-entity-command',\{action:run\.action,at:'context'\}\)/);   // the menu row picks what was right-clicked, then grows it
  assert.match(view, /last\.kind === 'edge' && action === 'loop'/);
});

// Audit PF-019 (2026-12-08): Normal To on a flat face's menu, with its key; the sketch row and the origin plane rows say Normal To too.
test('a flat face offers Normal To (Ctrl+8): the view looks straight at it from its front', async () => {
  const items = sceneMenu({ kind: 'face', planar: true, id: 'b1', point: [0.01, 0, 0], direction: [0, 0, 1], modules: ['m'] });
  const row = find(items, 'normal-to');
  assert.equal(row.key, 'Ctrl+8');
  assert.deepEqual(row.run, { type: 'view', detail: { action: 'view:normal-to', frame: { center: [0.01, 0, 0], normal: [0, 0, 1], half: 0, front: true } } });
  const { sketchRowItems } = await import('./src/sceneContext.js');
  assert.equal(sketchRowItems({ name: 's', class: 'Geometry.Sketches.Sketch' }).find(item => item.id === 'look-at').label, 'Normal To');
});

// Audit PF-017 (2026-12-08): a picked face or edge gets a mini toolbar with the top commands of its right-click menu, run the same way.
test('the pick bar offers the top commands for the pick: Sketch, Extrude, Normal To, Hide on a flat face; Fillet, Chamfer on an edge', async () => {
  const { pickBarItems } = await import('./src/sceneContext.js');
  const flat = { kind: 'face', planar: true, id: 'b1', point: [0.01, 0, 0], direction: [0, 0, 1], modules: ['top'], solid: 'top.solid' };
  assert.deepEqual(pickBarItems(flat).map(item => item.id), ['create-sketch', 'press-pull', 'normal-to', 'hide']);
  assert.deepEqual(pickBarItems(flat).map(item => item.run), ['create-sketch', 'press-pull', 'normal-to', 'hide'].map(id => find(sceneMenu(flat), id).run));
  assert.deepEqual(pickBarItems({ ...flat, planar: false }).map(item => item.id), ['press-pull', 'hide']);
  assert.deepEqual(pickBarItems({ ...flat, kind: 'edge' }).map(item => item.id), ['fillet', 'chamfer', 'edit-feature', 'hide']);
  assert.deepEqual(pickBarItems({ ...flat, kind: 'edge', modules: ['a', 'b'] }).map(item => item.id), ['fillet', 'chamfer', 'hide']);   // several steps: the menu's sub-list, not the bar
  assert.deepEqual(pickBarItems({ kind: 'empty' }), []);
  const bar = readFileSync(new URL('./src/EntityTools.jsx', import.meta.url), 'utf8');
  assert.match(bar, /onClick=\{\(\) => onQuick\?\.\(item, quick\.target\)\}/);
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /entity\.target = sceneTargetOf\(found\)/);
  assert.match(view, /<EntityTools quickFor=\{pick =>/);
});

// Audit PF-054 (2026-12-08): a flat face's right-click runs Press Pull, so it is labelled Press Pull (once), not Extrude.
test('a flat face offers Press Pull once, under its own name, and no Extrude that runs Press Pull', () => {
  const items = sceneMenu({ kind: 'face', planar: true, id: 'b1', point: [0, 0, 0], direction: [0, 0, 1], modules: ['top'], solid: 'top.solid' });
  const rows = allIds(items).filter(id => id === 'press-pull');
  assert.equal(rows.length, 1);
  assert.equal(find(items, 'press-pull').label, 'Press Pull');
  assert.ok(!allIds(items).includes('extrude'));
});

test('a plane the file gives out can be deleted from its row: off the results, its step stays', () => {
  const source = 'outputs {\n  output Solid base source steps.base.solid;\n  output Plane plane source steps.plane_face.plane;\n  output List<Solid> parts source [steps.base.solid];\n}';
  assert.equal(outputMaker(source, 'plane'), 'plane_face');
  assert.equal(outputMaker(source, 'base'), 'base');
  assert.equal(outputMaker(source, 'parts'), '', 'a written list comes from no one step');
  assert.equal(outputMaker(source, 'lane'), '', 'a whole name, not the end of one');
  const items = shapeRowMenu({ output: 'plane', label: 'plane', maker: 'plane_face', id: 'x', visible: true });
  assert.deepEqual(items.find(row => row.key === 'Del').run, { type: 'module', action: 'remove-output', name: 'plane' });
  assert.deepEqual(items.find(row => row.id === 'edit-feature').run, { type: 'module', action: 'edit', name: 'plane_face' });
  assert.ok(!items.some(row => ['material', 'slicer', 'save-mesh'].includes(row.id)), 'nothing only a body can do');
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');
  assert.match(tree, /event\.key !== 'Delete'\) return;[^\n]*action: 'remove-output'/, 'and the Del key does the same as the menu');
});
