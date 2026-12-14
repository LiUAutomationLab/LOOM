// Named layouts: the arrangement of the window, saved under a name and brought back with one click. A layout is the panel widths, the Browser's place and
// state, the right-hand pane, the free feature panel's spot, the ribbon pins and every `layout.*` setting (ribbon tabs, view tools, where notices
// and panels open). Not the models that are open, the theme or the mouse.
//
// Those pieces live in browser storage and are read when a panel starts, so applying a layout writes them back and the page reloads (open designs
// and drafts come back as they were), or, where the panels listen for LAYOUT_EVENT, without a reload. Pure and framework-free: the storage and the
// settings are handed in.

export const LAYOUT_KEYS = ['mt-library-width', 'mt-learn-width', 'mt-browser-width', 'mt-dock-width', 'mt-dock-hidden',
  'mt-browser-spot', 'mt-browser-side', 'mt-browser-open', 'mt-browser-free', 'mt-browser-group', 'mt-feature-slot', 'mt-ribbon-pins'];
export const LAYOUT_EVENT = 'mt-layout-applied';   // the panels re-read their saved state when this fires on window
export const isLayoutSetting = id => id.startsWith('layout.');
const STORE = 'mt-studio.layouts.v1', MAX_LAYOUTS = 30, MAX_NAME = 40;

const cleanSnapshot = raw => {
  const keys = {}, settings = {};
  if (raw && typeof raw === 'object') {
    for (const key of LAYOUT_KEYS) { const value = raw.keys?.[key]; if (typeof value === 'string' && value.length < 4000) keys[key] = value; }
    for (const [id, value] of Object.entries(raw.settings && typeof raw.settings === 'object' ? raw.settings : {})) {
      if (isLayoutSetting(id) && (typeof value === 'boolean' || typeof value === 'number' || (typeof value === 'string' && value.length < 200))) settings[id] = value;
    }
  }
  return { keys, settings };
};

// The window as it is now: which of the layout keys are set (a key that is not set is the default, and stays out), and the layout.* settings.
export function snapshot(storage, values) {
  const keys = {};
  for (const key of LAYOUT_KEYS) { try { const value = storage?.getItem(key); if (value !== null && value !== undefined) keys[key] = value; } catch { /* unreadable: left out */ } }
  const settings = {};
  for (const [id, value] of Object.entries(values || {})) if (isLayoutSetting(id)) settings[id] = value;
  return cleanSnapshot({ keys, settings });
}

export function readLayouts(storage) {
  try {
    const list = JSON.parse(storage?.getItem(STORE) ?? '[]');
    return Array.isArray(list) ? list.filter(item => item && typeof item.id === 'string' && typeof item.name === 'string').slice(0, MAX_LAYOUTS)
      .map(item => ({ id: item.id, name: item.name.slice(0, MAX_NAME), snapshot: cleanSnapshot(item.snapshot) })) : [];
  } catch { return []; }
}
const write = (storage, list) => { try { storage?.setItem(STORE, JSON.stringify(list)); return true; } catch { return false; } };

// Save the window under `name`. The same name (any case) replaces the older layout of that name; the new one goes first.
export function saveLayout(storage, name, values) {
  const clean = String(name || '').trim().slice(0, MAX_NAME);
  if (!clean) throw new Error('Give the layout a name');
  const list = readLayouts(storage), same = list.find(item => item.name.toLowerCase() === clean.toLowerCase());
  const entry = { id: same?.id || `l${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`, name: clean, snapshot: snapshot(storage, values) };
  const next = [entry, ...list.filter(item => item !== same)].slice(0, MAX_LAYOUTS);
  if (!write(storage, next)) throw new Error('This browser would not keep the layout (storage is full or off)');
  return next;
}
export function renameLayout(storage, id, name) {
  const clean = String(name || '').trim().slice(0, MAX_NAME);
  if (!clean) throw new Error('Give the layout a name');
  const list = readLayouts(storage);
  if (list.some(item => item.id !== id && item.name.toLowerCase() === clean.toLowerCase())) throw new Error(`A layout called ${clean} already exists`);
  const next = list.map(item => (item.id === id ? { ...item, name: clean } : item));
  write(storage, next);
  return next;
}
export function deleteLayout(storage, id) {
  const next = readLayouts(storage).filter(item => item.id !== id);
  write(storage, next);
  const assigned = readAssignments(storage);   // a workspace that used it goes back to using none
  if (Object.values(assigned).includes(id)) writeAssignments(storage, Object.fromEntries(Object.entries(assigned).filter(([, layoutId]) => layoutId !== id)));
  return next;
}

// Put a layout back: its keys are written and the layout keys it does not mention are cleared (they were at their defaults when it was saved); the
// layout.* settings it does not mention go back to their defaults. `defaults` is { settingId: default } for every layout.* setting. Returns the new settings values.
export function applyLayout(storage, layout, values, defaults) {
  const shot = cleanSnapshot(layout?.snapshot);
  for (const key of LAYOUT_KEYS) {
    try { if (key in shot.keys) storage.setItem(key, shot.keys[key]); else storage.removeItem(key); } catch { /* not applied */ }
  }
  const next = { ...values };
  for (const [id, fallback] of Object.entries(defaults)) if (isLayoutSetting(id)) next[id] = id in shot.settings ? shot.settings[id] : fallback;
  return next;
}
// The factory arrangement: nothing saved.
export const DEFAULT_LAYOUT = { id: 'default', name: 'Default', snapshot: { keys: {}, settings: {} } };

// A layout can be tied to a workspace (Design, Fabricate, Documents ...): opening that workspace applies it. { workspaceId: layoutId }, where the layout
// is a saved one or 'default'. A change made inside the workspace lasts until it is opened again; saving the layout under its name keeps the change.
const ASSIGN = 'mt-studio.layout-assign.v1';
export function readAssignments(storage) {
  try {
    const raw = JSON.parse(storage?.getItem(ASSIGN) ?? '{}'), out = {};
    for (const [space, id] of Object.entries(raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {})) if (typeof id === 'string' && /^[a-z]+$/.test(space)) out[space] = id;
    return out;
  } catch { return {}; }
}
function writeAssignments(storage, map) { try { storage?.setItem(ASSIGN, JSON.stringify(map)); return true; } catch { return false; } }
export function assignLayout(storage, space, layoutId) {
  const next = { ...readAssignments(storage) };
  if (layoutId) next[space] = layoutId; else delete next[space];
  writeAssignments(storage, next);
  return next;
}
// The layout to apply when `space` is opened, or null (none assigned, or the saved layout is gone).
export function layoutForSpace(storage, space) {
  const id = readAssignments(storage)[space];
  if (!id) return null;
  return id === DEFAULT_LAYOUT.id ? DEFAULT_LAYOUT : readLayouts(storage).find(item => item.id === id) || null;
}
