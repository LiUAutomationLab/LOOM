// How the bodies of a model are shown, apart from the camera: hidden, faded, and a colour for this picture only (gap audit AS-146). A named view
// keeps it and gives it back (namedViews.js). The 3D view of each open model registers how to read and set its own.
const stores = new Map();
export const registerDisplay = (path, store) => { stores.set(path, store); return () => { if (stores.get(path) === store) stores.delete(path); }; };
export const displayNow = path => stores.get(path)?.get();
export const showDisplay = (path, state) => { if (state) stores.get(path)?.set(state); };

const HEX = /^#[0-9a-f]{6}$/i;
const keys = rows => [...new Set(rows || [])].filter(key => typeof key === 'string' && key).sort();
// The state as it is kept: sorted lists, and only real colours.
export const displayRow = ({ hidden, ghost, colours } = {}) => ({ hidden: keys(hidden), ghost: keys(ghost),
  colours: Object.fromEntries(Object.entries(colours || {}).filter(([key, colour]) => key && HEX.test(colour)).sort(([a], [b]) => (a < b ? -1 : 1))) });

// The state in words, for a view's tooltip: "2 hidden, 1 faded, 3 coloured".
export function displayWords(state) {
  const row = displayRow(state || {}), count = [[row.hidden.length, 'hidden'], [row.ghost.length, 'faded'], [Object.keys(row.colours).length, 'coloured']].filter(([n]) => n);
  return count.map(([n, word]) => `${n} ${word}`).join(', ');
}

export const TINTS = [['Red', '#c8453b'], ['Orange', '#d9822b'], ['Yellow', '#d6b32a'], ['Green', '#3f9d5a'], ['Blue', '#3d7fd0'], ['Violet', '#8560c0'], ['Grey', '#8a9299']];
// The menu of a body: a colour for the picture only. The model keeps its own colours; a named view keeps these.
export const tintItem = ids => ({ id: 'tint', label: 'Colour in this view', icon: 'Palette', children: [...TINTS.map(([label, colour]) => ({ id: `tint:${label}`, label, run: { type: 'view', detail: { action: 'view:tint', ids, colour } } })),
  { rule: true }, { id: 'tint:off', label: 'Its own colour', run: { type: 'view', detail: { action: 'view:tint', ids, colour: null } } }] });
// The same in the 3D view's menu, whose More has no sub-menus: it asks for any colour.
export const tintAskItem = ids => ({ id: 'tint', label: 'Colour in this view…', icon: 'Palette', run: { type: 'view', detail: { action: 'view:tint', ids, ask: true } } });
export function askColour(then) {
  const field = Object.assign(document.createElement('input'), { type: 'color', value: TINTS[4][1] });
  field.addEventListener('change', () => then(field.value));
  field.click();
}
// The colours after `colour` (null: its own again) is given to the bodies `keys`.
export function tinted(colours, bodies, colour) {
  const next = { ...colours };
  for (const key of bodies) if (colour && HEX.test(colour)) next[key] = colour; else delete next[key];
  return next;
}
