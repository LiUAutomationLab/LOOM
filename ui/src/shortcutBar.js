// The S bar: a ring of commands around the pointer, one ring per mode (the part in 3D, the sketch). The same ring is the mouse-gesture menu:
// a right-button drag opens it and the direction of the drag picks a command. Audit X-007 and PF-039 (2026-12-08), one component for both
// (ShortcutBar.jsx); SolidWorks has the S key's shortcut bar and right-drag gestures.
//
// Which commands sit in each ring is the person's (setting `shortcuts.bar`, { part: [ids], sketch: [ids] }, edited on the Shortcuts page);
// the ids are the key map's command ids (commandRegistry.allCommands), so a ring runs exactly what that command's key runs.
// Pure, so the ring's geometry and lists are tested without a browser.
import { effectiveMap } from './mouseMapping.js';

export const BAR_MODES = ['part', 'sketch'];
export const MAX_ITEMS = 12;

export const DEFAULT_BAR = {
  part: ['sketch:new', 'insert:Geometry.Solids.Extrude', 'insert:Geometry.Operations.FilletEdges', 'insert:Geometry.Operations.ChamferEdges',
    'insert:Geometry.Operations.ShellSolid', 'insert:Geometry.Operations.HoleAtPoints', 'view:normal-to', 'fit'],
  sketch: ['sketch:line', 'sketch:rect', 'sketch:circle', 'sketch:arc', 'sketch:dimension', 'sketch:trim', 'sketch:coincident', 'sketch:construction-toggle'],
};

// The ids of a mode's ring: the saved list when there is one, else the default.
export function barIds(mode, saved = {}) {
  const list = saved && Array.isArray(saved[mode]) ? saved[mode] : DEFAULT_BAR[mode] || [];
  return [...new Set(list)].slice(0, MAX_ITEMS);
}

// The ring's rows, in order, for the commands that exist (a command of a plug-in that is gone is left out). A part ring offers only
// 3D-scope commands and a sketch ring only sketch ones, so a ring never shows a command that does nothing where it opens.
export function barItems(mode, saved, commands = []) {
  const byId = new Map(commands.map(command => [command.id, command]));
  return barIds(mode, saved).map(id => byId.get(id)).filter(command => command && (mode === 'sketch') === (command.scope === 'sketch'))
    .map(command => ({ id: command.id, label: String(command.label || command.id).replace(/^Insert /, ''), icon: command.icon || null }));
}

export const inBar = (saved, mode, id) => barIds(mode, saved).includes(id);

// Add or take away one command; returns the new setting value (the other mode's ring is kept as it is).
export function toggleInBar(saved, mode, id) {
  const now = barIds(mode, saved);
  const next = now.includes(id) ? now.filter(other => other !== id) : [...now, id].slice(0, MAX_ITEMS);
  return { ...(saved && typeof saved === 'object' ? saved : {}), [mode]: next };
}

// The mode of a command: sketch commands go in the sketch ring, the rest in the part ring.
export const modeOf = command => (command?.scope === 'sketch' ? 'sketch' : 'part');

// Where slice `index` of `count` sits: clockwise from straight up, `radius` px from the centre (screen y grows downward).
export function slicePosition(index, count, radius) {
  const angle = (index / Math.max(1, count)) * Math.PI * 2;
  return { x: Math.sin(angle) * radius, y: -Math.cos(angle) * radius };
}

// The slice a pointer `dx, dy` px from the centre points at, or -1 inside the dead zone (a short drag picks nothing).
export function sliceAt(dx, dy, count, deadZone = 24) {
  if (!count || Math.hypot(dx, dy) < deadZone) return -1;
  const turn = (Math.atan2(dx, -dy) + Math.PI * 2) % (Math.PI * 2);      // 0 straight up, growing clockwise
  return Math.round(turn / (Math.PI * 2 / count)) % count;
}

// Whether a right-button drag may open the gesture ring: the setting is on and the right button has no camera job in the mouse mapping
// (the SolidWorks, Blender, Inventor, Creo and NX presets leave it free; where right pans or orbits, the drag stays the camera's).
export function gesturesOn(values = {}) {
  if (values['nav.gestureMenu'] === false) return false;
  return effectiveMap(values['nav.mapping'] || 'default', values['nav.gestures'] || {}).right === 'none';
}
