// Keep a measurement on the model (audit DM-121, DM-131): the Measured value step that the picks of the Measure panel make, on one body or between two parts.
// It is drawn on the model as a reference dimension, follows it, and later steps can read it.
import { pickToken } from './moduleCommands.js';

const OF = { body: 'body', face: 'face', edge: 'edge', vertex: 'corner' };

/** { bindings } for the step, or { problem } saying why these picks cannot be kept. `items`: what the server found at each pick (report.items). */
export function keptMeasurement(picks = [], items = [], { mode = 'min', project = '' } = {}) {
  if (!picks.length || items.length !== picks.length) return { problem: 'Pick something to measure first.' };
  if (picks.length > 2) return { problem: 'One or two picks can be kept.' };
  if (picks.some(pick => !pick.solid)) return { problem: 'This body is not made by a step of this file. Open its own file to keep the measurement there.' };
  if (picks.length === 2 && (mode === 'max' || project)) return { problem: 'Only the shortest distance and centre to centre can be kept.' };
  const place = (pick, item) => `[${pickToken(item.point_m || pick.point, item.kind === 'face' ? item.normal || pick.way : undefined)}]`;
  const [a, b] = picks, [x, y] = items, out = { solid: a.solid, of: `"${OF[x.kind] || 'face'}"` };
  const same = b && b.solid === a.solid && x.kind !== 'body' && y.kind !== 'body';
  if (x.kind !== 'body') out.at = same ? `[${place(a, x).slice(1, -1)}, ${place(b, y).slice(1, -1)}]` : place(a, x);
  if (b) {
    out.otherOf = `"${OF[y.kind] || 'face'}"`;
    if (!same) { out.other = b.solid; if (y.kind !== 'body') out.otherAt = place(b, y); }
    if (mode === 'centre') out.how = '"centres"';
  }
  return { bindings: out };
}

/** What a kept measurement shows on the model, from its outputs in the build: its distance, else its angle, length, size or mass, in brackets as a reference dimension. */
export function keptReading(outputs = {}, shown) {
  if (outputs.distance > 0) return shown(outputs.distance, 'm');
  if (Number.isFinite(outputs.angle)) return shown(outputs.angle * 180 / Math.PI, 'deg');
  if (Number.isFinite(outputs.distance)) return shown(outputs.distance, 'm');
  if (outputs.radius > 0) return `R${shown(outputs.radius, 'm')}`;
  if (outputs.length > 0) return shown(outputs.length, 'm');
  if (outputs.mass > 0) return shown(outputs.mass, 'kg');
  if (outputs.volume > 0) return shown(outputs.volume, 'm3');
  return outputs.area > 0 ? shown(outputs.area, 'm2') : '';
}
