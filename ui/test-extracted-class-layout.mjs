import assert from 'node:assert/strict';
import { nodeBounds } from './src/extractedClassLayout.js';

const existing = { id: 'firstGroup', position: { x: 280, y: 400 }, data: { slots: Array(8).fill({}), outputPorts: Array(4).fill({}) } };
assert.equal(nodeBounds(existing).height, 480, 'Named output ports must contribute to group height');
console.log('Node bounds: one check passed');
