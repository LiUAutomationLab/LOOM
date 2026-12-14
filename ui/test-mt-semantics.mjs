import assert from 'node:assert/strict';
import test from 'node:test';
import { indexSource } from './src/mtSymbols.js';
import { semanticRanges } from './src/mtSemantics.js';

const SOURCE = `MT Frame {
  methodSignature {
    value Length width source configuration.width;
    output List<Solid> body source algorithm.box.solid;
  }
  configuration {
    parameter Length width domain [0 m,1 m] default 0.5 m;
  }
  algorithm {
    let Length half = inputs.width / 2; // width in a comment is not coloured
    module Geometry.Solids.Box box; box.x = half; box.y = "width";
    for leg in legs { box.z = leg; }
  }
}`;

function kinds() {
  const index = indexSource(SOURCE);
  return semanticRanges(index.masked, index).map(([from, to, kind]) => [SOURCE.slice(from, to), kind, from]);
}

test('inputs you tune are marked as inputs wherever they appear', () => {
  const widths = kinds().filter(([name]) => name === 'width');
  assert.equal(widths.length, 4);   // value declaration, configuration.width, parameter declaration, inputs.width
  assert.ok(widths.every(([, kind]) => kind === 'input'));
});

test('instances and locals are marked; the class path, ports, comments, strings and undeclared names are not', () => {
  const list = kinds(), names = list.map(([name]) => name);
  // the declaration and algorithm.box stay instances; the module name that starts a binding line (box.x = ...) is the quiet prefix
  assert.deepEqual(list.filter(([name]) => name === 'box').map(([, kind]) => kind), ['instance', 'instance', 'prefix', 'prefix', 'prefix']);
  assert.deepEqual(list.filter(([name]) => name === 'half').map(([, kind]) => kind), ['local', 'local']);
  assert.equal(list.find(([name]) => name === 'body')[1], 'output');
  assert.deepEqual(list.filter(([name]) => name === 'leg').map(([, kind]) => kind), ['local', 'local']);   // a loop variable is a local
  for (const name of ['Geometry', 'Solids', 'Box', 'x', 'solid', 'legs', 'inputs']) assert.ok(!names.includes(name), name);
});

test('only the requested range is scanned', () => {
  const index = indexSource(SOURCE), start = SOURCE.indexOf('algorithm {');
  assert.ok(semanticRanges(index.masked, index, start).every(([from]) => from >= start));
});

test('a module name read on the right of = keeps its colour; only the one starting a binding line is quiet', () => {
  const text = `MT A {
  algorithm {
    module Geometry.Solids.Box sketch1;
    module Geometry.Solids.Box extrude2;
    extrude2.profile = sketch1.profile;
    if extrude2.depth == 1 { }
  }
}`;
  const index = indexSource(text);
  const marks = semanticRanges(index.masked, index).map(([from, to, kind]) => [text.slice(from, to), kind]).slice(2);
  assert.deepEqual(marks, [['extrude2', 'prefix'], ['sketch1', 'instance'], ['extrude2', 'instance']]);
});
