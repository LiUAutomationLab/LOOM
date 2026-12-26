import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { declarationAt, indexSource, usesOfDeclarationAt } from './src/mtSymbols.js';

// Table.mt has a module `top` and an output `top` (output Solid top source steps.topWood.solid): two declarations, one name.
const table = fs.readFileSync(new URL('../tests/fixtures/removed_models/User Library/Table/SimpleTable.mt', import.meta.url), 'utf8');
const index = indexSource(table);
const at = (needle, offset = 0) => { const found = table.indexOf(needle); assert.ok(found >= 0, needle); return found + offset; };
const rename = (offset, next) => {
  let text = table;
  for (const [from, to] of usesOfDeclarationAt(index, offset).sort((a, b) => b[0] - a[0])) text = text.slice(0, from) + next + text.slice(to);
  return text;
};

test('a declaration name is that declaration, not another one with the same name', () => {
  assert.equal(declarationAt(index, at('output Solid top', 13)), 'output:top');
  assert.equal(declarationAt(index, at('PlanarQuadPlate top;', 16)), 'instance:top');
  assert.equal(declarationAt(index, at('top.ax')), 'instance:top');
  assert.equal(declarationAt(index, at('inputs.tableLength', 7)), 'value:tableLength');
  assert.equal(declarationAt(index, at('MT SimpleTable')), null);
});

test('renaming the module `top` leaves the output `top` alone, and the other way round', () => {
  const module = rename(at('PlanarQuadPlate top;', 16), 'tabletop');
  assert.ok(module.includes('module Geometry.Solids.PlanarQuadPlate tabletop;'));
  assert.ok(module.includes('tabletop.ax = 0 m;'));
  assert.ok(module.includes('output Solid top source'), 'the output keeps its name');
  const code = module.replace(/"(?:[^"\\\n]|\\.)*"|\/\/[^\n]*/g, '');       // the summary ends a sentence with "on the top."
  assert.ok(!/(?<![\w.])top\./.test(code), 'no use of the module is left behind');
  const output = rename(at('output Solid top', 13), 'tableTop');
  assert.ok(output.includes('output Solid tableTop source steps.topWood.solid;'));
  assert.ok(output.includes('module Geometry.Solids.PlanarQuadPlate top;'), 'the module keeps its name');
  assert.equal(output.split('\n').filter(line => line.includes('top.ax')).length, 1);
});

test('with `` a value is its parameter: renaming either renames both, so the file stays consistent', () => {
  for (const offset of [at('inputs.tableLength', 7), at('parameter Length tableLength', 17)]) {
    const renamed = rename(offset, 'length');
    assert.ok(renamed.includes('parameter Length length domain'));
    assert.ok(renamed.includes('inputs.length'));
    assert.ok(!renamed.includes('tableLength'), 'no use of the old name is left behind');
  }
});

test('a value line of its own and its parameter stay separate', () => {
  const text = `MT T {
  outputs {
    value Length len source parameters.size;
  }
  parameters {
    parameter Length size default 1 m;
  }
  steps {
    a.x = inputs.len;
  }
}
`;
  const own = indexSource(text);
  const uses = usesOfDeclarationAt(own, text.indexOf('inputs.len') + 7);
  assert.equal(uses.length, 2);   // the value line and its one use, not the parameter
});

test('renaming a parameter leaves a block-form input of the same name alone', () => {
  const text = `MT T {
  outputs {
    value Length width source parameters.width;
  }
  parameters {
    parameter Length width default 1 m;
  }
  steps {
    module Geometry.Solids.Box b { width = inputs.width; }
  }
}
`;
  const own = indexSource(text);
  let out = text;
  for (const [from, to] of usesOfDeclarationAt(own, text.indexOf('parameter Length width') + 17).sort((a, b) => b[0] - a[0])) out = out.slice(0, from) + 'w2' + out.slice(to);
  assert.ok(out.includes('b { width = inputs.width; }'), out);   // the value line is its own declaration, so its use stays too
  assert.ok(out.includes('parameter Length w2'));
});
