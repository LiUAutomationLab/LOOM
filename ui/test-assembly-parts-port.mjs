// Hands-on HA-07 option C (2026-12-08): an assembly offers one `parts` port. A sub-assembly is one Components row whose parts fold out under
// it (read only), the Code view shows the generated port as a dim line, and the Assembly starter stays valid with no parts.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { assemblyPartsPort, partsPortText, subAssemblyParts } from './src/assemblyPartsPort.js';
import { assemblyTree, fromRecord } from './src/assemblyTree.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const TABLE = ['top', 'leg1', 'leg2', 'leg3', 'leg4', 'box', 'cup'];
const table = { name: 'table_assembly_1', class: 'Table.TableAssembly', bindings: {},
  outputs: [{ name: 'top', type: 'Solid' }, { name: 'parts', type: 'List<Solid>', generated: 'Assembly', members: TABLE }] };
const modules = [
  table,
  { name: 'table_assembly_1_place_parts', class: 'Geometry.Operations.PlaceSolids', bindings: { solids: 'table_assembly_1.parts', dx: '2 m' } },
  { name: 'cup_1', class: 'Table.Cup', bindings: {}, outputs: [{ name: 'solid', type: 'Solid' }] },
];

test('a sub-assembly is one Components row that names the parts it holds', () => {
  const tree = assemblyTree(modules);
  assert.deepEqual(tree.components.map(row => row.module.name), ['table_assembly_1', 'cup_1']);
  const row = tree.components[0];
  assert.deepEqual(row.parts, TABLE);
  assert.equal(row.note, 'sub-assembly · 7 parts');
  assert.equal(tree.components[1].parts, undefined);                       // a part has nothing to fold out
  assert.equal(tree.shown.has('table_assembly_1_place_parts'), false);     // its placement stays under Features
  assert.deepEqual(tree.partsList.map(item => [item.part, item.count]), [['Cup', 1], ['TableAssembly', 1]]);
});

test("the server's reading gets the same fold", () => {
  const record = { components: [{ name: 'table_assembly_1', class: 'Table.TableAssembly', state: 'free', count: 1 }], mates: [] };
  assert.deepEqual(fromRecord(record, modules).components[0].parts, TABLE);
});

test('only a generated port with members counts as a sub-assembly', () => {
  assert.equal(subAssemblyParts({ outputs: [{ name: 'parts', type: 'List<Solid>' }] }), null);     // the author's own parts list
  assert.equal(subAssemblyParts({}), null);
});

test('the Browser draws the fold under the row, read only', () => {
  const browser = read('./src/BrowserTree.jsx'), fold = read('./src/SubAssemblyParts.jsx');
  assert.match(browser, /row\.parts \? <React\.Fragment[^]*<SubAssemblyParts name=\{row\.module\.name\} parts=\{row\.parts\} \/>/);
  assert.match(fold, /aria-expanded=\{open\}/);
  assert.doesNotMatch(fold, /onDoubleClick|onContextMenu|draggable/);       // nothing to edit there
});

test('the Code view shows the generated port as a dim line after the outputs', () => {
  const text = read('../model_library/User Library/Table/TableAssembly.mt');
  const port = assemblyPartsPort(text);
  assert.deepEqual(port.members, TABLE);
  assert.match(text.slice(0, port.at), /output Solid cup source algorithm\.cupOnTop\.solid;$/);
  assert.equal(partsPortText(port.members), '// parts: top, leg1, leg2, leg3, leg4, box, cup (Assembly)');
  assert.match(read('./src/mtIntelligence.js'), /partsPortHint/);
});

test('no hint for a part, or where the author wrote their own parts output', () => {
  assert.equal(assemblyPartsPort('MT P { descriptor { role Part; } methodSignature { output Solid solid source algorithm.a.solid; } }'), null);
  assert.equal(assemblyPartsPort(read('./starters/assembly.mt')), null);
  assert.equal(assemblyPartsPort('MT A { descriptor { role Assembly; } methodSignature { // output Solid hidden source x;\n output Solid a source algorithm.a.solid; } }').members.join(), 'a');
});

test('the Assembly starter stays valid with no parts and says where the parts port comes from', () => {
  const starter = read('./starters/assembly.mt');
  assert.match(starter, /output List<Solid> parts source algorithm\.parts;/);      // a file needs one output; it goes with the first part
  assert.match(starter, /let List<Solid> parts = \[\];/);
  assert.match(starter, /The Assembly role also gives the file a `parts` port/);
  assert.match(read('./src/newFileStarters.js'), /The Assembly role also gives the file a `parts` port/);
});

// Live check 2026-12-08 (HA-07): the insert panel showed a result only for a class with one shown output, so TableAssembly went in unshown.
test('the insert panel shows the port the server names (a sub-assembly parts port)', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const showable = Boolean\(info\?\.shown\) \|\| /);
});
