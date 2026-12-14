import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { SHOWN_OUTPUT_TYPES, isShownOutput } from './src/moduleCommands.js';

// The server adds the output line (studio_commands.SHOWN_TYPES) only when the panel asks it to, and the panel asks only for the types it
// knows: when the two lists differed, an Extrude surface was inserted without being shown (2026-11-24). They must stay the same list.
test('the panel shows the same result types the server draws', () => {
  const server = fs.readFileSync(new URL('../mtstudio/studio/studio_commands.py', import.meta.url), 'utf8');
  const line = /^SHOWN_TYPES = \(([^)]*)\)/m.exec(server)?.[1];
  assert.ok(line, 'SHOWN_TYPES not found in studio_commands.py');
  assert.deepEqual([...line.matchAll(/'([^']+)'/g)].map(match => match[1]), SHOWN_OUTPUT_TYPES);
  assert.ok(isShownOutput({ type: 'Surface' }) && !isShownOutput({ type: 'Point' }));
});
