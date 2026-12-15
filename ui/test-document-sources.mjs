// The lines of documents an answer cites, [DRW-1120@B#N-4a]: how they are read, named and what is offered under the answer.
import test from 'node:test';
import assert from 'node:assert/strict';
import { parseInline, plainText } from './src/chat/chatMarkdown.js';
import { hasGap, isGap, parameterOf, referenceLabel } from './src/chat/documentSources.js';

const row = { ref: 'DRW-1120@B#N-4a', id: 'DRW-1120', revision: 'B', anchor: 'N-4a', parameter: 'tighteningTorque' };

test('a document line in brackets is a reference; numbers, links and indexes are not', () => {
  const parts = parseInline('Keep 16 Nm [DRW-1120@B#N-4a][ISO 273@snapshot#T-1]. [2] [a](https://x.se/#b) x[a#b] [plain]');
  assert.deepEqual(parts.filter(part => part.t === 'ref').map(part => part.v), ['DRW-1120@B#N-4a', 'ISO 273@snapshot#T-1']);
  assert.equal(parts.filter(part => part.t === 'cite').length, 1);
  assert.match(plainText(parts), /\[DRW-1120@B#N-4a\]/);   // Copy and Share keep the reference
});

test('a chip names document, revision and line; the next line of the same document only its line', () => {
  assert.equal(referenceLabel(row), 'DRW-1120 B, N-4a');
  assert.equal(referenceLabel({ ...row, ref: 'DRW-1120@B#N-4b', anchor: 'N-4b' }, 'DRW-1120@B#N-4a'), 'N-4b');
  assert.equal(referenceLabel({ ...row, ref: 'DRW-1120@A#N-4a', revision: 'A' }, 'DRW-1120@B#N-4a'), 'DRW-1120 A, N-4a');   // another revision is another document
  assert.equal(referenceLabel({ ref: 'MAIL-031@snapshot', id: 'MAIL-031', revision: 'snapshot' }), 'MAIL-031');
});

test('what no document answers is set apart, and the parameter must be in the open file', () => {
  assert.equal(isGap('No document here says which screws are allowed.'), true);
  assert.equal(isGap('Nothing in the documents answers that.'), true);
  assert.equal(isGap('The document says no.'), false);
  assert.equal(hasGap('Keep 16 Nm.\n\nNo document says more.'), true);
  assert.equal(parameterOf([row], new Map([['tighteningTorque', { kind: 'parameter' }]])), 'tighteningTorque');
  assert.equal(parameterOf([row], new Map()), '');
});
