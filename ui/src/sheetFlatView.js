// Sheet > Flat view (audit SM-012, 2026-12-08): the pure part of the flat-view panel (SheetFlatPanel.jsx). The server lays each sheet-metal part
// out flat and lists its bends (analysis kind sheet-flat, mtstudio/kernel/geometry_sheet_flatview.py); this module turns that into the drawing,
// the rows of the bend list, the lines the 3D view draws, and finds the bend a click on the part names. Nothing here changes the model.
import { analysisUrl } from './analysisPanelModel.js';
import { angleShown, lengthValue } from './format.js';

export const flatViewUrl = path => analysisUrl(path, 'sheet-flat', {});

export const BEND_COLOURS = { up: '#2f9e5b', down: '#d9822b' };
export const PICKED_COLOUR = '#2878ff';

// A bend is named by its part (index in the view's parts) and its number in that part's list (1 first, as the bend table numbers them).
export const sameBend = (a, b) => Boolean(a && b && a.part === b.part && a.number === b.number);

// The rows of the bend list, worded for the file's units: number, direction, angle, inside radius, bend line length and flange length.
export function bendRows(part, display) {
  return (part?.bends || []).map(bend => ({
    number: bend.number, direction: bend.direction === 'down' ? 'Down' : 'Up', angle: angleShown(bend.angle, { decimals: 2 }),
    radius: lengthValue(bend.radius / 1000, display), length: lengthValue(bend.length / 1000, display), flange: lengthValue(bend.flange / 1000, display), on: bend.on,
  }));
}

// The drawing's viewBox (millimetres, y flipped so the flat pattern reads as it lies in its base plane) with a margin round the blank.
export function viewBoxOf(part, margin = 0.06) {
  const [x0, y0, x1, y1] = part?.box || [0, 0, 0, 0];
  const pad = Math.max(x1 - x0, y1 - y0, 1) * margin;
  return [x0 - pad, -(y1 + pad), x1 - x0 + 2 * pad, y1 - y0 + 2 * pad].map(value => Math.round(value * 1000) / 1000).join(' ');
}

// One outline item as an SVG path (the y axis flipped): a line, a whole circle, or an arc drawn counter-clockwise from `from` to `to` degrees.
export function outlinePath(item) {
  const at = (x, y) => `${round(x)} ${round(-y)}`;
  if (item.kind === 'line') return `M${at(...item.a)}L${at(...item.b)}`;
  const [cx, cy] = item.centre, r = item.radius;
  if (item.kind === 'circle') return `M${at(cx + r, cy)}A${round(r)} ${round(r)} 0 1 0 ${at(cx - r, cy)}A${round(r)} ${round(r)} 0 1 0 ${at(cx + r, cy)}`;
  const sweep = ((item.to - item.from) % 360 + 360) % 360 || 360;
  const point = degrees => at(cx + r * Math.cos(degrees * Math.PI / 180), cy + r * Math.sin(degrees * Math.PI / 180));
  return `M${point(item.from)}A${round(r)} ${round(r)} 0 ${sweep > 180 ? 1 : 0} 0 ${point(item.from + sweep)}`;   // counter-clockwise in the plane is clockwise on screen once y is flipped
}
const round = value => Math.round(value * 1000) / 1000;

// Where a bend line lies on the part the 3D view shows: laid flat in place (Sheet > Flatten on, or a flat pattern) or folded.
const lineOf = (part, bend, laid) => (laid || part.flat ? bend.laid : bend.folded);

// The bend a click on the part names: the nearest bend line of the clicked body within its reach (or `snap`, a few pixels in metres), else null.
export function nearestBend(parts, body, point, laid = false, snap = 0) {
  let best = null;
  const named = body != null && (parts || []).some(part => String(part.id) === String(body));   // a body the view does not know: any part may hold the bend
  (parts || []).forEach((part, index) => {
    if (named && String(part.id) !== String(body)) return;
    for (const bend of part.bends || []) {
      const distance = segmentDistance(point, ...lineOf(part, bend, laid));
      if (distance <= Math.max(bend.reach || 0, snap) && (!best || distance < best.distance)) best = { part: index, number: bend.number, distance };
    }
  });
  return best && { part: best.part, number: best.number };
}

function segmentDistance(p, a, b) {
  const ab = b.map((c, i) => c - a[i]), ap = p.map((c, i) => c - a[i]);
  const length = ab.reduce((sum, c) => sum + c * c, 0);
  const t = length > 0 ? Math.min(1, Math.max(0, ab.reduce((sum, c, i) => sum + c * ap[i], 0) / length)) : 0;
  return Math.hypot(...p.map((c, i) => c - (a[i] + t * ab[i])));
}

// What the 3D view draws (an analysis overlay, model metres): every bend line in its direction's colour, the picked one thick and labelled.
export function bendOverlay(parts, picked, laid = false) {
  const lines = [], markers = [];
  (parts || []).forEach((part, index) => {
    for (const bend of part.bends || []) {
      const points = lineOf(part, bend, laid), chosen = sameBend(picked, { part: index, number: bend.number });
      lines.push({ points, color: chosen ? PICKED_COLOUR : BEND_COLOURS[bend.direction] || BEND_COLOURS.up, width: chosen ? 5 : 2 });
      if (chosen) markers.push({ at: points[0].map((c, i) => (c + points[1][i]) / 2), label: `${parts.length > 1 ? part.label + ': ' : ''}bend ${bend.number}`, color: PICKED_COLOUR });
    }
  });
  return { lines, markers, xray: true };
}
