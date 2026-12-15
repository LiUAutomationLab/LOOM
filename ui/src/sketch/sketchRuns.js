// A run of dimensions from a line (gap audit 2026-12-13, DM-027): the steps that are square to a slanted line, and the ones that go to the near or far side of
// a circle or arc (Shift+click, as the single dimension does). The level and upright steps between points are in sketchClick.js.
import { addDimension, dimBase, edgesOf, lineGap, pointAt, pointLine } from './sketchModel.js';
import { gapLength } from './sketchArcCondition.js';

const PARALLEL = 1.7e-4;      // a hundredth of a degree
const straight = row => row?.t === 'line' || row?.t === 'axis', round = row => row?.t === 'circle' || row?.t === 'arc';
export const ORDINATE_STRAIGHT = 'An ordinate is level or upright. Use Baseline for a slanted line or the side of a circle.';

// Where line `name` runs: { at: its middle, way: unit vector }, or null.
export function lineWay(model, name) {
  const row = edgesOf(model).find(edge => edge.name === name && straight(edge)), a = row && pointAt(model, row.a), b = row && pointAt(model, row.b);
  const d = a && b && [b.u - a.u, b.v - a.v], size = d && Math.hypot(...d);
  return size > 1e-12 ? { at: [(a.u + b.u) / 2, (a.v + b.v) / 2], way: [d[0] / size, d[1] / size] } : null;
}
export const isSlanted = (model, edge) => { const run = straight(edge) && lineWay(model, edge.name); return Boolean(run) && Math.min(Math.abs(run.way[0]), Math.abs(run.way[1])) > PARALLEL; };
const along = (run, spot) => (spot[0] - run.at[0]) * run.way[0] + (spot[1] - run.at[1]) * run.way[1];

// One step: `pick` is { point } or { edge, shift, world }. `run`: { line: the line it starts from, last: { line } or { point, arcs }, count, row: a place in the row of
// values or null }. `step`: how far apart baseline rows stand. Returns { model, run, length } or { problem }.
export function lineStep(model, run, mode, pick, { step, spots = [], write }) {
  const zero = lineWay(model, run.line), edge = pick.edge;
  if (!zero) return { problem: 'The line the run starts from is gone. Esc, then start again.' };
  if (mode === 'ordinate') return { problem: ORDINATE_STRAIGHT };
  const from = mode === 'chain' ? run.last || { line: run.line } : { line: run.line };
  let fields, last;
  if (edge && straight(edge)) {
    if (edge.name === (from.line || run.line)) return { problem: 'That is the line it is measured from. Click another one.' };
    const other = lineWay(model, edge.name);
    if (!other || Math.abs(zero.way[0] * other.way[1] - zero.way[1] * other.way[0]) > PARALLEL) return { problem: 'That line is not parallel to the one the run starts from. Click a point on it instead.' };
    last = { line: edge.name };
    fields = from.line ? { kind: 'between', a: from.line, b: edge.name } : { kind: 'gap', a: from.point, b: edge.name, ...(from.arcs ? { arcs: from.arcs } : {}) };
  } else {
    const point = edge && round(edge) ? edge.c : pick.point?.name;
    if (!point) return { problem: 'Click a point, a line, a circle or an arc.' };
    if (!from.line) return { problem: 'In this chain a point or a circle comes after a line. Click a line, or use Baseline.' };
    const spot = pointAt(model, point), foot = pointLine(model, point, from.line)?.foot;
    if (!spot || !foot) return { problem: 'That point has no place yet.' };
    const facing = edge && pick.shift && (pick.world[0] - spot.u) * (foot[0] - spot.u) + (pick.world[1] - spot.v) * (foot[1] - spot.v) >= 0;
    const arcs = edge && pick.shift ? [{ condition: facing ? 'min' : 'max', edge: edge.name }] : null;
    last = { point, ...(arcs ? { arcs } : {}) };
    fields = { kind: 'gap', a: point, b: from.line, ...(arcs ? { arcs } : {}) };
  }
  const length = fields.kind === 'between' ? lineGap(model, fields.a, fields.b)?.distance : gapLength(model, fields.a, fields.b, fields.arcs);
  if (!(length > 1e-9)) return { problem: 'There is no distance to measure there.' };
  const far = Math.max(...spots.map(point => along(zero, [point.u, point.v])), 0), placed = run.row ? along(zero, run.row) : far + 1.6 * step, side = placed < 0 ? -1 : 1;
  const row = placed + (mode === 'baseline' ? side * run.count * step : 0), base = dimBase(model, fields), slide = row - along(zero, base);
  return { model: addDimension(model, { ...fields, at: [zero.way[0] * slide, zero.way[1] * slide] }, write(length)), run: { ...run, last, count: run.count + 1 }, length };
}
