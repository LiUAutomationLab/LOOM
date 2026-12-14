import assert from 'node:assert/strict';
import { readSketch, writeSketch } from './src/sketch/sketchModel.js';

// `... at DU DV ordinate`: a dx or dy drawn as an ordinate (Dimension > Ordinate), read and written back as it was.
const rows = ['point z 0mm 0mm fixed', 'point p 30mm 10mm', 'point q -20mm 5mm', 'dim dx z p #0 at 15mm -20mm ordinate', 'dim dx z q #1 at -10mm -17.5mm ordinate', 'dim dy z p #2 at 8mm 0mm'];
const model = readSketch(rows, ['30 mm', '-20 mm', '10 mm']);
assert.equal(model.items.filter(item => item.t === 'raw').length, 0, 'every statement reads');
const dims = model.items.filter(item => item.t === 'dim');
assert.deepEqual(dims.map(item => Boolean(item.ordinate)), [true, true, false], 'the flag is read only where it is written');
assert.deepEqual(dims[0].at.map(n => Math.round(n * 1e4)), [150, -200]);
assert.deepEqual(writeSketch(model), rows, 'and written back as it was');
console.log('sketch ordinate dimensions: ok');
