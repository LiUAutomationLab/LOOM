import assert from 'node:assert/strict';
import test from 'node:test';
import { highlightMt } from './src/mtHighlight.js';

const SOURCE = 'configuration {\n  parameter Length width default 0.5 m; // half a metre\n}\nlet Length half = inputs.width / 2;\n\nmodule Geometry.Solids.Box box; box.x = cos(half);';

test('every line joins back to the text exactly', () => {
  const lines = highlightMt(SOURCE);
  assert.deepEqual(lines.map(pieces => pieces.map(([piece]) => piece).join('')), SOURCE.split('\n'));
  assert.deepEqual(highlightMt(''), [[]]);
  assert.deepEqual(highlightMt(undefined), [[]]);
});

test('pieces carry the editor classes and the meaning of declared names', () => {
  const all = highlightMt(SOURCE).flat(), cls = text => all.find(([piece]) => piece === text)?.[1];
  assert.equal(cls('configuration'), 'cm-mt-section');
  assert.equal(cls('// half a metre'), 'cm-mt-comment');
  assert.equal(cls('m'), 'cm-mt-unit');
  assert.equal(cls('cos'), 'cm-mt-function');
  assert.equal(cls('width'), 'cm-mt-variable cm-mt-sem-input');
  assert.match(cls('half'), /cm-mt-sem-local/);
  assert.match(cls('box'), /cm-mt-sem-instance/);
  assert.equal(cls('Box'), 'cm-mt-type');
});

test('the words come from the parser: block comments, model units only, none', () => {
  const all = highlightMt('/* a block\n comment */ let Length a = 3 kg + .5 mm; let Real b = none;').flat();
  const cls = text => all.find(([piece]) => piece === text)?.[1];
  assert.equal(cls('/* a block'), 'cm-mt-comment');
  assert.equal(cls(' comment */'), 'cm-mt-comment');
  assert.notEqual(cls('kg'), 'cm-mt-unit');
  assert.equal(cls('mm'), 'cm-mt-unit');
  assert.equal(cls('.5'), 'cm-mt-number');
  assert.equal(cls('none'), 'cm-mt-constant');
});
