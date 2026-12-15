// The Library's Documents side: where each document is filed, and what a search keeps.
import test from 'node:test';
import assert from 'node:assert/strict';
import { documentTree, groupOf } from './src/documents/libraryDocuments.js';

const doc = (project, id, profile, document_type = '', genre = '', more = {}) => ({ project, id, name: id, title: `${id} title`, path: `${project}/${id}.mt`, profile, document_type, genre, ...more });
const rows = [doc('Pump', 'DRW-1', 'norm', 'Documents.Types.Design.AssemblyDrawing'), doc('Pump', 'CS-1', 'norm', 'Documents.Types.Standards.CompanyStandard'), doc('Pump', 'ECO-1', 'form', 'Documents.Types.Change.ChangeOrder'),
  doc('Pump', 'N-1', 'narr', '', 'note'), doc('Pump', 'M-1', 'conv'), doc('Pump', 'TR-1', 'narr'), doc('Arm', 'L-1', 'list'), doc('', 'ISO 273', 'norm')];

test('a document is filed by what it is, not only by its profile', () => {
  assert.deepEqual(rows.map(groupOf), ['drawings', 'standards', 'changes', 'notes', 'emails', 'reports', 'lists', 'standards']);
  assert.equal(groupOf({ profile: 'form' }), 'forms');
  assert.equal(groupOf({ name: 'broken', error: 'does not read' }), 'reports');   // a file that does not read is still listed
});

test('every document is listed once; the open project comes first and shared standards stand apart', () => {
  const tree = documentTree(rows, '', 'Pump');
  assert.deepEqual(tree.projects.map(row => [row.name, row.rows.length]), [['Pump', 6], ['Arm', 1]]);
  assert.deepEqual(tree.shared.map(row => row.id), ['ISO 273']);
  assert.equal(tree.projects.flatMap(row => row.groups).reduce((sum, group) => sum + group.rows.length, 0) + tree.shared.length, rows.length);
  assert.deepEqual(documentTree(rows, '', '').projects.map(row => row.name), ['Arm', 'Pump']);
});

test('a search needs every word, in the number, the title or the project', () => {
  assert.deepEqual(documentTree(rows, 'pump tr-1').projects.map(row => row.rows.map(item => item.id)), [['TR-1']]);
  assert.deepEqual(documentTree(rows, '273').shared.length, 1);
  assert.deepEqual(documentTree(rows, 'nothing'), { shared: [], projects: [] });
});
