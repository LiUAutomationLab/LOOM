// File > Import and File > Export (the Exchange workspace was dissolved on 2026-12-19): which import a file goes to, and what one Export dialog asks the Studio for. Pure, so test-exchange.mjs covers it; the only state is
// the last 3D selection, which the 3D view announces (mt-scene-selection) so the Export dialog can offer "the selected parts only".

export const STEP_SUFFIXES = ['.stp', '.step'];
// what Import a file takes (mtstudio/studio/file_import.py KINDS): meshes, point clouds, IGES, BREP and the native document
export const FILE_SUFFIXES = ['.stl', '.obj', '.gltf', '.glb', '.ply', '.3mf', '.igs', '.iges', '.brep', '.brp', '.xbf', '.xyz', '.csv', '.txt', '.pts', '.asc'];
export const IMPORT_ACCEPT = [...STEP_SUFFIXES, ...FILE_SUFFIXES].join(',');

const suffix = name => (/(\.[^.\\/]+)$/.exec(String(name || '').toLowerCase()) || [])[1] || '';

// 'step' (the assembly import: splits parts, keeps joints), 'file' (one project whose class reads it), or null (not a file LOOM reads)
export function importKind(name) {
  const end = suffix(name);
  return STEP_SUFFIXES.includes(end) ? 'step' : FILE_SUFFIXES.includes(end) ? 'file' : null;
}

export const LENGTH_UNITS = [['mm', 'millimetres'], ['cm', 'centimetres'], ['m', 'metres'], ['in', 'inches'], ['ft', 'feet']];

// The unit question for a file to import: `fixed` when the file settles it (the Studio uses that unit whatever is picked: file_import.py
// FILE_UNITS), else the unit to start from and a word on why. Asking "millimetres?" for a glTF, an XBF or LOOM's own BREP made them
// 1000 times too small (audit EXC-002 to EXC-004).
export function importUnit(name) {
  const end = suffix(name);
  if (end === '.gltf' || end === '.glb') return { fixed: 'm', note: 'glTF is always in metres.' };
  if (end === '.xbf') return { fixed: 'm', note: 'LOOM writes its native document in metres.' };
  if (end === '.igs' || end === '.iges') return { fixed: 'file', note: 'An IGES file says its own unit.' };
  if (end === '.brep' || end === '.brp') return { start: 'm', note: 'LOOM and Open CASCADE write BREP in metres; FreeCAD writes it in millimetres.' };
  return { start: 'mm', note: '' };
}

// "80 × 50 × 6 mm": the size of what came in, so a wrong unit shows at once.
export function sizeText(size) {
  if (!Array.isArray(size) || size.length !== 3 || !size.every(Number.isFinite)) return '';
  const one = value => (value >= 100 ? Math.round(value) : Number(value.toPrecision(3))).toLocaleString('en-GB');
  return `${size.map(one).join(' × ')} mm`;
}

// The formats the Export dialog offers, in the order shown. `unit`: the file has no unit of its own, so the dialog asks for one.
export const EXPORT_FORMATS = [
  { id: 'step', label: 'STEP', ext: 'step', note: 'Exact solids with the assembly, in mm', about: 'For any CAD program (AP242). It keeps the assembly structure, names, colours and materials.' },
  { id: 'stl', label: 'STL', ext: 'stl', unit: true, note: 'Triangle mesh for 3D printing', about: 'Curved faces become small flat facets.' },
  { id: 'iges', label: 'IGES', ext: 'igs', note: 'Surfaces and solids for older CAD' },
  { id: 'glb', label: 'glTF', ext: 'glb', note: 'For web viewers and AR, in metres', about: 'A binary glTF file (GLB). It also works in presentations. glTF is always in metres.' },
  { id: 'vrml', label: 'VRML', ext: 'wrl', note: 'VRML 2.0 for older visualisation tools.' },
  { id: 'brep', label: 'BREP', ext: 'brep', note: 'For Open CASCADE programs', about: 'Exact shapes in the Open CASCADE BREP format.' },
  { id: 'xbf', label: 'XBF', ext: 'xbf', note: 'Open CASCADE document with colours', about: 'An XCAF document. It keeps parts, names, colours, layers and materials.' },
  { id: '3mf', label: '3MF', ext: '3mf', note: 'Mesh with parts and colours, for slicers', about: 'The 3D printing format slicers read with each part apart, in millimetres.' },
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
