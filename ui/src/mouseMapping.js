// Mouse mapping for the 3D view: what each mouse gesture does. A gesture is a button with an optional modifier (Shift, Ctrl or Alt;
// the Mac Command key counts as Ctrl): "left", "middle", "right", "shift+middle", "ctrl+middle", "alt+left" ...
// An action is orbit, pan, zoom or none (none leaves the click to the app: left selects, right opens the context menu).
//
// A preset names the gestures of one CAD program; the person's own changes (`nav.gestures`) sit on top of it. A gesture a preset does not
// list does what its plain button does, except that Shift and Ctrl swap orbit and pan, as they always have in this view (the three.js
// controls do that swap themselves, so `controlsCode` undoes it when the mapping asks for something else).
//
// Pure and framework-free: ThreeWireframe.jsx hands the result to the controls on every mouse press, and the Preferences window edits it.

export const BUTTONS = ['left', 'middle', 'right'];
export const MODIFIERS = ['', 'shift', 'ctrl', 'alt'];
export const ACTIONS = ['orbit', 'pan', 'zoom', 'none'];
export const ACTION_LABELS = { orbit: 'Orbit', pan: 'Pan', zoom: 'Zoom', none: 'Nothing' };
export const gestureKey = (button, modifier = '') => (modifier ? `${modifier}+${button}` : button);
export const GESTURES = MODIFIERS.flatMap(modifier => BUTTONS.map(button => gestureKey(button, modifier)));
export const gestureLabel = key => key.split('+').map(part => part[0].toUpperCase() + part.slice(1)).join(' + ');

// id, label, the plain-button actions and the exceptions. `wheel` says what the wheel does ('zoom', or 'pad': a touchpad pans with two fingers).
export const PRESETS = [
  { id: 'default', label: 'MT Studio (left drag orbits)', map: { left: 'orbit', middle: 'zoom', right: 'pan' } },
  { id: 'fusion', label: 'Fusion (middle pans, right orbits)', map: { left: 'none', middle: 'pan', right: 'orbit' } },
  { id: 'blender', label: 'Blender (middle orbits)', map: { left: 'none', middle: 'orbit', right: 'none', 'ctrl+middle': 'zoom' } },
  { id: 'touchpad', label: 'Touchpad (two-finger pans)', map: { left: 'orbit', middle: 'pan', right: 'pan' }, wheel: 'pad' },
  { id: 'solidworks', label: 'SolidWorks (middle orbits, Ctrl pans, Shift zooms)', map: { left: 'none', middle: 'orbit', right: 'none', 'ctrl+middle': 'pan', 'shift+middle': 'zoom' } },
  { id: 'inventor', label: 'Inventor (middle pans, Shift orbits)', map: { left: 'none', middle: 'pan', right: 'none', 'shift+middle': 'orbit', 'ctrl+middle': 'zoom' } },
  { id: 'creo', label: 'Creo (middle orbits, Ctrl zooms, Shift pans)', map: { left: 'none', middle: 'orbit', right: 'none', 'ctrl+middle': 'zoom', 'shift+middle': 'pan' } },
  { id: 'nx', label: 'NX (middle orbits, Shift pans, Ctrl zooms)', map: { left: 'none', middle: 'orbit', right: 'none', 'shift+middle': 'pan', 'ctrl+middle': 'zoom' } },
  { id: 'maya', label: 'Maya and Alias (Alt + button)', map: { left: 'none', middle: 'none', right: 'none', 'alt+left': 'orbit', 'alt+middle': 'pan', 'alt+right': 'zoom' } },
  { id: 'openscad', label: 'OpenSCAD (left orbits, right pans, middle zooms)', map: { left: 'orbit', middle: 'zoom', right: 'pan', 'shift+right': 'zoom' } },
  { id: 'tinkercad', label: 'Tinkercad (right orbits, middle or Shift + right pans)', map: { left: 'none', middle: 'pan', right: 'orbit', 'shift+right': 'pan' } },
];
export const presetOf = id => PRESETS.find(preset => preset.id === id) || PRESETS[0];

const SWAP = { orbit: 'pan', pan: 'orbit' };
// What a gesture does under a preset, before the person's own changes.
export function presetAction(presetId, key) {
  const preset = presetOf(presetId), [modifier, button] = key.includes('+') ? key.split('+') : ['', key];
  if (preset.map[key]) return preset.map[key];
  const plain = preset.map[button] || 'none';
  return (modifier === 'shift' || modifier === 'ctrl') ? (SWAP[plain] || plain) : plain;   // Shift and Ctrl swap orbit and pan
}

// The mapping in force: the preset with the person's changes on top. `overrides` is { gesture: action }; anything unknown is ignored.
export function effectiveMap(presetId, overrides = {}) {
  const map = {};
  for (const key of GESTURES) map[key] = presetAction(presetId, key);
  for (const [key, action] of Object.entries(overrides && typeof overrides === 'object' ? overrides : {})) if (key in map && ACTIONS.includes(action)) map[key] = action;
  return map;
}

// The overrides that really differ from the preset (a change back to the preset's own action is no change).
export function cleanOverrides(presetId, overrides) {
  const out = {};
  for (const [key, action] of Object.entries(overrides && typeof overrides === 'object' ? overrides : {})) {
    if (GESTURES.includes(key) && ACTIONS.includes(action) && action !== presetAction(presetId, key)) out[key] = action;
  }
  return out;
}

// The gesture of a mouse press: the button and the modifier held. Command counts as Ctrl; with more than one modifier the first of Ctrl, Shift, Alt wins.
export function gestureOf(event) {
  const button = BUTTONS[event.button];
  if (!button) return null;
  const modifier = (event.ctrlKey || event.metaKey) ? 'ctrl' : event.shiftKey ? 'shift' : event.altKey ? 'alt' : '';
  return gestureKey(button, modifier);
}

// The code to hand the three.js controls for this press, so that what they then do is `action`. Their codes are MOUSE.ROTATE 0, DOLLY 1, PAN 2, and -1 for nothing;
// with Shift, Ctrl or Command down they swap rotate and pan themselves, so those two are given the other way round.
export const CONTROLS = { rotate: 0, dolly: 1, pan: 2, none: -1 };
export function controlsCode(action, event) {
  const swapped = Boolean(event.ctrlKey || event.metaKey || event.shiftKey);
  if (action === 'zoom') return CONTROLS.dolly;
  if (action === 'orbit') return swapped ? CONTROLS.pan : CONTROLS.rotate;
  if (action === 'pan') return swapped ? CONTROLS.rotate : CONTROLS.pan;
  return CONTROLS.none;
}

// Does a plain left drag draw a selection box? Only when the mapping gives the left button no camera job (SolidWorks, Fusion, Blender and the like);
// where left orbits, a drag is the orbit and the box needs Shift.
export const plainLeftBoxes = (presetId, overrides = {}) => effectiveMap(presetId, overrides).left === 'none';

// Settings value check: { gesture: action }.
export const validGestures = value => Boolean(value) && typeof value === 'object' && !Array.isArray(value)
  && Object.entries(value).every(([key, action]) => GESTURES.includes(key) && ACTIONS.includes(action));

// The gesture test pad in Preferences (GesturePad.jsx): how a drag of dx, dy pixels with `action` moves its cube, the way the 3D view would.
// Orbit turns it (pitch kept short of straight up or down), pan moves it (kept on the pad), zoom scales it (drag up or wheel forward to come closer).
export function padMove(view, action, dx, dy) {
  if (action === 'orbit') return { ...view, yaw: view.yaw + dx * 0.6, pitch: Math.max(-89, Math.min(89, view.pitch - dy * 0.6)) };
  if (action === 'pan') return { ...view, x: Math.max(-90, Math.min(90, view.x + dx)), y: Math.max(-50, Math.min(50, view.y + dy)) };
  if (action === 'zoom') return { ...view, scale: Math.max(0.35, Math.min(2.4, view.scale * Math.exp(-dy * 0.01))) };
  return view;
}
