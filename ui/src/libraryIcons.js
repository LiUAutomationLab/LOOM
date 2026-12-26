// The Tabler icon of every library entry and folder, in ONE place, so the Model Library panel, the knowledge explorer and the Ctrl+K list agree.
// Rules, most specific first:
//   1. an Interface (kind, a file named ...Interface, or a 01Interfaces folder) is a plug, in any category, Geometry included;
//   2. a Document, Collection or Spec by kind takes that kind's icon;
//   3. in the User Library a project's main model is a star, every other file keeps the box, every folder is a folder;
//   4. in the Standard Library the top-level folder gives the icon and everything below it inherits it; Mechatronics has a second level
//      (Sensors, Actuators, Signals, Control, Wiring) with its own icons;
//   5. Geometry is the plain box: no per-module icon.
// Names are Tabler outline icons held by tablerPaths.js.

export const CATEGORY_ICONS = {
  Simulation: 'chart-line', Collections: 'stack-2', Documents: 'file-text', Engineering: 'ruler-2', Geometry: 'box', Materials: 'flask',
  Mechatronics: 'cpu', Optimization: 'target-arrow', Production: 'building-factory-2', Robotics: 'robot', Specs: 'ruler-measure', Systems: 'topology-star-3',
};
export const MECHATRONICS_ICONS = { Sensors: 'radar-2', Actuators: 'engine', Signals: 'activity', Control: 'adjustments', Wiring: 'plug-connected' };
export const KIND_ICONS = { Interface: 'plug', Document: 'file-text', Collection: 'stack-2', Spec: 'ruler-measure' };
export const DEFAULT_ICON = 'box';

const strip = part => String(part || '').replace(/^\d+/, '');
const segments = path => String(path || '').split(/\s\/\s|[\\/]/).filter(Boolean);

// the icon of a folder, from its path ("Standard Library/Mechatronics/02Sensors", numbers before names allowed); folders outside the Standard Library are plain folders
export function folderIconFor(path, open = false) {
  const parts = segments(path);
  if (parts[0] === 'Standard Library' && parts.length > 1) {
    const category = strip(parts[1]);
    if (category === 'Mechatronics' && parts[2] && MECHATRONICS_ICONS[strip(parts[2])]) return MECHATRONICS_ICONS[strip(parts[2])];
    return CATEGORY_ICONS[category] || DEFAULT_ICON;
  }
  return open ? 'folder-open' : 'folder';
}

// is this file a project's main model: the one the server names in `mains` ({ project: path }, library_main.py). A project it has not looked at yet
// (just made): User Library/<Project>/<Project>.mt
export function isMain(entry, mains = {}) {
  const project = segments(entry?.source_path)[1];
  return mains[project] ? mains[project] === entry?.source_path : isMainModel(entry);
}

export function isMainModel(entry) {
  const parts = segments(entry?.source_path);
  return parts.length === 3 && parts[0] === 'User Library' && parts[2] === `${parts[1]}.mt`;
}

// the icon of one library entry ({ source_path, name, kind }, and from the Library also main and assembly)
export function libraryIconFor(entry) {
  if (!entry) return DEFAULT_ICON;
  const parts = segments(entry.source_path), file = (parts.at(-1) || entry.name || '').replace(/\.mt$/, ''), folders = parts.slice(0, -1).map(strip);
  if (entry.kind === 'Interface' || file.endsWith('Interface') || folders.includes('Interfaces')) return KIND_ICONS.Interface;
  if (KIND_ICONS[entry.kind]) return KIND_ICONS[entry.kind];
  if (entry.main ?? isMainModel(entry)) return 'star';
  if (entry.assembly) return 'stack-2';
  if (parts[0] === 'Standard Library') return folderIconFor(parts.slice(0, -1).join('/'));
  return DEFAULT_ICON;
}
