// The documents in the Library: what kind each one is, where it stands, and what a search keeps.
import test from 'node:test';
import assert from 'node:assert/strict';
import { documentIcon, documentKind, groupOf, placeDocuments } from './src/documents/libraryDocuments.js';

const doc = (project, id, profile, document_type = '', genre = '', more = {}) => ({ project, id, name: id, title: `${id} title`, path: `${project}/${id}.mt`, profile, document_type, genre, ...more });
const rows = [doc('Pump', 'DRW-1', 'norm', 'Documents.Types.Design.AssemblyDrawing'), doc('Pump', 'CS-1', 'norm', 'Documents.Types.Standards.CompanyStandard'), doc('Pump', 'ECO-1', 'form', 'Documents.Types.Change.ChangeOrder'),
  doc('Pump', 'N-1', 'narr', '', 'note'), doc('Pump', 'M-1', 'conv'), doc('Pump', 'TR-1', 'narr'), doc('Arm', 'L-1', 'list'), doc('', 'ISO 273', 'norm')];

test('a document is filed by what it is, not only by its profile', () => {
  assert.deepEqual(rows.map(groupOf), ['drawings', 'standards', 'changes', 'notes', 'emails', 'reports', 'lists', 'standards']);
  assert.equal(groupOf({ profile: 'form' }), 'forms');
  assert.equal(groupOf({ name: 'broken', error: 'does not read' }), 'reports');   // a file that does not read is still listed
});

test('a document stands in the folder of its project where its file is, and shared ones are left to References', () => {
  const root = { children: { 'User Library': { children: { Pump: { children: {}, entries: ['a model'], folderPath: 'User Library/Pump' } }, entries: [] } }, entries: [] };
  const at = (project, folder, id) => ({ ...doc(project, id, 'narr'), path: `User Library/${project}/${folder}/${id}.mt` });
  placeDocuments(root, [at('Pump', 'Documents', 'B'), at('Pump', 'Documents', 'A'), at('Notes', 'Documents/Released', 'C'), rows.at(-1)]);
  const { Pump, Notes } = root.children['User Library'].children;
  assert.deepEqual(Pump.children.Documents.documents.map(row => row.id), ['A', 'B']);
  assert.deepEqual(Pump.entries, ['a model']);
  assert.equal(Notes.children.Documents.children.Released.folderPath, 'User Library/Notes/Documents/Released');      // a project with only documents
  assert.deepEqual(Object.keys(root.children), ['User Library']);
});

test('a search needs every word, in the number, the title or the place', () => {
  const kept = needle => { const root = { children: {}, entries: [] }; placeDocuments(root, rows.map(row => ({ ...row, path: `User Library/${row.project}/Documents/${row.id}.mt` })), needle); return (root.children['User Library']?.children.Pump?.children.Documents.documents || []).map(row => row.id); };
  assert.deepEqual(kept('pump tr-1'), ['TR-1']);
  assert.deepEqual(kept('nothing'), []);
});

test('the kind gives the icon', () => {
  assert.deepEqual([documentKind(rows[0]), documentIcon(rows[0]), documentIcon(rows[1]), documentIcon(rows[5])], ['Drawings', 'ruler-2', 'ruler-measure', 'file-text']);
});
