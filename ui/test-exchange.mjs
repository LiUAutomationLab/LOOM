import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { EXPORT_FORMATS, FILE_SUFFIXES, IMPORT_ACCEPT, exportRequest, importKind, importUnit, sizeText, rememberSelection, currentSelection } from './src/exchangeModel.js';
import { COMMAND_TABS, WORKSPACES } from './src/commandMap.js';

// Import: STEP goes to the assembly import, the rest to Import a file, anything else is named as unreadable
assert.equal(importKind('Bracket.STEP'), 'step');
assert.equal(importKind('a.b.stp'), 'step');
assert.equal(importKind('scan.xyz'), 'file');
assert.equal(importKind('part.IGS'), 'file');
assert.equal(importKind('notes.docx'), null);
assert.equal(importKind(''), null);
assert.ok(IMPORT_ACCEPT.includes('.step') && IMPORT_ACCEPT.includes('.stl'));

// the file kinds here are the server's (file_import.py KINDS): a suffix one side takes and the other refuses was the class of bug
const server = readFileSync(new URL('../mtstudio/studio/file_import.py', import.meta.url), 'utf8');
const kinds = /KINDS = \{([\s\S]*?)\}/.exec(server)[1];
assert.deepEqual([...kinds.matchAll(/'(\.\w+)':/g)].map(match => match[1]).sort(), [...FILE_SUFFIXES].sort());

// Export: the mt-action the dialog fires
assert.deepEqual(exportRequest({ format: 'step' }), { action: 'export:step' });
assert.deepEqual(exportRequest({ format: 'stl', stlKind: 'stlbinary', unit: 'in' }), { action: 'export:stlbinary', options: { unit: 'in' } });
assert.deepEqual(exportRequest({ format: 'stl' }), { action: 'export:stl', options: { unit: 'mm' } });
assert.deepEqual(exportRequest({ format: 'glb', scope: 'selection', selection: ['a', 'b'] }), { action: 'export:glb', only: ['a', 'b'] });
assert.ok(exportRequest({ format: 'glb', scope: 'selection', selection: [] }).error);
assert.ok(exportRequest({ format: 'stl', unit: 'furlong' }).error);
assert.ok(exportRequest({ format: 'dwg' }).error);
// every format the dialog offers is one the export route knows (geometry_export FORMATS)
const route = readFileSync(new URL('../mtstudio/kernel/geometry_export.py', import.meta.url), 'utf8');
const p6 = readFileSync(new URL('../mtstudio/kernel/geometry_make_exports.py', import.meta.url), 'utf8');   // 3MF is written there
for (const item of EXPORT_FORMATS) assert.ok(p6.includes(`'${item.id}': (`) || route.includes(`fmt == '${item.id}'`) || route.includes(`'${item.id}': (`) || route.includes(`fmt in ('${item.id}'`) || route.includes(`, '${item.id}')`), item.id);

// the 3D view's selection is remembered for the dialog
rememberSelection(['x', null, 'y']);
assert.deepEqual(currentSelection(), ['x', 'y']);
rememberSelection(undefined);
assert.deepEqual(currentSelection(), []);
// Exchange audit 2026-12-19: the unit of a file that has its own (glTF, XBF, IGES) is not asked; BREP starts in metres, as LOOM writes it
assert.deepEqual(importUnit('Plate.GLB'), { fixed: 'm', note: 'glTF is always in metres.' });
assert.equal(importUnit('a.gltf').fixed, 'm');
assert.equal(importUnit('a.xbf').fixed, 'm');
assert.equal(importUnit('a.igs').fixed, 'file');
assert.equal(importUnit('a.brep').start, 'm');
assert.equal(importUnit('a.stl').start, 'mm');
assert.equal(importUnit(undefined).start, 'mm');
// ... and the Studio agrees (file_import.py FILE_UNITS): a unit the dialog says is fixed must be fixed on the server too
const fixedThere = Object.fromEntries([.../FILE_UNITS = \{([^}]*)\}/.exec(server)[1].matchAll(/'(\.\w+)': '(\w+)'/g)].map(match => [match[1], match[2]]));
for (const end of ['.gltf', '.glb', '.xbf', '.igs', '.iges']) assert.equal(fixedThere[end], importUnit('x' + end).fixed, end);
// the size of what came in, so a wrong unit shows at once
assert.equal(sizeText([80, 50, 6]), '80 × 50 × 6 mm');
assert.equal(sizeText([1600.03, 0.08, 12.345]), '1,600 × 0.08 × 12.3 mm');
assert.equal(sizeText(null), '');
assert.ok(EXPORT_FORMATS.some(item => item.id === '3mf'));
assert.equal(importKind('scan.ply'), 'file');
assert.equal(importKind('print.3mf'), 'file');

// Exchange is dissolved: no workspace or tab of that name; its two own buttons are on Design > Insert > Output; one Import there
assert.ok(!WORKSPACES.some(space => space.id === 'exchange'));
assert.ok(!COMMAND_TABS.some(tab => tab.id === 'exchange'));
const insert = COMMAND_TABS.find(tab => tab.id === 'insert');
const output = insert.panels.find(panel => panel.label === 'Output').commands.map(command => command.class || command.action);
assert.ok(output.includes('Geometry.Operations.DivideFaces') && output.includes('Geometry.Operations.RestrictGeometry'));
assert.ok(WORKSPACES.find(space => space.id === 'design').tabs.includes('insert'));
assert.equal(insert.panels.flatMap(panel => panel.commands).find(command => command.label === 'Import a file').action, 'app:import');
// the File menu has the one Import and the one Export; a dropped mesh goes to Import, not to a notice naming a menu item that did not exist
const app = readFileSync(new URL('./src/App.jsx', import.meta.url), 'utf8');
assert.ok(app.includes("{t('Import…')}") && app.includes("{t('Export…')}"));
assert.ok(!app.includes("['step', 'Export STEP']"));
assert.ok(app.includes('setAnyOpen(dropped[0])'));
console.log('exchange: ok');
