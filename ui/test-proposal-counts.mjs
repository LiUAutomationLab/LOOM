import assert from 'node:assert/strict';
import { openAction, proposalText, waitingIn } from './src/proposalCounts.js';

assert.equal(proposalText(0), ''); assert.equal(proposalText(undefined), '');
assert.equal(proposalText(1), '1 proposal'); assert.equal(proposalText(3), '3 proposals');
const files = { 'User Library/Rig/Rig.mt': { count: 2, newest: 'r20261212-101010-abc' }, 'User Library/Rig/library/Arm.mt': { count: 1 }, 'User Library/Rig2/Rig2.mt': { count: 5 } };
assert.equal(waitingIn(files, 'User Library/Rig'), 3, 'a folder sums its files, not those of a project whose name starts the same');
assert.equal(waitingIn(files, 'User Library/Rig/library'), 1);
assert.equal(waitingIn(files, ''), 0); assert.equal(waitingIn(undefined, 'User Library'), 0);
assert.equal(openAction(files['User Library/Rig/Rig.mt']), 'agentic:proposals:run=r20261212-101010-abc');
assert.equal(openAction({}), 'agentic:proposals');
console.log('proposal counts: ok');
