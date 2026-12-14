// Citations in answers ([n] -> the turn's n-th tool result, module names -> the code) and how they survive Share.
import test from 'node:test';
import assert from 'node:assert/strict';
import { parseInline, plainText } from './src/chat/chatMarkdown.js';
import { citedNumbers, resultSummary, sourceNames, sourcesOf } from './src/chat/citations.js';
import { chatMarkdown } from './src/chat/exportChat.js';

test('[n] is a citation; links, indexes and code are not', () => {
  const parts = parseInline('It is 2 kg [2]. x[1] [1][3] [a](b) [1](u) `plate` [1, 4].');
  assert.deepEqual(parts.filter(part => part.t === 'cite').map(part => part.v), [[2], [1], [3], [1, 4]]);
  assert.equal(plainText(parts), 'It is 2 kg [2]. x[1] [1][3] [a](b) [1](u) plate [1, 4].');
});

test('the sources of a turn are its tool results, numbered from 1, the cited ones marked in the order cited', () => {
  const turn = { reply: 'Heavy [2], built from a box [1].\n```\n[3]\n```', observations: [
    { skill: 'inspect_model', label: 'Read the model', result: {} }, { skill: 'evaluate_model', result: { mass_kg: 3.7 } }, { skill: 'match_group', result: { error: 'x' } }] };
  assert.deepEqual(citedNumbers(turn.reply), [2, 1]);
  const sources = sourcesOf(turn);
  assert.deepEqual(sources.map(source => [source.n, source.label, source.cited, source.failed]),
    [[1, 'Read the model', true, false], [2, 'Measured the model', true, false], [3, 'Matched similar groups', false, true]]);
});

test('module and parameter names of the file are found with where they are declared', () => {
  const source = 'class A {\n  parameter Length width domain [0.001 m,1 m] default 0.2 m;\n  module Geometry.Solids.Box basePlate;\n  module Collections.Lists.Interleave<Point> web;\n}';
  const names = sourceNames(source);
  assert.equal(names.get('basePlate').kind, 'module');
  assert.equal(names.get('web').kind, 'module');
  assert.equal(names.get('width').kind, 'parameter');
  assert.equal(source.slice(names.get('width').from).trimStart().slice(0, 9), 'parameter');
  assert.equal(names.has('Box'), false);
});

test('a tool result reads as its plain values and list sizes', () => {
  assert.deepEqual(resultSummary({ mass_kg: 3.70004, size_m: [0.1, 0.2, 0.3], objects: [{}, {}], note: '' }), [['mass kg', '3.7'], ['size m', '0.1 × 0.2 × 0.3'], ['objects', '2 items']]);
  assert.deepEqual(resultSummary({ error: 'No model' }), [['Failed', 'No model']]);
  assert.deepEqual(resultSummary({ volume_m3: 2.99171e-6 }), [['volume m3', '0.000002992']]);   // small values keep their digits
});

test('Markdown export lists the cited sources under each answer', () => {
  const text = chatMarkdown({ title: 'T', turns: [{ question: 'How heavy?', reply: 'It weighs 3.7 kg [1].', observations: [{ skill: 'evaluate_model', label: 'Measure the model', result: {} }] }], date: new Date(0) });
  assert.match(text, /It weighs 3\.7 kg \[1\]\.\n\nSources: \[1\] Measure the model/);
});
