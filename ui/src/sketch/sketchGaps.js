// Pure helpers for the sketch gaps found in the SolidWorks Help pages (docs/sketching/SOLIDWORKS_HELP_PAGES_2026-11-21.md), kept out of
// SketchEditor.jsx so they can be tested without a browser (ui/test-sketch-gaps.mjs):
//   1. Trim with "keep trimmed pieces as construction" and "ignore construction geometry"
//   2. the radius / diameter a centre line pick measures by the side the value is placed on, and the R / Ø sign it is drawn with
//   3. override dimensions on drag (the driving value follows the drag instead of holding the shape back)
//   4. geometry patterns with instances to skip (linear, circular) and the orbs that stand for the instances
//   5. the magnifier's view of the sketch
//   6. Select over Geometry
import { keepSizeName, sizeBody } from './sizeName.js';
import { ORIGIN, addDimension, addEdge, addPoint, angleOf, axisSide, copyEdges, edgesOf, isCentreLine, isConstruction, measure, patternEdges, cornerTrim, strayOf, trimBetween, pointAt, pointsOf, readDegrees, readPattern, setConstruction, shapeOfEdge, trimEdge, trimPathHits, writtenOut } from './sketchModel.js';
import { copyOf } from './blockText.js';
import { keptOval, ovalOf } from './sketchEllipseTrim.js';
import { TAU, param, pointAtParam } from './sketchIntersect.js';
import { mtAngle, mtMillimetres } from '../format.js';

// ---------------------------------------------------------------- 1. Trim options
// The point at (u, v): one already there (or the origin), else a new one. Returns [model, name].
function pointHere(model, u, v) {
  if (Math.hypot(u, v) < 1e-7) return [model, ORIGIN];
  const found = pointsOf(model).find(p => Math.hypot(p.u - u, p.v - v) < 1e-7);
  return found ? [model, found.name] : addPoint(model, u, v);
}
const EPS = 1e-6;
// The parts of 0..length that no interval covers.
export function gapsOf(intervals, length) {
  const gaps = []; let at = 0;
  for (const [from, to] of [...intervals].sort((a, b) => a[0] - b[0])) { if (from - at > EPS) gaps.push([at, from]); at = Math.max(at, to); }
  if (length - at > EPS) gaps.push([at, length]);
  return gaps;
}

// Trim as the Trim PropertyManager has it. options.keepConstruction: the part that is cut away stays as construction geometry (a line or arc
// of its own, on the same carrier) instead of going. options.ignoreConstruction: a construction edge is left alone. A trimmed construction edge
// leaves construction pieces. A spline cut in the middle cannot keep its middle (it is refitted in pieces): it is trimmed as before.
export function trimWithOptions(whole, name, u, v, samples = null, options = {}) {
  if (copyOf(whole, name)) return whole;      // one line of a block's copy cannot be cut alone (SK-114)
  const model = writtenOut(whole, [name]), cut = trimmedWith(model, name, u, v, samples, options);      // a side of a shape kept as one statement: the shape's own lines first (SK-031)
  return cut === model ? whole : cut;
}
function trimmedWith(model, name, u, v, samples, options) {
  const { keepConstruction = false, ignoreConstruction = false } = options;
  const edge = edgesOf(model).find(item => item.name === name && ['line', 'arc', 'circle', 'ellipse', 'spline'].includes(item.t));
  if (!edge) return model;
  const wasConstruction = isConstruction(model, name);
  if (ignoreConstruction && wasConstruction) return model;
  const trimmed = trimEdge(model, name, u, v, samples);
  if (trimmed === model) return model;
  if (ovalOf(model, name)) return keepConstruction ? keptOval(model, trimmed, name) : trimmed;
  const had = new Set(model.items), pieces = edgesOf(trimmed).filter(row => !had.has(row));
  if (!pieces.length) return keepConstruction ? setConstruction(model, name, true) : trimmed;      // nothing was left: the whole edge is the cut part
  let m = trimmed;
  if (wasConstruction) for (const piece of pieces) m = setConstruction(m, piece.name, true);
  if (!keepConstruction || edge.t === 'spline') return m;
  return keepCutAsConstruction(model, m, edge, pieces);
}

// What was cut from `edge` (a line, arc or circle of `model`) stays as construction geometry in `m`, the model after the cut: `pieces` are the rows
// of `m` that are left of it. The parts of the edge no piece covers get a construction line or arc of their own on the same carrier.
function keepCutAsConstruction(model, m, edge, pieces) {
  const shape = shapeOfEdge(model, edge), at = point => { const p = pointAt(m, point); return [p.u, p.v]; };
  let length, intervals, circleArc = null;
  if (edge.t === 'line') {
    length = 1; intervals = pieces.filter(row => row.t === 'line').map(row => [param(shape, at(row.a)), param(shape, at(row.b))].sort((a, b) => a - b));
  } else if (edge.t === 'arc') {
    length = shape.sweep;
    const along = point => { const t = param(shape, point); return t > TAU - 1e-7 ? 0 : t; };
    intervals = pieces.filter(row => row.t === 'arc').map(row => { const from = along(at(row.a)); let to = along(at(row.b)); if (to < from - 1e-9) to = length; return [from, Math.min(to, length)]; });
  } else {      // a circle cut open: one arc is left, the other way round is the cut part
    const kept = pieces.find(row => row.t === 'arc');
    if (!kept) return m;
    circleArc = kept;
  }
  const keep = (a, b, fields) => { const [withEdge, made] = addEdge(m, fields.t, { ...fields.fields, a, b }); m = setConstruction(withEdge, made, true); };
  if (circleArc) keep(circleArc.b, circleArc.a, { t: 'arc', fields: { c: circleArc.c, cw: false } });
  else {
    for (const [from, to] of gapsOf(intervals, length)) {
      const [p, q] = [from, to].map(t => pointAtParam(shape, t));
      let a, b; [m, a] = pointHere(m, p[0], p[1]); [m, b] = pointHere(m, q[0], q[1]);
      if (a === b) continue;
      keep(a, b, edge.t === 'line' ? { t: 'line', fields: {} } : { t: 'arc', fields: { c: edge.c, cw: edge.cw } });
    }
  }
  return m;
}

// What a trim has to say besides the drawing: a spline that could not be kept within 0.01 mm of where it was, and handles that went. '' when there is nothing.
export function trimNote(before, after, samples = null) {
  const moved = strayOf(before, after, samples) * 1000, gone = before.items.some(item => item.t === 'spline' && item.handles?.length && !after.items.includes(item));
  return [moved > 0.01 ? `What is left of the spline moved by up to ${moved.toPrecision(2)} mm.` : '', gone ? 'Its handles are gone; points hold its shape now.' : ''].filter(Boolean).join(' ');
}
// Corner, Inside and Outside trim with the same options as trimWithOptions (S-i). `names` are the edges the variant cuts (corner: both; inside or
// outside: the one cut between its bounds), `run(model)` does the cut. Ignore: when a cut edge is construction nothing happens. Otherwise what was cut
// from each edge stays as construction when keepConstruction asks for it, and the pieces of a construction edge are construction.
export function ignoredByTrim(model, names, options = {}) {
  return Boolean(options.ignoreConstruction) && names.some(name => isConstruction(model, name));
}
export function trimVariantWith(whole, names, run, options = {}) {
  if (ignoredByTrim(whole, names, options) || names.some(name => copyOf(whole, name))) return whole;
  const model = writtenOut(whole, names), after = run(model);
  if (after === model) return whole;
  const had = new Set(model.items);
  let m = after;
  for (const name of names) {
    if (options.keepConstruction && ovalOf(model, name)) m = keptOval(model, m, name);
    const edge = edgesOf(model).find(item => item.name === name && ['line', 'arc', 'circle'].includes(item.t));
    if (!edge) continue;
    const shape = shapeOfEdge(model, edge), tol = 1e-7;
    const onCarrier = row => {
      if (row.t !== (edge.t === 'circle' ? 'arc' : edge.t)) return false;
      const a = pointAt(after, row.a), b = pointAt(after, row.b);
      if (edge.t === 'line') return [a, b].every(p => p && Math.abs(((p.u - shape.a[0]) * (shape.b[1] - shape.a[1]) - (p.v - shape.a[1]) * (shape.b[0] - shape.a[0])) / (Math.hypot(shape.b[0] - shape.a[0], shape.b[1] - shape.a[1]) || 1)) < tol);
      const c = pointAt(after, row.c);
      if (!c || Math.hypot(c.u - shape.c[0], c.v - shape.c[1]) > tol) return false;
      return !a || Math.abs(Math.hypot(a.u - shape.c[0], a.v - shape.c[1]) - shape.r) < tol;
    };
    const pieces = edgesOf(after).filter(row => !had.has(row) && onCarrier(row));
    if (isConstruction(model, name)) for (const piece of pieces) m = setConstruction(m, piece.name, true);
    if (options.keepConstruction) m = keepCutAsConstruction(model, m, edge, pieces);
  }
  return m;
}
export const cornerTrimWith = (model, nameA, clickA, nameB, clickB, options = {}) => trimVariantWith(model, [nameA, nameB], m => cornerTrim(m, nameA, clickA, nameB, clickB, options.samples), options);
export const trimBetweenWith = (model, boundA, boundB, edgeName, keep, click, options = {}) => trimVariantWith(model, [edgeName], m => trimBetween(m, boundA, boundB, edgeName, keep, click, options.samples), options);

// Power trim along a dragged path with the same options: every piece the path crosses is trimmed as if clicked there (trimAlongPath, with trimWithOptions).
export function trimPathWith(model, path = [], samples = {}, options = {}) {
  let m = model;
  const tried = new Set();
  for (let round = 0; round < 200; round++) {
    const hit = trimPathHits(m, path, samples).find(row => !tried.has(`${row.edge}@${row.u.toFixed(9)},${row.v.toFixed(9)}`));
    if (!hit) break;
    tried.add(`${hit.edge}@${hit.u.toFixed(9)},${hit.v.toFixed(9)}`);
    m = trimWithOptions(m, hit.edge, hit.u, hit.v, samples, options);
  }
  return m;
}

// ---------------------------------------------------------------- 2. Radial and diametric dimensions to a centre line
// A point picked with a centre line, then a click to place the value: on the same side of the centre line as the point it measures the distance
// to the line (a radius: the usual revolve profile), beyond it the whole width across it (a diameter). target: { toLine, a }. null when the
// pick is not a point and a centre line, or the point lies on the line.
export function radialKind(model, target, world) {
  if (!target?.toLine || !target.a) return null;
  const axis = edgesOf(model).find(row => row.name === target.toLine);
  const p = pointAt(model, target.a), side = isCentreLine(model, axis) && p ? axisSide(model, axis.name, [p.u, p.v]) : 0;
  if (!side) return null;
  return axisSide(model, axis.name, world) === -side ? 'diameter' : 'radius';
}

// The sign a distance dimension is drawn with: 'R' when it measures from a point to a centre line square to it (a radius), 'Ø' when it measures
// between a point and its mirror image across a centre line (a diameter); '' for any other distance. `item` is a model dim row.
export function radialSign(model, item) {
  if (!item || item.t !== 'dim' || !['dx', 'dy', 'distance'].includes(item.kind)) return '';
  const p = pointAt(model, item.a), q = pointAt(model, item.b);
  if (!p || !q) return '';
  const span = [q.u - p.u, q.v - p.v], length = Math.hypot(...span);
  if (length < 1e-12) return '';
  for (const axis of edgesOf(model).filter(row => isCentreLine(model, row))) {
    const a = pointAt(model, axis.a), b = pointAt(model, axis.b);
    if (!a || !b) continue;
    const run = [b.u - a.u, b.v - a.v], size = Math.hypot(...run) || 1;
    const way = item.kind === 'dx' ? [1, 0] : item.kind === 'dy' ? [0, 1] : [span[0] / length, span[1] / length];      // the direction the value measures along
    if (Math.abs((way[0] * run[0] + way[1] * run[1]) / size) > 1e-6) continue;      // it must run square to the centre line
    const on = point => axisSide(model, axis.name, [point.u, point.v]) === 0;
    if (on(p) !== on(q)) return 'R';
    const paired = model.items.some(row => row.t === 'symmetric' && row.line === axis.name && [row.a, row.b].sort().join() === [item.a, item.b].sort().join());
    if (paired) return 'Ø';
  }
  return '';
}

// ---------------------------------------------------------------- 3. Override dimensions on drag
// "25 mm", "w = 25 mm" or "25": { name, mm } for a dimension text that is only a number (an expression, a parameter reference or a half such as
// "(60 mm)/2" is not, and cannot be overridden by a drag). null otherwise.
export function plainDimension(text) {
  const match = /^\s*(?:(#?[A-Za-z_]\w*)\s*:?=\s*)?(-?\d*\.?\d+)\s*(?:mm)?\s*$/.exec(String(text ?? ''));
  return match ? { name: match[1] || '', mm: Number(match[2]) } : null;
}
// The text of a dimension with its value changed to `mm` (the name, if it has one, is kept); null when the text is not a plain number.
export function rewriteDimension(text, mm) {
  const plain = plainDimension(text);
  if (!plain) return null;
  const value = mtMillimetres(mm, 3, ' ');
  return plain.name ? `${plain.name} ${/:=/.test(text) ? ':=' : '='} ${value}` : value;
}
const spanOf = (model, item) => {
  const p = pointAt(model, item.a), q = pointAt(model, item.b);
  if (!p || !q) return null;
  // dx and dy are signed in the language (Q.u - P.u = V): a point below or left of the one it is measured from holds a negative value, and a
  // drag that measured it unsigned wrote the value back positive, which flipped the point to the other side
  return item.kind === 'dx' ? q.u - p.u : item.kind === 'dy' ? q.v - p.v : Math.hypot(q.u - p.u, q.v - p.v);
};
const lineNamed = (model, name) => edgesOf(model).find(row => row.name === name && (row.t === 'line' || row.t === 'axis'));
// The degrees a plain angle dimension holds: "30" in the statement, or an entry of the angles list that is only a number. NaN for a name, an expression or a parameter.
export function plainAngle(model, item) {
  const text = String(item.value).startsWith('@') ? (model.angles || [])[Number(String(item.value).slice(1))] : item.value;
  return readDegrees(sizeBody(text));
}
// What a dimension measures now, in mm (or degrees for an angle); null when it cannot be measured (a missing point or edge).
export function measuredNow(model, item) {
  if (item.kind === 'angle') {
    const a = lineNamed(model, item.a), b = item.b ? lineNamed(model, item.b) : null;
    if (!a || (item.b && !b)) return null;
    const degrees = b ? angleOf(model, b, a) : angleOf(model, a);
    return Number.isFinite(degrees) ? degrees : null;
  }
  if (item.kind === 'radius' || item.kind === 'diameter') {
    const edge = edgesOf(model).find(row => row.name === item.edge && (row.t === 'arc' || row.t === 'circle')), got = edge && measure(model, edge);
    return got?.radius ? Number((got.radius * (item.kind === 'diameter' ? 2000 : 1000)).toFixed(3)) : null;
  }
  const span = spanOf(model, item);
  return span === null ? null : Number((span * (item.across ? 2000 : 1000)).toFixed(3));      // across a centre line: the whole width (DM-013)
}
// The plain value a dimension holds (mm, or degrees for an angle), or null when it is a name, an expression or a parameter, which a drag cannot override.
// A value written in the statement itself counts when it is millimetres ("12mm"); a bare number there is metres and is left alone.
const literalMm = text => { const match = /^(-?\d*\.?\d+)mm$/.exec(String(text ?? '')); return match ? Number(match[1]) : null; };
function plainValue(model, item) {
  if (item.kind === 'angle') { const degrees = plainAngle(model, item); return Number.isFinite(degrees) ? degrees : null; }
  if (!String(item.value).startsWith('#')) return literalMm(item.value);
  const plain = plainDimension(model.dims[Number(String(item.value).slice(1))]);
  return plain ? plain.mm : null;
}
// Does dragging `moving` (a Set of point names) change what this dimension measures? Distances: one end moves and the other stays. An arc's radius or
// diameter: its centre or one end moves alone (all three together, or only the point on the rim, keep it). An angle: a line it uses is stretched or
// turned, one end moving while the other stays (moving a whole line only slides it).
function changesWith(model, item, moving) {
  if (item.kind === 'dx' || item.kind === 'dy' || item.kind === 'distance') return moving.has(item.a) !== moving.has(item.b);
  if (item.kind === 'radius' || item.kind === 'diameter') {
    const arc = edgesOf(model).find(row => row.name === item.edge && row.t === 'arc');
    if (!arc) return false;
    const [c, a, b] = [moving.has(arc.c), moving.has(arc.a), moving.has(arc.b)];
    return (c || a || b) && !(c && a && b) && !(b && !c && !a);
  }
  if (item.kind === 'angle') return [item.a, item.b].filter(Boolean).some(name => { const row = lineNamed(model, name); return row && moving.has(row.a) !== moving.has(row.b); });
  return false;
}
// The driving dimensions (distances, an arc's radius or diameter, angles between lines) that a drag of `points` changes and whose value is a plain number.
export function overridable(model, points) {
  const moving = new Set(points), found = [];
  model.items.forEach((item, index) => {
    if (item.t !== 'dim' || item.driven || item.ordinate || !['dx', 'dy', 'distance', 'radius', 'diameter', 'angle'].includes(item.kind)) return;
    if (!changesWith(model, item, moving) || plainValue(model, item) === null || measuredNow(model, item) === null) return;
    found.push(index);
  });
  return found;
}
// The dimensions are set aside for the drag: they become reference (driven) dimensions, which measure and hold nothing, so the pointer is not pulled
// back. Returns { model, held: [item index, ...] }.
export function suspendDims(model, points) {
  const held = overridable(model, points);
  return held.length ? { model: { ...model, items: model.items.map((item, index) => held.includes(index) ? { ...item, driven: true } : item) }, held } : { model, held };
}
// The same angle as `now`, turned by whole turns to lie nearest `before`, so a line dragged through 180 degrees does not flip the sign the dimension was written with.
const nearTurn = (now, before) => now + 360 * Math.round((before - now) / 360);
// At the end of the drag the held dimensions drive again, with the value the drag made. Returns { model, changed: [{ index, from, to, unit }] } (mm, or degrees).
export function restoreDims(model, held) {
  const dims = [...model.dims], angles = [...(model.angles || [])], changed = [];
  const items = model.items.map((item, index) => {
    if (!held.includes(index) || item.t !== 'dim') return item;
    const { driven, ...rest } = item, now = measuredNow(model, item), before = plainValue(model, item);
    if (now === null || before === null) return rest;
    if (item.kind === 'angle') {
      const to = Number(nearTurn(now, before).toFixed(3));
      if (Math.abs(to - before) <= 5e-4) return rest;
      changed.push({ index, from: before, to, unit: 'deg' });
      if (String(item.value).startsWith('@')) { const at = Number(String(item.value).slice(1)); angles[at] = keepSizeName(angles[at], String(to)); return rest; }
      return { ...rest, value: String(to) };
    }
    if (Math.abs(now - before) <= 5e-4) return rest;
    changed.push({ index, from: before, to: now, unit: 'mm' });
    if (!String(item.value).startsWith('#')) return { ...rest, value: mtMillimetres(now, 3) };
    const slot = Number(String(item.value).slice(1)); dims[slot] = rewriteDimension(dims[slot], now);
    return rest;
  });
  return { model: { ...model, items, dims, angles }, changed };
}

// ---------------------------------------------------------------- 4. Geometry patterns with skipped instances
// The copies a linear pattern (readPattern's rule) makes beyond the original, as { key: 'i,j', i, j, du, dv }: i steps along the first direction, j along
// the second, the same places patternEdges puts them (so a skipped one is the one the orb shows).
export function linearInstances(rule) {
  if (!rule) return [];
  const { count, du, dv, count2 = 1, du2 = 0, dv2 = 0, align = 'left', reversed = false } = rule, turn = reversed ? -1 : 1;
  const split = n => align === 'centre' || align === 'center' ? [n - 1 - Math.floor((n - 1) / 2), Math.floor((n - 1) / 2)] : align === 'right' ? [0, n - 1] : [n - 1, 0];
  const range = n => { const [ahead, back] = split(n); return Array.from({ length: ahead + back + 1 }, (_, k) => k - back); };
  const out = [];
  for (const j of count2 >= 2 ? range(count2) : [0]) for (const i of range(count)) {
    if (!i && !j) continue;
    out.push({ key: `${i},${j}`, i, j, du: turn * (i * du + j * du2), dv: turn * (i * dv + j * dv2) });
  }
  return out;
}
// Copies of `names` as the rule says, leaving out the instances in `skip` (keys 'i,j'). Without a skip or a vary it is patternEdges itself.
// rule.vary (mm): "Vary sketch": the copy at step k = i + j is k * vary mm larger (or smaller) across than the original, scaled about its own middle, a circle's radius with it.
export function patternWithSkip(model, names, rule, skip = []) {
  const left = new Set(skip);
  if (!left.size && !rule.vary && !rule.varyDim) return patternEdges(model, names, rule.count, rule.du, rule.dv, false, rule);
  const box = selectionBox(model, names), size = box ? Math.max(box[2] - box[0], box[3] - box[1]) : 0, centre = box && [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2];
  let m = model;
  for (const row of linearInstances(rule)) {
    if (left.has(row.key)) continue;
    const scale = rule.vary && size > 1e-9 ? (size + (row.i + row.j) * rule.vary / 1000) / size : 1;
    if (!(scale > 1e-3)) continue;      // varied down to nothing: no copy
    if (rule.varyDim) { m = varyNamedCopy(m, model, names, row, rule); continue; }
    const into = centre && [centre[0] + row.du, centre[1] + row.dv], made = {};
    m = copyEdges(m, names, scale === 1 || !centre ? (u, v) => [u + row.du, v + row.dv] : (u, v) => [into[0] + (u - centre[0]) * scale, into[1] + (v - centre[1]) * scale], { made });
    if (scale !== 1) { const fresh = new Set(made.edges || []); m = { ...m, items: m.items.map(item => item.t === 'circle' && fresh.has(item.name) ? { ...item, r: item.r * scale } : item) }; }
  }
  return m;
}
// "w = 20 mm" -> "w"; '' for a text with no name.
export const dimensionName = text => (/^\s*([A-Za-z_]\w*)\s*:?=/.exec(String(text ?? '')) || [])[1] || '';
// The driving dimensions named `name` that belong to the named edges (both its points among their points, or its edge among them): indexes into model.items.
export function namedDimensions(model, names, name) {
  const wanted = new Set(names), points = new Set();
  for (const edge of edgesOf(model).filter(row => wanted.has(row.name))) for (const point of (edge.t === 'spline' ? edge.points : edge.t === 'circle' ? [edge.c] : edge.t === 'arc' ? [edge.c, edge.a, edge.b] : [edge.a, edge.b])) points.add(point);
  const found = [];
  model.items.forEach((item, index) => {
    if (item.t !== 'dim' || item.driven || !String(item.value).startsWith('#') || dimensionName(model.dims[Number(String(item.value).slice(1))]) !== name) return;
    if (['dx', 'dy', 'distance'].includes(item.kind) ? points.has(item.a) && points.has(item.b) : ['radius', 'diameter'].includes(item.kind) && wanted.has(item.edge)) found.push(index);
  });
  return found;
}
// One copy of a pattern with the named dimension changed: the copy's own dimension holds the original's value plus step * (i + j). A distance
// stretches the copy (everything at or beyond the dimension's second point moves on); a circle's radius is set. The copy gets an unnamed dimension.
function varyNamedCopy(m, model, names, row, rule) {
  const { name, step } = rule.varyDim, delta = (row.i + row.j) * step, rows = namedDimensions(model, names, name);
  if (rows.some(index => !((plainDimension(model.dims[Number(String(model.items[index].value).slice(1))])?.mm ?? 0) + delta > 1e-6))) return m;      // varied down to nothing: no copy
  const made = {};
  m = copyEdges(m, names, (u, v) => [u + row.du, v + row.dv], { made });
  const point = new Map(made.pairs || []), edge = made.map || new Map();
  for (const index of rows) {
    const item = model.items[index], slot = Number(String(item.value).slice(1)), now = plainDimension(model.dims[slot])?.mm;
    if (now === undefined) continue;
    const to = now + delta, text = mtMillimetres(to, 6, ' ');
    if (!(to > 1e-6)) continue;
    if (item.kind === 'radius' || item.kind === 'diameter') {
      const copy = edge.get(item.edge);
      if (!copy) continue;
      const shown = item.kind === 'diameter' ? to / 2000 : to / 1000;
      m = { ...m, items: m.items.map(row2 => row2.t === 'circle' && row2.name === copy ? { ...row2, r: shown } : row2) };
      m = addDimension(m, { kind: item.kind, edge: copy }, text);
      continue;
    }
    const [a, b] = [point.get(item.a), point.get(item.b)], p = pointAt(m, a), q = pointAt(m, b);
    if (!p || !q) continue;
    const span = item.kind === 'dx' ? [q.u - p.u, 0] : item.kind === 'dy' ? [0, q.v - p.v] : [q.u - p.u, q.v - p.v], size = Math.hypot(...span);
    if (size < 1e-12) continue;
    const way = [span[0] / size, span[1] / size], grow = (to - now) / 1000, far = size - 1e-9;
    const moved = new Set([...point.values()].filter(name2 => { const r = pointAt(m, name2); return (r.u - p.u) * way[0] + (r.v - p.v) * way[1] >= far; }));
    m = { ...m, items: m.items.map(item2 => item2.t === 'point' && moved.has(item2.name) ? { ...item2, u: item2.u + grow * way[0], v: item2.v + grow * way[1] } : item2) };
    m = addDimension(m, { kind: item.kind, a, b }, text);
  }
  return m;
}
// The instances of a circular pattern beyond the original: { key: 'k', turn (radians) }. A whole turn is shared out evenly; less runs from the first copy to the last.
export function circularInstances(count, totalDegrees) {
  if (!(count >= 2 && count <= 360) || !Number.isFinite(totalDegrees)) return [];
  const step = (Math.abs(totalDegrees) >= 360 ? totalDegrees / count : totalDegrees / (count - 1)) * Math.PI / 180;
  return Array.from({ length: count - 1 }, (_, k) => ({ key: String(k + 1), turn: step * (k + 1) }));
}
const rotationAbout = (centre, turn) => (u, v) => { const x = u - centre[0], y = v - centre[1], c = Math.cos(turn), s = Math.sin(turn); return [centre[0] + x * c - y * s, centre[1] + x * s + y * c]; };
// `centreName` (a sketch point at `centre`) links the copies, as SolidWorks' circular sketch pattern does: each copied point is held on a
// construction line from the centre the length of its original's (equal) and one shared angle step on from the copy before it (dim anglepts,
// the step one entry of the angles list: change it once and every copy follows); a copied circle keeps its original's radius (equal). A skipped
// copy leaves a gap of whole steps, written as its own plain angle. Without `centreName` the copies are loose, as before.
export function circularPattern(model, names, centre, count, totalDegrees, skip = [], centreName = null) {
  const left = new Set(skip.map(String));
  let m = model;
  if (!centreName) {
    for (const row of circularInstances(count, totalDegrees)) if (!left.has(row.key)) m = copyEdges(m, names, rotationAbout(centre, row.turn), { keepRules: kind => kind !== 'horizontal' && kind !== 'vertical' });
    return m;
  }
  const rows = circularInstances(count, totalDegrees);
  if (!rows.length) return m;
  const stepDegrees = rows[0].turn * 180 / Math.PI, stepEntry = `@${(m.angles || []).length}`;
  m = { ...m, angles: [...(m.angles || []), mtAngle(stepDegrees)] };
  let stepUsed = false;
  const ray = new Map();      // point -> its construction line from the centre
  const rayOf = name => {
    if (ray.has(name)) return ray.get(name);
    const [next, line] = addEdge(m, 'line', { a: centreName, b: name }); m = setConstruction(next, line, true); ray.set(name, line); return line;
  };
  const wanted = new Set(names), circles = m.items.filter(item => item.t === 'circle' && wanted.has(item.name)).map(item => item.name);
  let previous = new Map(), previousTurn = 0;      // original point -> where it was last copied to (the original itself at first)
  for (const row of rows) {
    if (left.has(row.key)) continue;
    const made = {};
    m = copyEdges(m, names, rotationAbout(centre, row.turn), { made, keepRules: () => false });
    const gap = row.turn - previousTurn, whole = Math.abs(gap - rows[0].turn) < 1e-9;
    for (const [original, copy] of made.pairs || []) {
      if (original === centreName) continue;
      const from = previous.get(original) || original;
      const refs = [rayOf(original), rayOf(copy)];      // made first: rayOf adds the lines to m
      m = { ...m, items: [...m.items, { t: 'equal', refs }] };
      const value = whole ? stepEntry : String(Number((gap * 180 / Math.PI).toFixed(6)));
      if (whole) stepUsed = true;
      m = { ...m, items: [...m.items, { t: 'dim', kind: 'anglepts', a: from, b: centreName, c: copy, value }] };
      previous.set(original, copy);
    }
    const copiedCircles = (made.edges || []).filter(name => m.items.some(item => item.t === 'circle' && item.name === name));
    copiedCircles.forEach((name, index) => { if (circles[index]) m = { ...m, items: [...m.items, { t: 'equal', refs: [circles[index], name] }] }; });
    previousTurn = row.turn;
  }
  if (!stepUsed) m = { ...m, angles: m.angles.slice(0, -1) };
  return m;
}
// The bounding box [u0, v0, u1, v1] of the named edges.
export function selectionBox(model, names) {
  const wanted = new Set(names), xs = [], ys = [];
  for (const edge of edgesOf(model).filter(row => wanted.has(row.name))) {
    const ends = edge.t === 'spline' ? edge.points : edge.t === 'circle' ? [edge.c] : edge.t === 'arc' ? [edge.c, edge.a, edge.b] : [edge.a, edge.b];
    for (const name of ends) { const p = pointAt(model, name); if (p) { xs.push(p.u); ys.push(p.v); } }
    const c = edge.t === 'circle' && pointAt(model, edge.c);
    if (c) { xs.push(c.u - edge.r, c.u + edge.r); ys.push(c.v - edge.r, c.v + edge.r); }
  }
  return xs.length ? [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] : null;
}
// The middle of the named edges' bounding box: where the original sits, and so where the orbs are counted from.
export function selectionCentre(model, names) {
  const box = selectionBox(model, names);
  return box ? [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2] : null;
}
// The orbs of a pattern: where each instance sits, { key, at: [u, v], skipped }.
export function linearOrbs(model, names, rule, skip = []) {
  const centre = selectionCentre(model, names), left = new Set(skip);
  return centre ? linearInstances(rule).map(row => ({ key: row.key, at: [centre[0] + row.du, centre[1] + row.dv], skipped: left.has(row.key) })) : [];
}
export function circularOrbs(model, names, patternCentre, count, totalDegrees, skip = []) {
  const centre = selectionCentre(model, names), left = new Set(skip.map(String));
  return centre ? circularInstances(count, totalDegrees).map(row => ({ key: row.key, at: rotationAbout(patternCentre, row.turn)(centre[0], centre[1]), skipped: left.has(row.key) })) : [];
}
export const toggleSkip = (skip, key) => skip.includes(key) ? skip.filter(item => item !== key) : [...skip, key];

// The rule the pattern box's text asks for, with the two options readPattern does not know:
//   "to p3, 20"        Up to reference: copies every 20 mm from the original toward the point p3 (or the line l2, square to it) and stop at it: the count is
//                      worked out (the last copy never passes the reference). Add centre, right or reversed after the spacing as for any pattern.
//   "3, 20, 0 vary 2"  Vary sketch: each step makes the copy 2 mm larger across than the one before (a negative number makes it smaller).
// Returns the rule readPattern would (count, du, dv in metres, plus vary in mm and upTo { ref, distance } where they were asked for), or null.
export function patternRule(model, names, text, parameters = null) {
  let rest = String(text ?? ''), vary = 0, varyDim = null;
  const named = /\bvary\s+([A-Za-z_]\w*)\s*=?\s*(-?\d*\.?\d+)(?:\s*mm)?/i.exec(rest);      // "vary w 4": one named dimension, 4 mm more each copy
  if (named) { varyDim = { name: named[1], step: Number(named[2]) }; rest = rest.replace(named[0], ' '); }
  const grow = !named && /\bvary\s*=?\s*(-?\d*\.?\d+)(?:\s*mm)?/i.exec(rest);
  if (grow) { vary = Number(grow[1]); rest = rest.replace(grow[0], ' '); }
  const upTo = /(?:^|[\s,;])(?:up\s*to|to)\s+([A-Za-z_][\w.]*)/i.exec(rest);
  let rule;
  if (upTo) {
    const words = rest.replace(upTo[0], ' ').split(/[,;\s]+/).filter(Boolean), spacing = Number(words.find(word => /^\d*\.?\d+$/.test(word)));
    const base = readPattern(`2, 1, 0 ${words.filter(word => /^[a-z]+$/i.test(word)).join(' ')}`);
    if (!base || !(spacing > 0)) return null;
    const fill = upToReference(model, names, upTo[1], spacing / 1000);
    if (!fill) return null;
    rule = { ...base, ...fill };
  } else rule = readPattern(rest, parameters);
  if (!rule) return null;
  if (vary) rule.vary = vary;
  if (varyDim) { if (!namedDimensions(model, names, varyDim.name).length) return null; rule.varyDim = varyDim; }
  return rule;
}
// The pattern text after the user clicked a reference (a point or line) for Up to reference: `to NAME, spacing`, the spacing, the placing words and the
// vary part kept from what was typed (a plain "3, 20, 0" gives its first step; 20 mm when there is none). { text, problem }: problem is '' when the text
// makes a pattern, else why not (and the text is still the new one, to correct the step).
export function pickedReference(model, names, text, ref) {
  const exists = Boolean(ref) && (pointAt(model, ref) || edgesOf(model).some(row => row.name === ref && (row.t === 'line' || row.t === 'axis')));
  if (!exists) return { text: String(text ?? ''), problem: 'That is not a point or a line. Click a point, or a line, to copy up to.' };
  let rest = String(text ?? ''), tail = '';
  const vary = /\bvary\b.*$/i.exec(rest);
  if (vary) { tail = ` ${vary[0].trim()}`; rest = rest.slice(0, vary.index); }
  const upTo = /(?:^|[\s,;])(?:up\s*to|to)\s+([A-Za-z_][\w.]*)/i.exec(rest);
  if (upTo) rest = rest.replace(upTo[0], ' ');
  const words = rest.split(/[,;\s]+/).filter(Boolean), options = words.filter(word => /^[a-z]+$/i.test(word));
  let spacing = upTo ? Number(words.find(word => /^\d*\.?\d+$/.test(word))) : NaN;
  if (!(spacing > 0)) { const plain = readPattern(rest); spacing = plain ? Math.hypot(plain.du, plain.dv) * 1000 : 20; }
  spacing = Number(spacing.toFixed(6));
  const next = `to ${ref}, ${spacing}${options.length ? ` ${options.join(' ')}` : ''}${tail}`;
  return { text: next, problem: patternRule(model, names, next) ? '' : `The copies stop at ${ref}, so it must be at least one step (${spacing} mm) from the original. Lower the step, or click another.` };
}
// The pattern text after the user clicked a dimension's value (the item at `index` of model.items) to vary it per copy: the vary part becomes `vary NAME step`
// (the step typed before, else 5 mm). { text, problem } as pickedReference: the text is left as it was when the dimension cannot be used.
export function pickedDimension(model, names, text, index) {
  const item = model.items[index], slot = item?.t === 'dim' && String(item.value).startsWith('#') ? Number(String(item.value).slice(1)) : -1;
  if (slot < 0) return { text: String(text ?? ''), problem: 'Click the value of a dimension (a plain dimension, not a reference one).' };
  const name = dimensionName(model.dims[slot]);
  if (!name) return { text: String(text ?? ''), problem: 'That dimension has no name. Double-click its value and write it with a name, like w = 20 mm, then pick it again.' };
  if (!namedDimensions(model, names, name).length) return { text: String(text ?? ''), problem: `${name} does not belong to the shapes being copied (a distance between their points, or a radius of one of them).` };
  const before = /\bvary\s+[A-Za-z_]\w*\s*=?\s*(-?\d*\.?\d+)/i.exec(text) || /\bvary\s*=?\s*(-?\d*\.?\d+)/i.exec(text), step = before ? Number(before[1]) : 5;
  const rest = String(text ?? '').replace(/\bvary\b.*$/i, '').replace(/[\s,;]+$/, '');
  return { text: `${rest} vary ${name} ${step}`, problem: '' };
}
// Up to reference: the copies that fit between the original and a reference (a point, or a line) at a spacing (metres): the direction runs from the
// original's middle to the point, or square to the line; one more copy is made for every whole spacing before the reference (a copy exactly on it is
// made). { count, du, dv, upTo: { ref, distance } }, or null when the reference is missing, lies on the original or is nearer than one spacing.
export function upToReference(model, names, ref, spacing) {
  const centre = selectionCentre(model, names);
  if (!centre || !(spacing > 0)) return null;
  const line = edgesOf(model).find(row => row.name === ref && (row.t === 'line' || row.t === 'axis')), point = !line && pointAt(model, ref);
  let way, distance;
  if (line) {
    const a = pointAt(model, line.a), b = pointAt(model, line.b);
    if (!a || !b) return null;
    const run = [b.u - a.u, b.v - a.v], size = Math.hypot(...run);
    if (size < 1e-12) return null;
    const normal = [-run[1] / size, run[0] / size], signed = (centre[0] - a.u) * normal[0] + (centre[1] - a.v) * normal[1];
    distance = Math.abs(signed); way = signed > 0 ? [-normal[0], -normal[1]] : normal;
  } else if (point) {
    const span = [point.u - centre[0], point.v - centre[1]];
    distance = Math.hypot(...span); way = distance > 0 ? [span[0] / distance, span[1] / distance] : null;
  } else return null;
  if (!way || distance < spacing - 1e-9) return null;
  const count = Math.floor(distance / spacing + 1e-9) + 1;
  if (count < 2 || count > 100) return null;
  return { count, du: way[0] * spacing, dv: way[1] * spacing, upTo: { ref, distance } };
}

// ---------------------------------------------------------------- 5. Magnifier
// The loupe that follows the pointer: a circle of `radius` px showing the sketch around the pointer `zoom` times larger. It sits up and to the
// left of the pointer (so the pointer's own spot is not hidden) and turns to the other side at the edges of the sketch. Returns the loupe's
// centre on the screen and the viewBox (in the sketch's own pixels) of the part it shows.
export function loupeView(pointer, size, { radius = 70, zoom = 3 } = {}) {
  const gap = radius + 24;
  let x = pointer[0] - gap, y = pointer[1] - gap;
  if (x < radius + 4) x = pointer[0] + gap;
  if (y < radius + 4) y = pointer[1] + gap;
  x = Math.min(Math.max(x, radius + 4), Math.max(radius + 4, size.w - radius - 4));
  y = Math.min(Math.max(y, radius + 4), Math.max(radius + 4, size.h - radius - 4));
  const half = radius / zoom;
  return { centre: [x, y], radius, viewBox: [pointer[0] - half, pointer[1] - half, 2 * half, 2 * half] };
}
// A loupe that holds still for a click (no Ctrl needed): the pointer rests, the loupe stays where it is, and the pointer can go into it. hold = holdLoupe(view,
// pointer) at the moment it is held; loupeHoldAfter(hold, pointer, radius) at every later move says whether the loupe is let go (the pointer moved away from it
// by more than a few pixels since it was nearest, and is not inside it) so it follows the pointer again. Returns { hold, release }.
const distance = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
export const holdLoupe = (view, pointer) => ({ loupe: view.centre, radius: view.radius, nearest: distance(pointer, view.centre) });
export function loupeHoldAfter(hold, pointer, radius = hold.radius, slack = 10) {
  const away = distance(pointer, hold.loupe);
  if (away <= radius) return { hold: { ...hold, nearest: Math.min(hold.nearest, away) }, release: false };
  const nearest = Math.min(hold.nearest, away);
  return { hold: { ...hold, nearest }, release: away > nearest + slack };
}
export const loupeZoom = (zoom, direction) => Math.min(8, Math.max(2, Number((zoom * (direction > 0 ? 1.25 : 0.8)).toFixed(3))));

// ---------------------------------------------------------------- 6. Select over Geometry
// Under Select a press on a point or line drags it. With Select over Geometry on, the press starts a box (or a click) wherever it lands, so a box can begin on a shape.
export const startsBox = ({ tool, overGeometry, onPick }) => tool === 'select' && (!onPick || Boolean(overGeometry));

// Picking inside the magnifier: the loupe's view (loupeView) shows the sketch pixels viewBox [x, y, w, h] in a round window of 2 * radius px. `local` is a pixel
// inside the window (from its top-left corner); this is the sketch pixel (from the sketch's top-left corner) the loupe shows there, or null outside the circle.
// With clamp (a press that began in the loupe and is still down) a pixel outside the circle still maps, so a drag carries on past the edge.
export function loupeToSketch(view, local, { clamp = false } = {}) {
  const { radius, viewBox } = view, dx = local[0] - radius, dy = local[1] - radius;
  if (!clamp && Math.hypot(dx, dy) > radius) return null;
  return [viewBox[0] + local[0] * viewBox[2] / (2 * radius), viewBox[1] + local[1] * viewBox[3] / (2 * radius)];
}
