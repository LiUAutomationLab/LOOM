// A hole placed by distances from two edges (HoleAtPoints, IsoHoleSeries, HoleWizard, CylinderAt: edgeAt and edgeDistances, Audit PF-026) shows
// those distances as dimensions in the 3D view while its panel is open (round 3, 2026-12-09), as SolidWorks shows a hole's sketch point
// dimensioned to the edges: a line from each picked edge square to the hole's centre, with the distance on it.
// The centre is worked out as the kernel does (geometry_placed_features.point_from_edges): on the face under the click (its normal is the
// pick's direction), `distance` in from each edge, measured square to the edge within the face, on the side the click is.
import { parseDirectedPicks } from './moduleCommands.js';
import { parseLength } from './format.js';

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sub = (a, b) => a.map((c, i) => c - b[i]);
const unit = a => { const n = Math.hypot(...a); return n > 1e-12 ? a.map(c => c / n) : null; };

// The items of a typed list "[10 mm, 15 mm]" as text, or [].
const listOf = text => { const value = String(text ?? '').trim(); return value.startsWith('[') && value.endsWith(']') ? value.slice(1, -1).split(',').map(item => item.trim()).filter(Boolean) : []; };

// The classes whose panel shows them: any with both rows.
export const hasEdgeDims = (rows = []) => rows.some(row => row.name === 'edgeAt') && rows.some(row => row.name === 'edgeDistances');

// The dimension lines: [{ from (on the edge), to (the hole's centre), label, value (metres) }] in model metres; [] when the picks or the
// distances are not there yet (or name parallel edges). `display`: the document's { units } for a bare number.
export function edgeDimensionLines(values = {}, display) {
  const holes = parseDirectedPicks(values.at) || [], edges = parseDirectedPicks(values.edgeAt) || [];
  const typed = listOf(values.edgeDistances), lengths = typed.map(text => parseLength(text, display));
  if (edges.length !== 2 || !holes.length || typed.length < 2 || lengths.some(value => !Number.isFinite(value))) return [];
  const lines = [];
  for (let index = 0; index < Math.min(holes.length, Math.floor(typed.length / 2)); index++) {
    const hole = holes[index], normal = unit(hole.direction);
    if (!normal) continue;
    const rows = [], rights = [], inwards = [];
    let usable = true;
    for (const [k, edge] of edges.entries()) {
      const along = unit(edge.direction);
      if (!along || Math.abs(dot(along, normal)) > 1e-6) { usable = false; break; }      // the edge must lie in the face
      let inward = unit(cross(normal, along));
      if (dot(sub(hole.point, edge.point), inward) < 0) inward = inward.map(c => -c);
      rows.push(inward); inwards.push(inward); rights.push(lengths[2 * index + k] + dot(edge.point, inward));
    }
    if (!usable) continue;
    rows.push(normal); rights.push(dot(hole.point, normal));
    const det = dot(rows[0], cross(rows[1], rows[2]));
    if (Math.abs(det) <= 1e-12) continue;                                                     // parallel edges: no one centre
    const columns = [cross(rows[1], rows[2]), cross(rows[2], rows[0]), cross(rows[0], rows[1])];
    const centre = [0, 1, 2].map(i => (rights[0] * columns[0][i] + rights[1] * columns[1][i] + rights[2] * columns[2][i]) / det);
    for (let k = 0; k < 2; k++) {
      const value = lengths[2 * index + k];
      lines.push({ from: centre.map((c, i) => c - value * inwards[k][i]), to: centre, label: typed[2 * index + k], value });
    }
  }
  return lines;
}
