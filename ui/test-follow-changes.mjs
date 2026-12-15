import assert from 'node:assert/strict';
import { changedRange, newestAt } from './src/followChanges.js';

const apply = (before, after) => { const row = changedRange(before, after); return before.slice(0, row.from) + after.slice(row.from, row.toNew) + before.slice(row.toOld); };
const before = 'output A source a.b;\nsteps {\n  let A = One();\n}\n';
const after = 'output A source a.b;\noutput B source b.b;\nsteps {\n  let A = One();\n  let B = Two();\n}\n';
assert.equal(changedRange(before, before), null);
for (const [one, two] of [[before, after], [after, before], ['', 'x'], ['x', ''], ['aa', 'aaa'], ['aaa', 'aa'], ['abc', 'abd']]) assert.equal(apply(one, two), two);
assert.equal(after.slice(0, newestAt(after, changedRange(before, after)) + 1).split('\n').length, 5);   // the new step's line, not the output near the top
const gone = newestAt(before, changedRange(after, before));
assert.ok(gone >= 0 && gone <= before.length);
console.log('follow changes: ok');
