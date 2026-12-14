import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { EXPORT_FORMATS, FILE_SUFFIXES, IMPORT_ACCEPT, exportRequest, importKind, rememberSelection, currentSelection } from './src/exchangeModel.js';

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
for (const item of EXPORT_FORMATS) assert.ok(route.includes(`fmt == '${item.id}'`) || route.includes(`'${item.id}': (`) || route.includes(`fmt in ('${item.id}'`) || route.includes(`, '${item.id}')`), item.id);

// the 3D view's selection is remembered for the dialog
rememberSelection(['x', null, 'y']);
assert.deepEqual(currentSelection(), ['x', 'y']);
rememberSelection(undefined);
assert.deepEqual(currentSelection(), []);
console.log('exchange: ok');
