// The second growth arrow of a plane-and-length feature (audit PF-032, 2026-12-08): SolidWorks draws one arrow per direction. Extrude's
// Direction 2 (end2 not "none": distance2 the other way) and its mid plane (distance is the whole thickness, half each way) get a second
// arrow from the plane, the other way, dragged like the first. The panel (ModuleForm.jsx) sends it with `mt-direction-hint`; the workspace
// turns it into metres (LibraryWorkspace.jsx) and the 3D view draws and drags it. Pure.
import { lengthText } from './moduleCommands.js';

const valueOf = (values, parameters, name) => String(values?.[name] ?? (parameters || []).find(row => row.name === name)?.default ?? '').trim();

// What the hint carries for the second arrow: { mid: true } for a mid plane, { second: '<Direction 2 length as typed>' }, or null.
export function secondArrow(hint, values, parameters = []) {
  if (!hint?.length2) return null;
  if (hint.end && valueOf(values, parameters, hint.end) === 'mid plane') return { mid: true };
  const end2 = valueOf(values, parameters, hint.end2);
  return end2 && end2 !== 'none' ? { second: valueOf(values, parameters, hint.length2) } : null;
}

// The field values a drag sets when it is about the second arrow (or a mid plane), else null (the first arrow's own drag).
// `detail`: { length (metres, positive), second }.
export function secondArrowDrag(hint, values, detail, { units = 'mm', decimals = 2 } = {}) {
  if (!hint?.length2 || !detail || !Number.isFinite(detail.length)) return null;
  const metres = Math.abs(detail.length);
  if (hint.end && String(values?.[hint.end] ?? '').trim() === 'mid plane') return { [hint.length]: lengthText(2 * metres, units, decimals) };   // either arrow: half the whole
  return detail.second ? { [hint.length2]: lengthText(metres, units, decimals) } : null;
}

// The arrows' lengths in metres from what the hint says: the first, and the second (or null). `typed` is the first length in metres or null.
export function arrowLengths(detail, typed, second) {
  if (detail?.mid) return { length: typed === null ? null : Math.abs(typed) / 2, length2: typed === null ? null : Math.abs(typed) / 2 };
  return { length: typed === null ? null : Math.abs(typed), length2: second === null || second === undefined ? null : Math.abs(second) };
}
