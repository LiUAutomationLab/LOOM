import assert from 'node:assert/strict';
import test from 'node:test';
import { commandTitle, missingInputs, needsReason, writesPreview } from './src/commandHints.js';
import { addPick, parseDirectedPicks, pickToken, pointFieldKind, suggestionsFor } from './src/moduleCommands.js';

const solidIn = { name: 'solid', type: 'Solid', required: true };
const fillet = { class: 'Geometry.Operations.FilletEdges', summary: 'Rounds edges.', inputs: [solidIn, { name: 'radius', type: 'Length', required: false }] };
const cylinder = { class: 'Geometry.Solids.Cylinder', summary: 'A cylinder.', inputs: [{ name: 'axis', type: 'Line', required: true }] };
const catalog = [{ class: 'Geometry.Solids.Box', outputs: [{ name: 'solid', type: 'Solid' }] }];

test('a command lights up only when the model can fill each required input of a type we are sure about', () => {
  assert.deepEqual(missingInputs(fillet, suggestionsFor([], catalog, [])), ['Solid']);                 // an empty model has no solid
  assert.deepEqual(missingInputs(fillet, suggestionsFor([{ name: 'block', class: 'Geometry.Solids.Box' }], catalog, [])), []);
  assert.deepEqual(missingInputs(cylinder, suggestionsFor([], catalog, [])), []);                       // the origin's axes always fill a Line
  assert.deepEqual(missingInputs({ inputs: [{ name: 'n', type: 'List<Solid>', required: true }] }, []), []);   // unsure types never dim
  assert.deepEqual(missingInputs({ inputs: [{ name: 'p', type: 'ClosedProfile', required: true }] }, []), ['ClosedProfile']);
  assert.deepEqual(missingInputs(undefined, []), []);
});

test('the reason names what is missing and how to get it', () => {
  assert.equal(needsReason(['Solid']), 'Needs a solid: make one first (Box, Extrude, ...)');
  assert.equal(needsReason(['Solid', 'Plane']), 'Needs a solid and a plane: make one first (Box, Extrude, ...)');
  assert.equal(needsReason([]), '');
});

// Hands-on HS-07 (2026-12-08): Hem, Jog, Gusset, ... said "Needs a solid: make one first (Box, Ex...)"; they need a sheet.
test('a sheet-metal feature needs a sheet, made with a Base flange, not any solid', () => {
  const hem = { class: 'Geometry.SheetMetal.Hem', summary: 'Folds an edge back.', inputs: [{ name: 'sheet', type: 'Solid', required: true }, { name: 'at', type: 'List<Point>', required: true }] };
  assert.deepEqual(missingInputs(hem, suggestionsFor([], catalog, [])), ['Sheet']);
  assert.equal(needsReason(['Sheet']), 'Needs a sheet: make a Base flange first');
  const title = commandTitle({ label: 'Hem', class: hem.class, entry: hem }, suggestionsFor([], catalog, []));
  assert.match(title, /Needs a sheet: make a Base flange first/);
  assert.doesNotMatch(title, /Needs a solid/);
  assert.deepEqual(missingInputs(fillet, suggestionsFor([], catalog, [])), ['Solid']);   // a plain solid input still asks for a solid
  // a command with both a sheet and a solid names both
  assert.deepEqual(missingInputs({ inputs: [{ name: 'sheet', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }] }, []), ['Sheet', 'Solid']);
});

test('the tooltip shows the MT the button will write, with the same values the form pre-fills', () => {
  const block = [{ name: 'block', class: 'Geometry.Solids.Box' }];
  const title = commandTitle({ label: 'Fillet', key: 'f', class: fillet.class, entry: fillet }, suggestionsFor(block, catalog, []));
  assert.match(title, /^Fillet \(F\): Rounds edges\./);
  assert.match(title, /Writes:\nmodule Geometry\.Operations\.FilletEdges filletEdges;\nfilletEdges\.solid = block\.solid;$/);
  const empty = commandTitle({ label: 'Fillet', class: fillet.class, entry: fillet }, suggestionsFor([], catalog, []));
  assert.match(empty, /Needs a solid/);
  assert.equal(commandTitle({ label: 'Parameters', key: 'p', tip: 'Open them.' }, []), 'Parameters (P): Open them.');   // an action has nothing to write
  const axis = commandTitle({ label: 'Cylinder', class: cylinder.class, entry: cylinder }, suggestionsFor([], catalog, []));
  assert.match(axis, /cylinder\.axis = z_axis\.line;/);   // a point-only model still gets a working cylinder
  assert.match(axis, /\/\/ Origin\.Z: a 1 m line from the origin along Z/);
});

test('the preview skips empty inputs and honours a chosen name', () => {
  assert.equal(writesPreview('Geometry.Solids.Box', { width: '40 mm', height: ' ' }, 'plate'), 'module Geometry.Solids.Box plate;\nplate.width = 40 mm;');
});

test('a point picked in the 3D view is written as Pick(x, y, z) and added to a list field, or replaces a single point field', () => {
  assert.equal(pickToken([0.02, -0, 0.0100000004]), 'Pick(0.02, 0, 0.01)');
  assert.equal(pointFieldKind('List<Point>'), 'list');
  assert.equal(pointFieldKind('Point'), 'single');
  assert.equal(pointFieldKind('Length'), null);
  assert.equal(addPick('', 'List<Point>', [0.02, 0, 0]), '[Pick(0.02, 0, 0)]');
  assert.equal(addPick('[]', 'List<Point>', [0.02, 0, 0]), '[Pick(0.02, 0, 0)]');
  assert.equal(addPick('[Pick(0.02, 0, 0)]', 'List<Point>', [0, 0.01, 0]), '[Pick(0.02, 0, 0), Pick(0, 0.01, 0)]');
  assert.equal(addPick('[a.point]', 'List<Point>', [1, 2, 3]), '[a.point, Pick(1, 2, 3)]');
  assert.equal(addPick('route.points', 'List<Point>', [1, 2, 3]), null);   // an expression from another module is not overwritten
  assert.equal(addPick('a.point', 'Point', [1, 2, 3]), 'Pick(1, 2, 3)');
  // the picks of an at field, when the whole field is directed picks
  assert.deepEqual(parseDirectedPicks('[Pick(0.02, 0, 0.02, 0, 0, 1)]'), [{ point: [0.02, 0, 0.02], direction: [0, 0, 1] }]);
  assert.deepEqual(parseDirectedPicks('[Pick(0.02, 0, 0.02, 0, 0, 1), Pick(0, 0.01, 0, 0, -0.7071, 0.7071)]').map(p => p.direction), [[0, 0, 1], [0, -0.7071, 0.7071]]);
  assert.equal(parseDirectedPicks('[Pick(0.02, 0, 0.02)]'), null);   // no direction
  assert.equal(parseDirectedPicks('[Pick(0.02, 0, 0.02, 0, 0, 1), a.point]'), null);   // one entry is something else
  assert.equal(parseDirectedPicks('route.points'), null);
  assert.equal(parseDirectedPicks(''), null);
  // a face or edge pick carries the direction there
  assert.equal(pickToken([0.02, 0, 0.02], [0, 0, 1]), 'Pick(0.02, 0, 0.02, 0, 0, 1)');
  assert.equal(pickToken([0.02, 0, 0.02], [0, -0.70710678, 0.70710678]), 'Pick(0.02, 0, 0.02, 0, -0.7071, 0.7071)');
  assert.equal(addPick('[Pick(0.02, 0, 0)]', 'List<Point>', [0, 0.01, 0], [0, 1, 0]), '[Pick(0.02, 0, 0), Pick(0, 0.01, 0, 0, 1, 0)]');
});

test('the preview shows each Pick as the point module it becomes, with where it is in millimetres', () => {
  const text = writesPreview('Geometry.Operations.PressPullFaces', { solid: 'block.solid', at: '[Pick(0.02, 0.02, 0.02), Pick(0, 0.0105, 0)]' }, 'moved');
  assert.match(text, /moved\.at = \[pick\.point, pick_2\.point\];/);
  assert.match(text, /\/\/ pick: a point picked at 20, 20, 20 mm/);
  assert.match(text, /\/\/ pick_2: a point picked at 0, 10\.5, 0 mm/);
});
