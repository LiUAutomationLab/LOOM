// Camera presets and per-model saved views for the 3D preview. Model coordinates are Z-up
// (x, y, z); the scene is Y-up, so a model point (x, y, z) sits at scene (x, z, -y).
// Named views of a model whose file is open live in that file (`views` in its descriptor, one per line, so they travel with it);
// views saved earlier in browser storage still show, and are the only kind for a model with no file. The file keeps the camera in
// model coordinates (Z up), so it does not depend on how the 3D view orients its scene.
import { displayRow } from './displayStates.js';

const KEY = 'mt-studio.views.v1:';
export const MAX_VIEWS = 12;

// Direction from the target to the camera, in model coordinates.
export const VIEW_PRESETS = [
  { id: 'front', label: 'Front', direction: [0, -1, 0] },
  { id: 'back', label: 'Back', direction: [0, 1, 0] },
  { id: 'left', label: 'Left', direction: [-1, 0, 0] },
  { id: 'right', label: 'Right', direction: [1, 0, 0] },
  { id: 'top', label: 'Top', direction: [0, 0, 1], nudge: [0, -1, 0] },      // +X right, +Y up the screen
  { id: 'bottom', label: 'Bottom', direction: [0, 0, -1], nudge: [0, -1, 0] }, // turned under from the front: +X right, -Y up
  { id: 'iso', label: 'Isometric', direction: [1, -1, 0.9] },
];

const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };
const defaultStorage = () => { try { return window.localStorage; } catch { return null; } };

// Camera pose for a preset: look at `target` from `distance` along the preset direction (scene coordinates).
export function presetPose(id, target, distance) {
  const preset = VIEW_PRESETS.find(row => row.id === id) || directionPreset(id);
  if (!preset) return null;
  const [x, y, z] = preset.direction, length = Math.hypot(x, y, z);
  const scene = [x / length, z / length, -y / length];   // model -> scene axes
  // Straight above or below, the scene's up (model Z) is parallel to the view, and the orbit controls would pick the screen's turn
  // from rounding noise (the top view came out 45 degrees off). A hair off toward the front (model -Y) fixes the turn.
  const nudge = preset.nudge ? [preset.nudge[0], preset.nudge[2], -preset.nudge[1]] : [0, 0, 0], hair = 1e-11;
  return { target: [...target], position: target.map((value, i) => value + (scene[i] + nudge[i] * hair) * distance) };
}

// A view along any model direction, `dir:x,y,z` (the view cube's edges and corners, viewGizmo.js, audit PF-059).
function directionPreset(id) {
  const match = /^dir:(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)$/.exec(String(id || ''));
  if (!match) return null;
  const direction = match.slice(1, 4).map(Number);
  if (!direction.every(Number.isFinite) || !direction.some(Boolean)) return null;
  const level = !direction[0] && !direction[1];      // straight above or below: the same small turn as Top and Bottom
  return { id, direction, ...(level ? { nudge: [0, -1, 0] } : {}) };
}

// Scene (x, y, z) is model (x, -z, y), and back; see the note at the top.
export const toModel = point => [point[0], -point[2], point[1]], toScene = point => [point[0], point[2], -point[1]];

// The open model's file registers its views and how to change them; no file registered means browser storage only.
let fileStore = null;
const listeners = new Set();
export const onViewsChanged = listener => { listeners.add(listener); return () => listeners.delete(listener); };
export function registerFileViews(path, views, actions) {
  fileStore = path ? { path, views: views || [], ...actions } : null;
  listeners.forEach(listener => listener());
}

const look = pose => (pose.display ? { display: displayRow(pose.display) } : {});   // hidden, faded and coloured bodies (AS-146)
const valid = pose => pose && [pose.position, pose.target].every(v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite));

export function readStoredViews(path, storage = defaultStorage()) {
  return guard(() => {
    const rows = JSON.parse(storage.getItem(KEY + path) || '[]');
    return Array.isArray(rows) ? rows.filter(row => typeof row?.name === 'string' && valid(row)) : [];
  }, []);
}

// The file's views (marked `inFile`) first, then any in browser storage under other names.
export function readViews(path, storage = defaultStorage()) {
  const inFile = fileStore?.path === path ? fileStore.views.map(row => ({ name: row.name, position: toScene(row.position), target: toScene(row.target), ...(row.section !== undefined ? { section: sectionAxes(row.section, toScene) } : {}), ...look(row), inFile: true })) : [];
  const names = new Set(inFile.map(row => row.name));
  return [...inFile, ...readStoredViews(path, storage).filter(row => !names.has(row.name))];
}

// A view's section (sectionView.sectionForView: null is no cut; a view saved before 2026-12-08 has none and leaves the cut as it is). A cut
// through a picked face holds its plane in scene axes; the file keeps model axes, as for the camera.
function sectionAxes(section, turn) {
  if (!section?.plane) return section ?? null;
  return { ...section, plane: { origin: turn(section.plane.origin), normal: turn(section.plane.normal) } };
}

// Saving under an existing name replaces it, so a view can be updated in place.
export function saveView(path, name, pose, storage = defaultStorage()) {
  const clean = String(name || '').trim().slice(0, 40);
  if (!path || !clean || !valid(pose)) return readViews(path, storage);
  if (fileStore?.path === path && fileStore.save) {   // the file holds it: a command on the draft, so undo and Save work as for any edit
    fileStore.save({ name: clean, position: toModel(pose.position), target: toModel(pose.target), ...(pose.section !== undefined ? { section: sectionAxes(pose.section, toModel) } : {}), ...look(pose) });
    return readViews(path, storage);
  }
  // audit PF-060: the section cuts on screen are kept with the view (scene axes, as the section view holds them)
  const rows = [...readStoredViews(path, storage).filter(row => row.name !== clean), { name: clean, position: [...pose.position], target: [...pose.target], ...(pose.section !== undefined ? { section: pose.section } : {}), ...look(pose) }].slice(-MAX_VIEWS);
  guard(() => storage.setItem(KEY + path, JSON.stringify(rows)));
  return rows;
}

export function deleteView(path, name, storage = defaultStorage()) {
  if (fileStore?.path === path && fileStore.views.some(row => row.name === name)) {
    fileStore.remove?.(name);
    return readViews(path, storage).filter(row => row.name !== name);
  }
  const rows = readStoredViews(path, storage).filter(row => row.name !== name);
  guard(() => storage.setItem(KEY + path, JSON.stringify(rows)));
  return rows;
}

// Rename a saved view: saved again under the new name with the same camera, then the old name removed (a name already used is refused).
export function renameView(path, name, next, storage = defaultStorage()) {
  const clean = String(next || '').trim().slice(0, 40), rows = readViews(path, storage), view = rows.find(row => row.name === name);
  if (!view || !clean || clean === name || rows.some(row => row.name === clean)) return rows;
  saveView(path, clean, { position: view.position, target: view.target, section: view.section, display: view.display }, storage);   // the cuts go with it (PF-060)
  return deleteView(path, name, storage);
}
