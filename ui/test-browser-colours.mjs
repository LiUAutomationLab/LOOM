import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_BODY_COLOUR, KIND_COLOURS, blockedModules, colourFlags, commandColour, featureKind, groupColours, moduleProblems, stoppedLine, unbuiltModules } from './src/browserColours.js';

test('each Browser colours choice turns on its parts, and an unknown value means the default', () => {
  assert.deepEqual(colourFlags('combined'), { sections: true, kinds: true, model: true });
  assert.deepEqual(colourFlags('kind'), { sections: false, kinds: true, model: false });
  assert.deepEqual(colourFlags('model'), { sections: false, kinds: false, model: true });
  assert.deepEqual(colourFlags('sections'), { sections: true, kinds: false, model: false });
  assert.deepEqual(colourFlags('off'), { sections: false, kinds: false, model: false });
  assert.deepEqual(colourFlags(undefined), colourFlags('combined'));
});

test('a feature is coloured by what its class does; a project class claims nothing', () => {
  const kinds = {
    'Geometry.Sketches.Sketch': 'sketch', 'Geometry.Profiles.RectangleProfile': 'sketch', 'Geometry.Solids.Box': 'add',
    'Geometry.Operations.Boss': 'add', 'Geometry.Boolean.BooleanUnion': 'add', 'Geometry.Boolean.BooleanDifference': 'cut',
    'Geometry.Operations.HoleSolid': 'cut', 'Geometry.Operations.FilletEdges': 'modify', 'Geometry.Operations.ShellSolid': 'modify',
    'Geometry.Operations.LinearPattern': 'pattern', 'Geometry.Operations.AssignMaterial': 'material',
    'Geometry.Points.PointXYZ': 'reference', 'Geometry.Points.PointOffset': 'reference', 'Geometry.Planes.OffsetPlane': 'reference',
    'IPhone18Pro.library.Slab': 'other', '': 'other',
    'Flatten<Point>': 'layout', 'Geometry.Points.RectangularGrid': 'layout', 'Geometry.Points.MovePoints': 'layout', 'Collections.Lists.Flatten': 'layout', 'Collections.Sequences.AffineIntegers': 'layout',
  };
  for (const [className, kind] of Object.entries(kinds)) assert.equal(featureKind(className), kind, className);
});

test('a failure on a line of this file marks the module named there; a module-prefixed note is a warning', () => {
  const modules = [{ name: 'block' }, { name: 'rounded' }, { name: 'tray' }];
  const source = ['MT Demo {', '  algorithm {',
    '    module Geometry.Operations.FilletEdges rounded; rounded.solid = block.solid; rounded.radius = 5 m;', '  }', '}'].join('\n');
  const problems = moduleProblems(modules, [
    'Unresolved inputs: User Library/P/Demo.mt:3: Fillet failed: size 5.0 is too large for an edge',
    'tray: closed profile boundary is not fully previewed or connected',
    'Unresolved inputs: User Library/Other/Other.mt:3: something else',      // another file: nothing is marked from it
    'Symmetry is retained as a geometric fact',                              // names no module
  ], 'User Library/P/Demo.mt', source);
  assert.equal(problems.get('rounded').level, 'failed');
  assert.match(problems.get('rounded').message, /Fillet failed/);
  assert.equal(problems.has('block'), false);                 // only read on that line (block.solid): it did not fail
  assert.equal(problems.get('tray').level, 'warning');
  assert.equal(problems.size, 2);
  assert.equal(moduleProblems(modules, undefined, 'x', '').size, 0);
});

test('what reads a failed module, directly or through others, is blocked; independent modules are not', () => {
  const modules = [
    { name: 'block', bindings: { length: 'inputs.length' } },
    { name: 'rounded', bindings: { solid: 'block.solid', radius: '5 m' } },
    { name: 'tray', bindings: { solid: 'rounded.solid' } },
    { name: 'drilled', bindings: { target: 'tray.solid', tool: 'pin.solid' } },
    { name: 'pin', bindings: { start: 'inputs.start' } },
    { name: 'off', suppressed: true, bindings: {} },
  ];
  const blocked = blockedModules(modules, new Map([['rounded', { level: 'failed', message: 'Fillet failed' }], ['pin', { level: 'warning', message: 'x' }]]));
  assert.deepEqual([...blocked], [['tray', 'rounded'], ['drilled', 'rounded']]);
  assert.equal(blockedModules(modules, new Map()).size, 0);
});

test('with the evaluator\'s states, every module it did not run is unbuilt, and the reason says whether it was wired', () => {
  const modules = [
    { name: 'block', bindings: {} },
    { name: 'rounded', bindings: { solid: 'block.solid' } },
    { name: 'tray', bindings: { solid: 'rounded.solid' } },
    { name: 'pin', bindings: { start: 'inputs.start' } },            // independent, but after the failure: not run either
    { name: 'off', suppressed: true, bindings: {} },
  ];
  const problems = new Map();                                       // no warning line pointed at it: the states name the failure
  const unbuilt = unbuiltModules(modules, problems, { block: 'built', rounded: 'failed' });
  assert.equal(problems.get('rounded').level, 'failed');
  assert.deepEqual(Object.fromEntries(unbuilt), { tray: { root: 'rounded', reason: 'depends' }, pin: { root: 'rounded', reason: 'stopped' } });
  // without states (an older server, or nothing failed): wiring only
  const wiredOnly = unbuiltModules(modules, new Map([['rounded', { level: 'failed', message: 'x' }]]), null);
  assert.deepEqual(Object.fromEntries(wiredOnly), { tray: { root: 'rounded', reason: 'depends' } });
  assert.equal(unbuiltModules(modules, new Map(), null).size, 0);
});

test('a Ribbon command takes the colour of the kind it inserts', () => {
  assert.equal(commandColour({ class: 'Geometry.Boolean.BooleanDifference' }), KIND_COLOURS.cut);
  assert.equal(commandColour({ action: 'sketch:line' }), KIND_COLOURS.sketch);
  assert.equal(commandColour({ action: 'view:fit' }), '');
  assert.equal(commandColour({ action: 'inspect:mass' }), KIND_COLOURS.output);   // a measurement reads the model: the report colour
  assert.equal(commandColour({ action: 'export:dxf' }), KIND_COLOURS.output);
  assert.equal(commandColour({ class: 'IPhone18Pro.library.Slab' }), '');
});

test('a body shows the colours the 3D view draws it in, and its material when it has one', () => {
  assert.deepEqual(groupColours([{ color: '#A47C48', material: 'Oak' }, { color: '#a47c48', material: 'Oak' }]), { colours: ['#a47c48'], material: 'Oak' });
  assert.deepEqual(groupColours([{}, { color: 'red' }]), { colours: [DEFAULT_BODY_COLOUR], material: '' });
  assert.deepEqual(groupColours([{ color: '#111111', material: 'A' }, { color: '#222222', material: 'B' }, { color: '#333333' }, { color: '#444444' }]),
    { colours: ['#111111', '#222222', '#333333'], material: '' });
  assert.deepEqual(groupColours([]), { colours: [], material: '' });
});

test('a check that stops the model before any module: every module is "not run", stopped at its line', () => {
  const modules = [{ name: 'block', bindings: {} }, { name: 'rounded', bindings: { solid: 'block.solid' } }];
  const at = stoppedLine(['Unresolved inputs: User Library/P/Demo.mt:20: MT compute check failed: condition'], 'User Library/P/Demo.mt');
  assert.equal(at, 'line 20');
  assert.deepEqual(Object.fromEntries(unbuiltModules(modules, new Map(), {}, at)),
    { block: { root: 'line 20', reason: 'stopped' }, rounded: { root: 'line 20', reason: 'stopped' } });
  assert.equal(stoppedLine(['nothing here'], 'User Library/P/Demo.mt'), '');
});

test('sheet metal features are coloured as adding material', () => {
  assert.equal(featureKind('Geometry.SheetMetal.BaseFlange'), 'add');
  assert.equal(featureKind('Geometry.SheetMetal.Hem'), 'add');
});
