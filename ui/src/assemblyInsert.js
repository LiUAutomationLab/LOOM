// Inserting a part into an assembly (Assemble > Insert part, the + beside a part in the Model Library): where it lands, which of its rows
// the Insert panel walks through, and the tab a new assembly opens on. Hands-on pass 2026-12-08 (HA-01, HA-04, HA-09). ModuleForm.jsx and
// Ribbon.jsx wire these in.

const ROLE = /descriptor\s*\{[^}]*\brole\s+(\w+)/;

// The role the file declares (Part, Assembly, Document), or ''.
export const declaredRoleOf = source => ROLE.exec(String(source || ''))?.[1] || '';

// The gap left between the parts already in and the one coming in, in mm.
export const BESIDE_GAP_MM = 20;

// How far along X a new part goes so it lands beside the parts already in, clear of them: the assembly's right side, the gap, and the new
// part's own extent left of its origin (a cup drawn round its axis reaches 40 mm to the -X side of it). Boxes are
// [xmin, ymin, zmin, xmax, ymax, zmax] in metres; the part's box is in its own coordinates (part.bounds), null when not known yet, and then
// only the assembly's extent counts. The answer is the text of the placement's dx, in mm (HA-09).
export function besideOffset(modelBox, partBox = null, gapMm = BESIDE_GAP_MM) {
  if (!Array.isArray(modelBox) || modelBox.length !== 6) return '';
  const left = Array.isArray(partBox) && partBox.length === 6 && Number.isFinite(partBox[0]) ? partBox[0] : 0;
  return `${Math.round((modelBox[3] - left) * 1000 + gapMm)} mm`;
}

// A part's input that has a default is not a step of the Insert panel: the part builds as it is, so "1 of 3: Set size x" sent the user
// through rows nothing needed. They stay under More, where they can be changed (HA-04). Only for a part of the library (describe's
// `component`): a feature's numbers (an Extrude's depth) are still steps, as in SolidWorks.
export function defaultedPartRow(info, row) {
  if (!info?.component || !row) return false;
  const given = row.default;
  return given !== undefined && given !== null && String(given).trim() !== '';
}

// The ribbon tab a model opens on: an assembly on Assemble (where Insert part and the mates are), anything else where the ribbon starts.
// `tabs` are the ids of the tabs the workspace shows (HA-01).
export function openingTab(source, tabs = []) {
  return declaredRoleOf(source) === 'Assembly' && tabs.includes('assemble') ? 'assemble' : null;
}

// The bodies to select for a part just inserted (HA-10): `idsFor(names)` gives the ids of the bodies those modules made in the build on screen
// (sceneContext.idsOfModules). null while the part is not drawn yet: its build has not come back, and the selection waits for it.
export function insertedSelection(name, idsFor) {
  if (!name || typeof idsFor !== 'function') return null;
  const ids = [...(idsFor([name]) || [])];
  return ids.length ? ids : null;
}

// Place on a face (audit AS-012, 2026-12-08): the inserted part's origin goes to the point clicked on a face of the assembly, so it lands where
// it is wanted instead of beside the model. `point` is the click in metres; the answer is the placement with dx, dy and dz in mm (the
// turn typed already is kept).
export function placementAt(point, placement = {}) {
  if (!Array.isArray(point) || point.length < 3 || !point.every(Number.isFinite)) return placement;
  const mm = value => `${Math.round(value * 1000 * 100) / 100} mm`;
  return { ...placement, dx: mm(point[0]), dy: mm(point[1]), dz: mm(point[2]) };
}
