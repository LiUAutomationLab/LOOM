// Inspect for what the sketch is meant to become (audit SK-097): an extrude, a revolve, a sweep path or a loft section each ask something else of it.
// The places it finds are shown as the general checks are (sketchChecks.js): { kind, at, edges, message }.
import { lengthNumber, lengthValue } from '../format.js';
import { sketchChecks } from './sketchChecks.js';
import { outlineOf } from './sketchDimKinds.js';
import { edgesOf, isConstruction, pointAt } from './sketchModel.js';

export const USES = [['extrude', 'Extrude'], ['revolve', 'Revolve'], ['path', 'Sweep path'], ['section', 'Loft section']];
const gap = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);

export function featureChecks(model, samples = {}, use = 'extrude', options = {}) {
  const { tolerance = 1e-7, display = { units: 'mm', decimals: 2 } } = options, where = at => `${lengthNumber(at[0], display)}, ${lengthValue(at[1], display)}`;
  const general = sketchChecks(model, samples, options), drawn = edgesOf(model).filter(edge => edge.t !== 'axis' && !isConstruction(model, edge.name));
  const rows = drawn.map(edge => ({ edge, line: samples[edge.name]?.length > 1 ? samples[edge.name] : outlineOf(model, edge) })).filter(row => row.line?.length > 1);
  const say = (message, at = [0, 0], edges = [], kind = 'use') => ({ kind, at, edges, message });
  if (!rows.length) return [say('Nothing is drawn yet that this can use (construction lines do not count).')];
  // the places where shapes meet, and which shapes meet there
  const places = [];
  for (const row of rows) if (gap(row.line[0], row.line.at(-1)) > tolerance) for (const end of [row.line[0], row.line.at(-1)]) { const there = places.find(place => gap(place.at, end) < tolerance * 10); if (there) there.rows.push(row); else places.push({ at: end, rows: [row] }); }
  const groups = new Map(rows.map(row => [row, row])), root = row => { while (groups.get(row) !== row) row = groups.get(row); return row; };
  for (const place of places) for (const row of place.rows.slice(1)) groups.set(root(row), root(place.rows[0]));
  const runs = [...new Set(rows.map(root))];
  if (use === 'path') {
    const out = general.filter(row => row.kind !== 'open');
    for (const place of places) if (place.rows.length > 2) out.push(say(`${place.rows.length} shapes meet at ${where(place.at)}. A path has no branches.`, place.at, place.rows.map(row => row.edge.name)));
    if (runs.length > 1) out.push(...runs.slice(1).map(run => say(`${run.edge.name} at ${where(run.line[0])} is not joined to the rest. A path is one run.`, run.line[0], [run.edge.name])));
    return out;
  }
  if (use === 'section') return runs.length > 1 ? [...general, say(`This sketch has ${runs.length} separate outlines. A loft section is one.`, runs[1].line[0], runs.map(run => run.edge.name))] : general;
  if (use !== 'revolve') return general;
  const axes = model.items.filter(item => item.t === 'axis');
  if (!axes.length) return [...general, say('There is no centre line. Draw one, or pick another axis in Revolve.')];
  const crossed = axes.map(axis => {
    const a = pointAt(model, axis.a), b = pointAt(model, axis.b), l = Math.hypot(b.u - a.u, b.v - a.v) || 1, off = p => ((p[0] - a.u) * (b.v - a.v) - (p[1] - a.v) * (b.u - a.u)) / l;
    const spots = rows.flatMap(row => row.line.map(p => ({ p, row, off: off(p) }))), left = spots.filter(spot => spot.off < -tolerance * 10), right = spots.filter(spot => spot.off > tolerance * 10);
    const less = left.length && right.length ? (Math.max(...left.map(spot => -spot.off)) < Math.max(...right.map(spot => spot.off)) ? left : right) : null;
    return less && { axis, far: less.reduce((best, spot) => (Math.abs(spot.off) > Math.abs(best.off) ? spot : best)) };
  });
  if (crossed.some(row => !row)) return general;      // one of the centre lines has the outline on one side
  const { axis, far } = crossed[0];
  return [...general, say(`The outline is on both sides of centre line ${axis.name}: ${far.row.edge.name} reaches ${lengthValue(Math.abs(far.off), display)} across it at ${where(far.p)}. Keep it on one side.`, far.p, [far.row.edge.name])];
}
