import assert from 'node:assert/strict';
import { COMMAND_TABS } from './src/commandMap.js';

// Two buttons on one ribbon tab with the same label must do the same thing. Exchange had two "Import STEP" buttons side by side
// (a feature from a library path, and the whole-file importer) and two "Native document" buttons (import and export).
const clashes = [];
for (const tab of COMMAND_TABS) {
  const seen = new Map();
  for (const panel of tab.panels || []) for (const command of panel.commands || []) {
    if (command.shared) continue;   // another tab's button; on the Sketch tab it never shows beside the drawing tools
    const does = command.action || command.class || (command.planned ? 'planned' : '');
    const before = seen.get(command.label);
    if (before !== undefined && before !== does) clashes.push(`${tab.id}: "${command.label}" is both ${before} and ${does}`);
    if (before === undefined) seen.set(command.label, does);
  }
}
assert.deepEqual(clashes, []);
console.log('ribbon labels: ok');
