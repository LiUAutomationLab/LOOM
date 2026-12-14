// Key bindings: every command has an id and default keys; the user's changes are overrides keyed by command id.
// A chord is a string such as "Ctrl+K", "F6", "E" or "?": modifiers in the order Ctrl, Alt, Shift, then one key.
// Pure, so the Shortcuts page, the keyboard handler and the tests share one meaning of "this key runs that".
const NAMED = { escape: 'Esc', ' ': 'Space', arrowup: 'Up', arrowdown: 'Down', arrowleft: 'Left', arrowright: 'Right', pageup: 'PageUp', pagedown: 'PageDown' };
const MODIFIER_KEYS = new Set(['control', 'shift', 'alt', 'meta', 'altgraph', 'os']);

// The chord a keydown event spells, or null while only modifiers are held.
export function eventChord(event) {
  const raw = String(event.key || '');
  if (!raw || MODIFIER_KEYS.has(raw.toLowerCase())) return null;
  const lower = raw.toLowerCase();
  const key = NAMED[lower] || (raw.length === 1 ? raw.toUpperCase() : raw[0].toUpperCase() + raw.slice(1).toLowerCase());   // spelt as normalizeChord spells it ("Pagedown" never matched "PageDown")
  const symbol = raw.length === 1 && !/[A-Za-z0-9]/.test(raw);      // "?" already carries its Shift
  const parts = [];
  if (event.ctrlKey || event.metaKey) parts.push('Ctrl');
  if (event.altKey) parts.push('Alt');
  if (event.shiftKey && !symbol) parts.push('Shift');
  return [...parts, key].join('+');
}

// Normal form of a user-typed or stored chord ("ctrl+k" -> "Ctrl+K"), or null if it is not one.
export function normalizeChord(text) {
  const pieces = String(text || '').split('+').map(piece => piece.trim());
  const key = pieces.pop();
  if (!key) return null;
  const mods = new Set(pieces.map(piece => piece.toLowerCase()));
  if ([...mods].some(mod => !['ctrl', 'cmd', 'meta', 'alt', 'shift'].includes(mod))) return null;
  const shown = NAMED[key.toLowerCase()] || (key.length === 1 ? key.toUpperCase() : key[0].toUpperCase() + key.slice(1).toLowerCase());
  const out = [];
  if (mods.has('ctrl') || mods.has('cmd') || mods.has('meta')) out.push('Ctrl');
  if (mods.has('alt')) out.push('Alt');
  if (mods.has('shift')) out.push('Shift');
  return [...out, shown].join('+');
}

// Commands: [{ id, label, group, defaults: ['E'] }]; overrides: { id: ['X', 'Ctrl+Y'] } (an empty list clears the defaults).
export function effectiveKeys(command, overrides = {}) {
  return Object.prototype.hasOwnProperty.call(overrides, command.id) ? overrides[command.id] : command.defaults || [];
}

// A command's scope says where its keys work: 'app' (the 3D view and the whole window, the default) or 'sketch' (inside the sketch editor,
// sketch/sketchKeys.js). Keys of one scope never clash with the other's: L is Line in a sketch and a ribbon command in 3D (audit SK-030).
export const scopeOf = command => command?.scope || 'app';

export function buildKeymap(commands, overrides = {}, scope = 'app') {
  const map = new Map();
  for (const command of commands) if (scopeOf(command) === scope) for (const chord of effectiveKeys(command, overrides)) if (!map.has(chord)) map.set(chord, command.id);
  return map;
}

// Commands of the same scope as `exceptId` that already use `chord`, other than `exceptId`.
export function conflicts(commands, overrides, chord, exceptId) {
  const scope = scopeOf(commands.find(command => command.id === exceptId));
  return commands.filter(command => command.id !== exceptId && scopeOf(command) === scope && effectiveKeys(command, overrides).includes(chord));
}

// Give `chord` to `id`. A command bound to it elsewhere loses it (the page asks first). Returns the new overrides.
export function bind(commands, overrides, id, chord, { replace = false } = {}) {
  const next = { ...overrides };
  for (const other of conflicts(commands, next, chord, id)) next[other.id] = effectiveKeys(other, next).filter(key => key !== chord);
  const own = commands.find(command => command.id === id);
  const keys = effectiveKeys(own, next);
  next[id] = replace ? [chord] : keys.includes(chord) ? keys : [...keys, chord];
  return pruned(commands, next);
}

export function unbind(commands, overrides, id, chord) {
  const own = commands.find(command => command.id === id);
  return pruned(commands, { ...overrides, [id]: effectiveKeys(own, overrides).filter(key => key !== chord) });
}

export const resetCommand = (commands, overrides, id) => { const next = { ...overrides }; delete next[id]; return next; };

// Drop overrides that equal the defaults, so a reset command leaves no trace.
function pruned(commands, overrides) {
  const next = {};
  for (const command of commands) {
    if (!Object.prototype.hasOwnProperty.call(overrides, command.id)) continue;
    const a = overrides[command.id], b = command.defaults || [];
    if (a.length !== b.length || a.some((key, index) => key !== b[index])) next[command.id] = a;
  }
  return next;
}

// Whether a key press belongs to the element that has focus rather than to a shortcut. A text box (a text-like input, a textarea, editable
// text) keeps every key. Any other control (a checkbox, a select, a button, a radio) keeps only the keys it uses itself (Space, Enter, the
// arrows, Tab): a tool letter pressed there is a shortcut (hand build item 51: with the Snap to grid checkbox focused, O did nothing).
const TEXT_INPUTS = new Set(['', 'text', 'search', 'number', 'email', 'password', 'url', 'tel', 'date', 'time', 'datetime-local', 'month', 'week']);
export function isTextEntry(target) {
  if (!target) return false;
  if (target.isContentEditable || target.tagName === 'TEXTAREA') return true;
  return target.tagName === 'INPUT' && TEXT_INPUTS.has(String(target.getAttribute?.('type') || target.type || '').toLowerCase());
}
export function keyBelongsToField(target, key) {
  if (isTextEntry(target)) return true;
  const control = target && ['INPUT', 'SELECT', 'BUTTON'].includes(target.tagName);
  return Boolean(control) && String(key || '').length !== 1;      // a single character is a shortcut; Space is ' ' and stays the control's
}
const editable = (target, key) => keyBelongsToField(target, key) || (key === ' ' && target && ['INPUT', 'SELECT', 'BUTTON'].includes(target.tagName));

// The command a keydown runs, or null. Chords without Ctrl/Alt are plain typing keys, so they are ignored while
// a text field has focus; Ctrl/Alt chords work anywhere.
export function matchEvent(event, keymap) {
  const chord = eventChord(event);
  if (!chord) return null;
  const guarded = !/^(Ctrl|Alt)\+/.test(chord);
  if (guarded && editable(event.target, event.key)) return null;
  return keymap.get(chord) || null;
}

// Rows for the Shortcuts page, filtered by command name, id or any of its keys.
export function filterCommands(commands, overrides, query) {
  const words = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return commands;
  return commands.filter(command => {
    const text = `${command.label} ${command.id} ${command.group || ''} ${effectiveKeys(command, overrides).join(' ')}`.toLowerCase();
    return words.every(word => text.includes(word));
  });
}

export function exportBindings(overrides) {
  return JSON.stringify({ app: 'mt-studio', kind: 'shortcuts', version: 1, bindings: overrides }, null, 2);
}

export function parseBindings(text, commands) {
  let data;
  try { data = JSON.parse(text); } catch { throw new Error('That is not a valid shortcuts file (not JSON)'); }
  if (data?.app !== 'mt-studio' || data?.kind !== 'shortcuts' || typeof data.bindings !== 'object' || !data.bindings) throw new Error('That file is not an MT Studio shortcuts file');
  const known = new Set(commands.map(command => command.id)), out = {};
  for (const [id, keys] of Object.entries(data.bindings)) {
    if (!known.has(id) || !Array.isArray(keys)) continue;
    out[id] = [...new Set(keys.map(normalizeChord).filter(Boolean))];
  }
  return out;
}
