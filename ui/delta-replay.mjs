// Reads replies in the shared transport as the browser does (workspaceTransport.js: hydrateWorkspace with one delta memory, the held
// replies taken when each was asked for) and writes what it ends up holding for each, so tests/test_studio_delta.py can compare the
// browser's own restore step with the reply sent whole.
//
//   node delta-replay.mjs replies.json restored.json      replies.json: [{"client": id, "reply": <body>}, ...] in the order they came
import { readFileSync, writeFileSync } from 'node:fs';
import { hydrateWorkspace, createDelta, heldReplies } from './src/workspaceTransport.js';

const [input, output] = process.argv.slice(2);
const memories = new Map();
const restored = JSON.parse(readFileSync(input, 'utf8')).map(({ client, reply }) => {
  if (!memories.has(client)) memories.set(client, createDelta());
  const delta = memories.get(client);
  return hydrateWorkspace(reply, delta, heldReplies(delta));
});
// -0 written as the string NEGATIVE_ZERO (JSON.stringify writes 0), so the test can tell it from 0: the state must be the whole reply's bit for bit
writeFileSync(output, JSON.stringify(restored, (key, value) => Object.is(value, -0) ? 'NEGATIVE_ZERO' : value));
