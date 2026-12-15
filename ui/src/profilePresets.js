import { BY_ID, clean, defaultValues } from './settings.js';
import { bind } from './keybindings.js';

// Ready-made profiles, next to the ones you save (settings.js: profiles). Each one is a few settings that go together; applying it
// changes only those and leaves everything else as it is. They show in Ctrl+K as "Profile: ..." and under Preferences > General.
//   Default        the look and keys back to how the app comes
//   SolidWorks keys  X, E and V pick faces, edges and corners as they do in SolidWorks
//   Teaching       larger interface and code, labelled buttons: for a projector or a lecture hall
//   Laptop         smaller interface and code, icons only, no minimap: more model on a small screen

const LOOK = {
  Teaching: { 'appearance.scale': '125', 'appearance.codeSize': 'large', 'layout.toolbarLabels': 'labels', 'layout.keyHints': true, 'layout.nav.size': 'regular', 'appearance.minimap': false },
  Laptop: { 'appearance.scale': '90', 'appearance.codeSize': 'small', 'layout.toolbarLabels': 'icons', 'layout.nav.size': 'compact', 'appearance.minimap': false },
};

export const PRESETS = [
  { name: 'Default', note: 'The look and the keys the app comes with.', kind: 'default' },
  { name: 'SolidWorks keys', note: 'The keys of SolidWorks', about: 'X, E and V pick faces, edges and corners; S opens the S bar; F fits; Ctrl+1 to Ctrl+8 are the views; in a sketch T is Select over geometry and G the magnifier. Mirror, Extrude, Show/hide, Fillet, Perpendicular and Tangent lose those letters.', kind: 'keys' },
  { name: 'Teaching', note: 'Larger interface and code, labelled buttons, no minimap: for a projector.', kind: 'look', values: LOOK.Teaching },
  { name: 'Laptop', note: 'Smaller interface and code, icons only, no minimap: more model on a small screen.', kind: 'look', values: LOOK.Laptop },
];

// [command, key, replace]: replace takes the command's own keys away (X is no longer Shift+F's twin); without it the key is added, so 1 to 4
// and F6 still work. Audit PF-040, SK-083 (2026-12-08): the views, Fit, the S bar, and the sketch's T and G, as SolidWorks has them.
// Ctrl+1 to Ctrl+8 may be kept by a browser for its tabs; in the app window they reach the view.
const SOLIDWORKS = [['pickmode:face', 'X', true], ['pickmode:edge', 'E', true], ['pickmode:vertex', 'V', true],
  ['view:front', 'Ctrl+1'], ['view:back', 'Ctrl+2'], ['view:left', 'Ctrl+3'], ['view:right', 'Ctrl+4'], ['view:top', 'Ctrl+5'], ['view:bottom', 'Ctrl+6'], ['view:iso', 'Ctrl+7'],
  ['fit', 'F'], ['shortcut-bar', 'S', true],
  ['sketch:over-geometry', 'T', true], ['sketch:loupe', 'G', true], ['sketch:shortcut-bar', 'S', true]];

// The values a preset sets, for `commands` (the full list the keys page edits, commandRegistry.allCommands) and the current key overrides.
// Only settings that exist and accept the value are returned.
export function presetValues(preset, { commands = [], current = {} } = {}) {
  const base = defaultValues(), out = {};
  const take = (id, value) => { const row = BY_ID.get(id); if (row && row.scope === 'profile' && clean(row, value) !== undefined) out[id] = clean(row, value); };
  if (preset.kind === 'default') {
    for (const id of [...new Set(Object.values(LOOK).flatMap(values => Object.keys(values)))]) take(id, base[id]);
    take('shortcuts.bindings', {});
  } else if (preset.kind === 'look') {
    for (const [id, value] of Object.entries(preset.values)) take(id, value);
  } else if (preset.kind === 'keys') {
    let overrides = { ...(current['shortcuts.bindings'] || {}) };
    for (const [id, chord, replace] of SOLIDWORKS) if (commands.some(command => command.id === id)) overrides = bind(commands, overrides, id, chord, { replace: Boolean(replace) });
    take('shortcuts.bindings', overrides);
  }
  return out;
}

// What the palette and the Preferences list show: the ready-made ones, then the saved ones (a saved one with a ready-made one's name wins).
export function profileList({ saved = [], commands = [], current = {} } = {}) {
  const rows = PRESETS.filter(preset => !saved.some(profile => profile.name === preset.name)).map(preset => ({ name: preset.name, note: preset.note, builtIn: true, values: presetValues(preset, { commands, current }) }));
  return [...rows, ...saved.map(profile => ({ name: profile.name, note: 'Saved by you.', builtIn: false, values: profile.values }))];
}
