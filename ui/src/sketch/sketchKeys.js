// The sketch editor's keys as commands of the one key map (keybindings.js), so the Shortcuts page edits them and a profile
// (SolidWorks keys) changes them like any other key. Audit SK-030, SK-083, PF-040 (2026-12-08).
//
// A sketch key lives in its own scope ('sketch'): L is Line under a sketch and a ribbon command in the 3D view, and giving a key to a
// sketch command never takes it from a 3D one. The ids are the sketch actions the ribbon already runs (actions.js: sketch:<command>
// goes to the sketch editor), so a key, a ribbon button and the S bar run the same thing.
//
// Pure, so the editor, the Shortcuts page and the tests read one list.
import { buildKeymap, effectiveKeys, eventChord } from '../keybindings.js';

export const SKETCH_SCOPE = 'sketch';

// [command, label, default keys]. The letters are the ones the editor has always had; Coincident, Construction and Offset had no key (SK-030).
const ROWS = [
  ['line', 'Line', ['L']], ['arc', 'Arc', ['A']], ['circle', 'Circle', ['C']], ['rect', 'Rectangle', ['R']], ['spline', 'Spline', ['S']],
  ['point', 'Point', ['P']], ['dimension', 'Dimension', ['D']], ['horizontal', 'Horizontal', ['H']], ['vertical', 'Vertical', ['V']],
  ['axis', 'Centre line', ['X']], ['parallel', 'Parallel', ['I']], ['perpendicular', 'Perpendicular', ['T']], ['equal', 'Equal', ['E']],
  ['midpoint', 'Midpoint', ['M']], ['mirror', 'Mirror', ['K']], ['pattern', 'Pattern', ['Q']], ['trim', 'Trim', ['U']], ['extend', 'Extend', ['W']],
  ['fillet', 'Fillet', ['O']], ['tangent', 'Tangent', ['G']], ['ellipse', 'Ellipse', ['J']], ['polygon', 'Polygon', ['N']], ['slot', 'Slot', ['B']],
  ['coincident', 'Coincident', ['Shift+C']], ['construction-toggle', 'Construction on or off', ['Shift+X']], ['offset', 'Offset', ['Shift+O']],
  // the editor's own switches (they were fixed to Shift+G and Shift+T because G and T are relations)
  ['loupe', 'Magnifier', ['Shift+G']], ['over-geometry', 'Select over geometry', ['Shift+T']],
  ['shortcut-bar', 'S bar (shortcut ring)', ['Shift+S']],
  ['draw-construction', 'Draw as construction', ['Shift+Q']],
  ['lock-kind', 'Hold the dimension kind while placing', ['Shift+K']],      // audit SK-056: Space pans, so K (kind) with Shift; right-click does the same      // audit SK-031: the next shapes are drawn as construction
];

export const SKETCH_KEY_COMMANDS = ROWS.map(([command, label, defaults]) => ({ id: `sketch:${command}`, command, label, group: 'Sketch', scope: SKETCH_SCOPE, defaults }));

// chord -> sketch command id, with the person's overrides (the same `shortcuts.bindings` the 3D keys use).
// A key the person gave to another sketch-only ribbon command (Centre rectangle is sketch:rect:centre) counts too.
export function sketchKeymap(overrides = {}) {
  const known = new Set(SKETCH_KEY_COMMANDS.map(row => row.id));
  const extra = Object.keys(overrides || {}).filter(id => id.startsWith('sketch:') && !known.has(id)).map(id => ({ id, scope: SKETCH_SCOPE, defaults: [] }));
  return buildKeymap([...SKETCH_KEY_COMMANDS, ...extra], overrides || {}, SKETCH_SCOPE);
}

// The sketch command a key press runs ('line', 'loupe' ...), or null. A Shift chord with no key of its own still reaches its plain letter,
// as before (Shift+L draws a line), so only the chords that are bound change what Shift does.
export function sketchKeyCommand(event, keymap) {
  const chord = eventChord(event);
  if (!chord || /^(Ctrl|Alt)\+/.test(chord)) return null;
  const id = keymap.get(chord) || (chord.startsWith('Shift+') ? keymap.get(chord.slice(6)) : null);
  return id ? id.slice(7) : null;
}

// The key a sketch command has now ('Shift+K'), with the person's overrides, or '' when it has none: shown in hints (audit SK-056).
export function sketchKeyOf(command, overrides = {}) {
  const row = SKETCH_KEY_COMMANDS.find(item => item.command === command);
  return row ? effectiveKeys(row, overrides || {})[0] || '' : '';
}
