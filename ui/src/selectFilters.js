// The selection filter's reference-geometry switches (View > Select, Preferences > Design > Selecting): planes, axes and lines,
// sketches (with their profiles and curves) and points can each be switched off, so a click in the 3D view goes through them to the
// body behind, as SolidWorks' selection filter toolbar (F5) has them. Audit PF-055 (2026-12-08).
// The construction geometry the 3D view draws (constructionGeometry.js) has ids `construction:<module>:<n|planeN|pointN>`; the kind
// comes from the build's items, so a sketch's curve counts as a sketch and a plane's square as a plane. The origin planes are `planes`.
export const REFERENCE_FILTERS = [
  ['select.planes', 'Planes', ['planes']],
  ['select.axes', 'Axes and lines', ['lines']],
  ['select.sketches', 'Sketches', ['sketches', 'profiles', 'curves']],
  ['select.points', 'Points', ['points']],
  ['select.dimensions', 'Dimensions', ['dimensions']],   // the sketch dimension labels in the 3D view (sketchOverlay.js, Round 3 PF-055)
];
const SETTING_OF = new Map(REFERENCE_FILTERS.flatMap(([setting, , kinds]) => kinds.map(kind => [kind, setting])));

// The construction kind of a picked id, or null for anything else (a body, a face ...). `items`: constructionItems(...) rows {module, kind}.
export function constructionKind(id, items = []) {
  const match = /^construction:([^:]+):(.*)$/.exec(String(id || ''));
  if (!match) return null;
  if (match[2].startsWith('plane')) return 'planes';
  if (match[2].startsWith('point')) return 'points';
  return items.find(item => item.module === match[1])?.kind || 'curves';
}

// Whether a pick of a construction `kind` may be selected under the settings `values` (anything not switched off may).
export const kindAllowed = (kind, values = {}) => !kind || values[SETTING_OF.get(kind)] !== false;
export const pickAllowed = (id, items, values) => kindAllowed(constructionKind(id, items), values);
