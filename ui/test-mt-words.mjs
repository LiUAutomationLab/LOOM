// The section words of 2026-12-14: a file with the new words and one with the older ones read the same in the editor.
import assert from 'node:assert/strict';
import test from 'node:test';
import { everyParameterIsAnInput, sectionId, wordOf } from './src/mtWords.js';
import { extractParameter, indexSource, localDiagnostics, resolveAt, usesOfDeclarationAt } from './src/mtSymbols.js';
import { usesByDeclaration, unusedDeclarations } from './src/mtEfficiency.js';
import { semanticRanges } from './src/mtSemantics.js';
import { assemblyPartsPort } from './src/assemblyPartsPort.js';

const NEW = `MT Plate {
  descriptor { role Assembly; usage Template; }
  about { summary "A plate."; }
  outputs {
    output Solid plate source steps.base.solid;
  }
  parameters {
    parameter Length width default 60 mm;
    parameter Length half default parameters.width / 2;
  }
  steps {
    module Geometry.Solids.Box base;
      base.sizeX = inputs.width;
      base.sizeY = inputs.half;
      base.sizeZ = 5 mm;
  }
}
`;
const OLD = NEW.replace('about {', 'naturalLanguage {').replace('outputs {', 'methodSignature {\n    values configuration;').replace('steps.base', 'algorithm.base')
  .replace('parameters {', 'configuration {').replace('parameters.width', 'configuration.width').replace('steps {', 'algorithm {');

test('both words give the same sections, inputs, uses and colours', () => {
  const [now, old] = [NEW, OLD].map(indexSource);
  assert.deepEqual(now.sections.map(row => row.name), ['descriptor', 'about', 'outputs', 'parameters', 'steps']);
  assert.deepEqual(now.sections.map(row => row.id), old.sections.map(row => row.id));
  for (const [text, index] of [[NEW, now], [OLD, old]]) {
    assert.deepEqual([...index.values.keys()], ['width', 'half']);
    assert.deepEqual(localDiagnostics(text, index, new Map()), []);
    assert.deepEqual(unusedDeclarations(index), []);
    assert.equal(usesOfDeclarationAt(index, text.indexOf('width default') + 1).length, 3);
    const at = text.indexOf('.base.solid') + 2;
    assert.equal(resolveAt(text, at, index, new Map())?.kind, 'instance');
    assert.equal(usesByDeclaration(index).get('instance:base').length, 4);
    assert.deepEqual(assemblyPartsPort(text).members, ['plate']);
  }
  assert.deepEqual(semanticRanges(now.masked, now).map(row => row[2]), semanticRanges(old.masked, old).map(row => row[2]));
});

test('a length becomes a parameter: one line in the new form, a value line only where an older file needs it', () => {
  const at = NEW.indexOf('5 mm'), change = extractParameter(NEW, at, at + 4, 'thick');
  assert.equal(change.changes.length, 2);
  const bare = OLD.replace('    values configuration;\n', ''), from = bare.indexOf('5 mm');
  assert.ok(extractParameter(bare, from, from + 4, 'thick').changes.some(row => row.insert.includes('value Length thick source parameters.thick;')));
});

test('ids and words', () => {
  assert.equal(sectionId('steps'), 'algorithm');
  assert.equal(sectionId('constructor'), 'constructor');
  assert.equal(wordOf('algorithm.base.sizeX'), 'steps.base.sizeX');
  assert.equal(wordOf('geometry.p1'), 'geometry.p1');
  assert.equal(everyParameterIsAnInput('methodSignature { output Solid a; }'), false);
});
