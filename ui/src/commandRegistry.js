// Every command that has a key: the fixed app shortcuts plus the ribbon commands. This is the list the Shortcuts
// page edits and the keyboard handler runs, so a command appears in exactly one place.
import { SHORTCUTS } from './shortcuts.js';
import { buildRibbon } from './commandMap.js';
import { normalizeChord } from './keybindings.js';
import { SKETCH_KEY_COMMANDS } from './sketch/sketchKeys.js';

const FIXED = new Set(['close']);   // Esc always closes; it cannot be rebound

// The sketch editor's keys come last, in their own scope (sketch/sketchKeys.js, audit SK-030): a ribbon button that only works in a
// sketch (`sketching`) is that sketch command, so it is listed once, under Sketch, with the sketch's key.
export function allCommands(catalog = []) {
  const rows = SHORTCUTS.filter(row => !FIXED.has(row.action)).map(row => ({ id: row.action, label: row.label, group: 'General', help: row.text, defaults: [row.keys, ...(row.also || [])].map(normalizeChord) }));
  const seen = new Set([...rows.map(row => row.id), ...SKETCH_KEY_COMMANDS.map(row => row.id)]);
  const tips = new Map();
  for (const tab of buildRibbon(catalog)) for (const panel of tab.panels) for (const command of panel.commands) {
    const id = command.action || `insert:${command.class}`;
    if (command.sketching && !tips.has(id)) tips.set(id, { help: command.tip || '', icon: command.icon || null });
    if (seen.has(id)) continue;
    seen.add(id);
    const sketchOnly = Boolean(command.sketching) && id.startsWith('sketch:');
    rows.push({ id, label: command.action ? command.label : `Insert ${command.label}`, group: sketchOnly ? 'Sketch' : `${tab.label} · ${panel.label}`, help: command.tip || command.entry?.summary || '', icon: command.icon || null, defaults: command.key ? [normalizeChord(command.key)] : [], ...(sketchOnly ? { scope: 'sketch' } : {}) });
  }
  rows.push(...SKETCH_KEY_COMMANDS.map(row => ({ id: row.id, label: row.label, group: row.group, scope: row.scope, help: tips.get(row.id)?.help || '', icon: tips.get(row.id)?.icon || null, defaults: row.defaults })));
  return rows;
}
