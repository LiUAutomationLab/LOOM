import test from 'node:test';
import assert from 'node:assert/strict';
import { likelyModel, modelsOf, setAbout } from './src/documents/newDocument.js';
import { documentTree } from './src/documents/libraryDocuments.js';

const ENTRIES = ['User Library/Pump/Cover.mt', 'User Library/Pump/Parts/Seal.mt', 'User Library/Pump/Documents/Spec.mt', 'User Library/Pump/Drawings/Cover.mt', 'User Library/Pump2/Cover.mt', 'Standard Library/A.mt'].map(source_path => ({ source_path }));

test('the models of one project, named as MT names them', () => {
  const models = modelsOf(ENTRIES, 'Pump');
  assert.deepEqual(models.map(row => row.name), ['Pump.Cover', 'Pump.Parts.Seal']);
  assert.deepEqual(modelsOf(ENTRIES, ''), []);
  assert.equal(likelyModel(models, 'User Library/Pump/Parts/Seal.mt'), 'Pump.Parts.Seal');
  assert.equal(likelyModel(models, 'User Library/Other/X.mt'), '');   // two to choose from: the person says which
  assert.equal(likelyModel(modelsOf(ENTRIES, 'Pump2'), ''), 'Pump2.Cover');
});

test('a document is connected to a model later, moved to another, and let go', () => {
  const source = 'MT Note {\n  descriptor { role Document; title "a } in a title"; }\n  document { paragraph "x"; }\n}\n';
  const tied = setAbout(source, 'Pump.Cover');
  assert.match(tied, /a title"; \}\n {2}about \{ object Pump\.Cover; level type; \}\n {2}document/);
  assert.equal(setAbout(tied, 'Pump.Seal'), tied.replace('Pump.Cover', 'Pump.Seal'));
  assert.equal(setAbout(tied, ''), source);
  assert.equal(setAbout(source, ''), source);
});

test('a project with no document yet is listed, so its first one can be added, but not in a search', () => {
  const rows = [{ project: 'Pump', name: 'Spec', title: 'Spec', profile: 'norm' }];
  assert.deepEqual(documentTree(rows, '', 'Valve', ['Pump', 'Valve']).projects.map(row => [row.name, row.rows.length]), [['Valve', 0], ['Pump', 1]]);
  assert.deepEqual(documentTree(rows, 'spec', '', ['Pump', 'Valve']).projects.map(row => row.name), ['Pump']);
});

test('the summary of the document stays when it is tied to another model', () => {
  const said = 'MT D {\n  descriptor { role Document; }\n  about { summary "Holds { and } and \\"quotes\\"; all of it."; object Pump.Cover; level type; }\n}\n';
  assert.equal(setAbout(said, 'Pump.Seal'), said.replace('Pump.Cover', 'Pump.Seal'));
  const none = setAbout(said, '');
  assert.match(none, /about \{ summary "Holds \{ and \} and \\"quotes\\"; all of it\."; \}/);
  assert.equal(setAbout(none, 'Pump.Cover'), said);
});
