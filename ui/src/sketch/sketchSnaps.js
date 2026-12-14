// Audit SK-072 and SK-074 (2026-12-08): the sketch's snaps and its inference radius are Preferences (Design > Sketch editing), so they travel
// with a profile. The Quick snaps were reachable only from the right-click menu and kept in this browser alone ('mt-sketch-snaps-off'); the
// inference radius was a number field in the sketch's Properties panel, where SolidWorks keeps it in Options. A strip of snap buttons in the
// sketch's view bar now shows which snaps are on and switches them (SnapStrip.jsx).
import { RELATION_ICONS } from './sketchRelationIcons.js';
import { SNAP_ICONS } from './sketchPointerBadge.js';

// [id, label]: the snaps the right-click Quick snaps menu, the strip and Preferences switch.
export const QUICK_SNAPS = [['midpoint', 'Midpoints'], ['edge', 'On line / intersection'], ['quadrant', 'Quadrant points'], ['direction', 'Perpendicular / tangent'], ['inference', 'Alignment guides'], ['angle', 'Angle'], ['length', 'Length (Shift)'], ['body', 'Body corners and edges']];
export const snapSettingId = id => `sketch.snap.${id}`;
export const INFERENCE_RADIUS_ID = 'sketch.inferenceRadius';
// The icon each snap's button draws (the badge's icons, so a snap looks the same on the strip and beside the pointer).
export const SNAP_STRIP_ICONS = { midpoint: RELATION_ICONS.midpoint, edge: RELATION_ICONS.online, quadrant: SNAP_ICONS.quadrant, direction: RELATION_ICONS.perpendicular,
  inference: SNAP_ICONS.aligned, angle: SNAP_ICONS.angle, length: SNAP_ICONS.length, body: SNAP_ICONS.body };

// The snaps that are off, from the settings values.
export const snapsOffFrom = values => new Set(QUICK_SNAPS.map(([id]) => id).filter(id => values?.[snapSettingId(id)] === false));

// The settings changes that make `off` the snaps that are off: [[id, on]] for each snap whose setting differs.
export const snapChanges = (values, off) => QUICK_SNAPS.map(([id]) => [snapSettingId(id), !off.has(id)]).filter(([key, on]) => (values?.[key] !== false) !== on);

// Once: what the browser kept before (the snaps off, the Properties panel's radius) becomes the settings, and the old keys go. Returns the
// settings changes to make ([[id, value]]); `storage` is window.localStorage or a stand-in.
export function legacySketchPrefs(storage, values) {
  const out = [];
  if (!storage) return out;
  try {
    const kept = JSON.parse(storage.getItem('mt-sketch-snaps-off') || 'null');
    if (Array.isArray(kept)) out.push(...snapChanges(values, new Set(kept.filter(id => QUICK_SNAPS.some(row => row[0] === id)))));
    if (kept !== null) storage.removeItem('mt-sketch-snaps-off');
  } catch { /* nothing kept */ }
  try {
    const palette = JSON.parse(storage.getItem('mt-sketch-palette') || '{}') || {};
    const radius = palette.inferenceRadius;
    if (Number.isInteger(radius) && radius >= 1 && radius <= 48) {
      if (radius !== values?.[INFERENCE_RADIUS_ID]) out.push([INFERENCE_RADIUS_ID, radius]);
      delete palette.inferenceRadius; storage.setItem('mt-sketch-palette', JSON.stringify(palette));
    }
  } catch { /* nothing kept */ }
  return out;
}
