import assert from 'node:assert/strict';
import { extractedClassPosition, nodeBounds } from './src/extractedClassLayout.js';

const selected = [{ id: 'a', position: { x: 280, y: 320 } }, { id: 'b', position: { x: 280, y: 480 } }];
assert.deepEqual(extractedClassPosition(selected, ['a', 'b'], 4), { x: 280, y: 400 });
const existing = { id: 'firstGroup', position: { x: 280, y: 400 }, data: { slots: Array(8).fill({}), outputPorts: Array(4).fill({}) } };
const before = structuredClone(existing);
const position = extractedClassPosition([...selected, existing], ['a', 'b'], 12);
assert(position.y >= existing.position.y + nodeBounds(existing).height + 40);
assert.deepEqual(existing, before, 'Placement must not mutate existing group positions');
assert.equal(nodeBounds(existing).height, 480, 'Named output ports must contribute to group height');
const hidden = { ...existing, hidden: true };
assert.deepEqual(extractedClassPosition([...selected, hidden], ['a', 'b'], 4), { x: 280, y: 400 });
console.log('Extracted class placement: four checks passed');
