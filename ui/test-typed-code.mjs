import assert from 'node:assert/strict';
import { EditorState } from '@codemirror/state';
import { SPEEDS, endOfWork, lineEnd, paceOf, setWaiting, typedCode, typedPieces, typedTo, waiting, writtenPieces } from './src/typedCode.js';

const before = 'output A source a.b;\nsteps {\n  let A = One();\n}\n';
const after = 'output A source a.b;\noutput B source b.b;\nsteps {\n  let A = One();\n  let B = Two();\n  let C = Six();\n}\n';
const words = (one, two) => writtenPieces(one, two).map(piece => two.slice(piece.from, piece.to));
assert.deepEqual(words(before, after), ['output B source b.b;\n', '  let B = Two();\n  let C = Six();\n']);   // two pieces: what stood between them is not typed again
assert.deepEqual(words(after, before), []);   // taken away: nothing to type
assert.deepEqual(words(before, before), []);
assert.deepEqual(words('a = 6 mm;\nb = 1;\n', 'a = 8 mm;\nb = 1;\n'), ['8']);   // a value: only the value
assert.deepEqual(words('x\n', 'x\ny'), ['y']);
assert.deepEqual(words('', 'x\ny\n'), ['x\ny\n']);
assert.deepEqual(words('a\nb\n', 'a\nc\nd\n'), ['c\nd\n']);

const pieces = writtenPieces(before, after);
assert.equal(typedPieces(pieces, after).length, 2);
assert.equal(typedPieces(pieces, after, 2).length, 1);   // the far one is just there
assert.deepEqual(typedPieces([], after), []);

const piece = pieces[1];
assert.equal(typedTo(after, piece, 0), piece.from + 2);   // the indent comes at once
assert.equal(typedTo(after, piece, 5), piece.from + 5);
assert.equal(typedTo(after, piece, 1e9), piece.to);

assert.equal(paceOf(50), SPEEDS.normal.perSecond);
assert.ok(Math.abs(20000 / paceOf(20000) - SPEEDS.normal.most / 1000) < 1e-9);   // a long step still ends in time
// the cursor that waits while the agent thinks (the user, 2026-12-13)
assert.equal(before.slice(0, endOfWork(before)), 'output A source a.b;\nsteps {\n  let A = One();');   // after the last line of the work, not after the brackets
assert.equal(endOfWork('}\n'), 2);
assert.equal(lineEnd('a = 80 mm;\nb', 4), 10);   // a digit changed: it waits at the end of that line
assert.equal(lineEnd('b = 1', 2), 5);
let state = EditorState.create({ doc: before, extensions: [typedCode] });
assert.equal(state.field(waiting), null);
state = state.update({ effects: setWaiting.of(endOfWork(before)) }).state;
state = state.update({ changes: { from: 0, insert: '// one\n' } }).state;
assert.equal(state.field(waiting), endOfWork(before) + 7);   // it stays with its line
assert.equal(state.update({ effects: setWaiting.of(null) }).state.field(waiting), null);
console.log('typed code: ok');
