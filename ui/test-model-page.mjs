import assert from 'node:assert/strict';
import test from 'node:test';
import { existsSync, readFileSync } from 'node:fs';
import { matrixOf, pointsOf, sourceLines, stopFor, valueText } from './page/pageModel.js';

const read = name => JSON.parse(readFileSync(`page/data/${name}.json`, 'utf8'));
const rows = read('index');

test('every model of the web page is the model in the library, and says so', () => {
  for (const { name } of rows) {
    const data = read(name), file = `../model_library/${data.path}`;
    assert.ok(existsSync(file), file);
    assert.equal(data.source.replace(/\r/g, ''), readFileSync(file, 'utf8').replace(/\r/g, ''), `${name} changed since the page was baked: run ui/tools/bake_model_page.py ${name}`);
  }
});

test('every stop has its bodies, its shapes and a hot line in the text', () => {
  for (const { name } of rows) {
    const data = read(name);
    assert.equal(data.states.length, data.stops.length, name);
    assert.ok(stopFor(data) < data.stops.length);
    data.stops.forEach((values, at) => {
      assert.ok(data.states[at].length, `${name} ${valueText(values)}`);
      for (const row of data.states[at]) { assert.ok(data.shapes[row[0]] && data.colours[row[1]]); assert.equal(matrixOf(row.slice(2)).length, 16); }
      assert.equal(sourceLines(data.source, values).lines.filter(line => line.hot).length, Object.keys(values).length);
    });
  }
});

test('the first plate has the right size, and another hole makes another shape', () => {
  const data = read('FirstPlate'), [shape] = data.states[data.start], points = pointsOf(data.shapes[shape[0]]);
  const span = axis => { const list = [...points].filter((_, i) => i % 3 === axis); return Math.max(...list) - Math.min(...list); };
  [0.12, 0.04, 0.008].forEach((size, axis) => assert.ok(Math.abs(span(axis) - size) < 1e-5, `${span(axis)}`));
  assert.equal(new Set(data.states.map(state => state[0][0])).size, data.stops.length);
});
