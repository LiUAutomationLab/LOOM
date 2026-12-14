// Exchange: which import a file goes to, and what one Export dialog asks the Studio for. Pure, so test-exchange.mjs covers it; the only state is
// the last 3D selection, which the 3D view announces (mt-scene-selection) so the Export dialog can offer "the selected parts only".

export const STEP_SUFFIXES = ['.stp', '.step'];
// what Import a file takes (mtstudio/studio/file_import.py KINDS): meshes, point clouds, IGES, BREP and the native document
export const FILE_SUFFIXES = ['.stl', '.obj', '.gltf', '.glb', '.igs', '.iges', '.brep', '.brp', '.xbf', '.xyz', '.csv', '.txt', '.pts', '.asc'];
export const IMPORT_ACCEPT = [...STEP_SUFFIXES, ...FILE_SUFFIXES].join(',');

const suffix = name => (/(\.[^.\\/]+)$/.exec(String(name || '').toLowerCase()) || [])[1] || '';

// 'step' (the assembly import: splits parts, keeps joints), 'file' (one project whose class reads it), or null (not a file MT Studio reads)
export function importKind(name) {
  const end = suffix(name);
  return STEP_SUFFIXES.includes(end) ? 'step' : FILE_SUFFIXES.includes(end) ? 'file' : null;
}

export const LENGTH_UNITS = [['mm', 'millimetres'], ['cm', 'centimetres'], ['m', 'metres'], ['in', 'inches'], ['ft', 'feet']];

// The formats the Export dialog offers, in the order shown. `unit`: the file has no unit of its own, so the dialog asks for one.
export const EXPORT_FORMATS = [
  { id: 'step', label: 'STEP', ext: 'step', note: 'Exact solids for any CAD program (AP242): assembly structure, names, colours, materials. Written in millimetres.' },
  { id: 'stl', label: 'STL', ext: 'stl', unit: true, note: 'A triangle mesh for 3D printing and slicers. Curved faces become small flat facets.' },
  { id: 'iges', label: 'IGES', ext: 'igs', note: 'Surfaces and solids for older CAD and CAM systems.' },
  { id: 'glb', label: 'glTF', ext: 'glb', note: 'A binary glTF (GLB) for web viewers, AR and presentations, in metres as glTF requires.' },
  { id: 'vrml', label: 'VRML', ext: 'wrl', note: 'VRML 2.0 for older visualisation tools.' },
  { id: 'brep', label: 'BREP', ext: 'brep', note: 'Exact shapes in Open CASCADE BREP, for other Open CASCADE programs.' },
  { id: 'xbf', label: 'XBF', ext: 'xbf', note: 'An Open CASCADE XCAF document: parts, names, colours, layers and materials.' },
];

export const STL_KINDS = [['stl', 'Text (ASCII)'], ['stlbinary', 'Binary, smaller'], ['stlfine', 'Fine triangles (0.1 mm)'], ['stlbodies', 'One file per body (zip)']];

// The mt-action the dialog fires: { action, only?, options? }. `selection`: the selected 3D object ids, used when scope is 'selection'.
export function exportRequest({ format, stlKind = 'stl', unit = 'mm', scope = 'model', selection = [], frame = '' }) {
  const spec = EXPORT_FORMATS.find(item => item.id === format);
  if (!spec) return { error: `Unknown format: ${format}` };
  if (scope === 'selection' && !selection.length) return { error: 'Select one or more parts in the 3D view first, or export the whole model.' };
  const id = format === 'stl' ? (STL_KINDS.some(([kind]) => kind === stlKind) ? stlKind : 'stl') : format;
  const request = { action: `export:${id}` };
  if (scope === 'selection') request.only = [...selection];
  if (spec.unit) {
    if (!LENGTH_UNITS.some(([code]) => code === unit)) return { error: `Unknown unit: ${unit}` };
    request.options = { unit };
  }
  const name = String(frame || '').trim();   // audit PF-038: the file written as seen from a named coordinate system of the model
  if (name) request.options = { ...(request.options || {}), frame: name };
  return request;
}

let lastSelection = [];
export const currentSelection = () => lastSelection;
export function rememberSelection(ids) { lastSelection = Array.isArray(ids) ? ids.filter(Boolean) : []; }
if (typeof window !== 'undefined') window.addEventListener('mt-scene-selection', event => rememberSelection(event.detail?.ids));
