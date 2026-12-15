// The sketch tools added by work package P3. Each one turns clicks into statements of the sketch language (mtstudio/kernel/sketch.py,
// docs/architecture/MT_SKETCH_LANGUAGE.md "Added in work package P3"): the solver stays the one place that decides where a point goes,
// and the editor keeps a shorthand as the statement it is (a raw item), drawing what the solver returns for its parts. Plain data in
// and out, so every tool is testable without a browser.
import { sizeName } from './sizeName.js';
import { copyOf, metresOf, placeText, readCopy, toPlace, writeCopy } from './blockText.js';
import { ORIGIN, ORIGIN_AXES, addPoint, angleOf, appendItems, evalAngle, evalCount, evalDimension, lengthOf, writeItem, copyEdges, edgesOf, endsOf, isConstruction, mirrorEdges, pointAt, writtenOut, readSketch, removeSelected, setConstruction } from './sketchModel.js';

import { circularOrbs, restoreDims } from './sketchGaps.js';
import { putPattern } from './sketchPatternItem.js';
import { withPrefix } from '../expressionHints.js';
import { conditionedDistance } from './sketchArcCondition.js';
import { chamferCut } from './sketchCorners.js';
import { ASK_LETTERS, askText, curveAnchor, curveClosed, onCurve, pathOptions } from './sketchText.js';
import { shapeOutline, shapesBox, sweepOf } from './drawingRead.js';
import { mtLength } from '../format.js';

const mm = value => mtLength(value, 4);       // the one MT writer (format.js, audit X-001)
const num = value => String(Number(Number(value).toFixed(9)));
const deg = radians => Number((radians * 180 / Math.PI).toFixed(6));
const dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const spot = (model, name) => { const p = pointAt(model, name); return p ? [p.u, p.v] : null; };

// ---------------------------------------------------------------- names and statements
export function takenNames(model) {
  const taken = new Set([ORIGIN, 'H', 'V']);
  for (const item of model.items) {
    if (item.name) taken.add(item.name);
    if (item.t === 'raw') { const head = item.text.split(/\s+/)[1]; if (head) taken.add(head); }
  }
  for (const name of Object.keys(model.derived || {})) taken.add(name);
  for (const text of [...(model.dims || []), ...(model.angles || []), ...(model.counts || [])]) if (sizeName(text)) taken.add(sizeName(text));      // a size's name is no shape's
  return taken;
}
export function freshName(model, prefix) {
  const taken = takenNames(model);
  let n = 1;
  while (taken.has(`${prefix}${n}`)) n += 1;
  return `${prefix}${n}`;
}
// Statements added to the end of the sketch, read the way the editor reads a file (a shorthand stays one raw item).
export function addStatements(model, texts) {
  return appendItems(model, readSketch(texts).items);
}
// Audit SK-034 (2026-12-08): the point where lines `first` and `second` would cross, held on both; { error } when they are one line or parallel.
export function virtualSharp(model, first, second) {
  if (first === second) return { error: 'Pick two different lines.' };
  const line = name => { const row = edgesOf(model).find(edge => edge.name === name); return row && (row.t === 'line' || row.t === 'axis') ? [spot(model, row.a), spot(model, row.b)] : null; };
  const one = line(first), two = line(second);
  if (!one?.[0] || !one[1] || !two?.[0] || !two[1]) return { error: 'Pick two lines.' };
  const d1 = [one[1][0] - one[0][0], one[1][1] - one[0][1]], d2 = [two[1][0] - two[0][0], two[1][1] - two[0][1]], cross = d1[0] * d2[1] - d1[1] * d2[0];
  if (Math.abs(cross) < 1e-12 * Math.hypot(...d1) * Math.hypot(...d2)) return { error: 'These lines are parallel: they have no sharp corner.' };
  const t = ((two[0][0] - one[0][0]) * d2[1] - (two[0][1] - one[0][1]) * d2[0]) / cross;
  const [made, name] = addPoint(model, one[0][0] + d1[0] * t, one[0][1] + d1[1] * t);
  return appendItems(made, [{ t: 'online', a: name, b: first }, { t: 'online', a: name, b: second }]);
}
// A pick on the drawing as a point name, adding a point where the click was on empty paper.
export function pointOf(model, pick) {
  if (pick.point) return [model, pick.point];
  return addPoint(model, pick.world[0], pick.world[1]);
}
const edgeItem = (model, name) => edgesOf(model).find(edge => edge.name === name);
const isLine = edge => edge && (edge.t === 'line' || edge.t === 'axis');
const isRound = edge => edge && (edge.t === 'circle' || edge.t === 'arc');

// ---------------------------------------------------------------- click tools: what each step takes, and what the clicks make
// steps: 'point' (a point or a place; a new point is made on empty paper), 'place' (just where), 'edge' (a line, arc or circle), 'line',
// 'round' (circle or arc), 'end' (an end point of a line or arc). make(model, picks, options) returns the new model, or { error }, or
// { ask: [{ key, label, value }], finish(model, answers) } when values are wanted first.
// ---------------------------------------------------------------- AutoCAD comparison 2026-12-05: path pattern, align, stretch, lengthen, join
// An edge as a polyline in u, v: the solver's samples when it has them, else drawn from its points.
function pathOf(model, name, samples = {}) {
  if (samples[name]?.length > 1) return samples[name];
  const edge = edgeItem(model, name);
  if (!edge) return null;
  if (isLine(edge)) return [spot(model, edge.a), spot(model, edge.b)];
  if (edge.t === 'spline') return edge.points.map(point => spot(model, point));
  if (edge.t === 'arc' || edge.t === 'circle') {
    const c = spot(model, edge.c);
    const r = edge.t === 'circle' ? edge.r : dist(c, spot(model, edge.a));
    const from = edge.t === 'circle' ? 0 : Math.atan2(spot(model, edge.a)[1] - c[1], spot(model, edge.a)[0] - c[0]);
    let sweep = 2 * Math.PI;
    if (edge.t === 'arc') {
      const to = Math.atan2(spot(model, edge.b)[1] - c[1], spot(model, edge.b)[0] - c[0]);
      sweep = edge.cw ? -((((from - to) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) : (((to - from) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
    }
    return Array.from({ length: 97 }, (_, i) => [c[0] + r * Math.cos(from + sweep * i / 96), c[1] + r * Math.sin(from + sweep * i / 96)]);
  }
  return null;
}
// Where a polyline is at a share of its length, and the way it runs there (radians).
function along(line, share) {
  const lengths = [0];
  for (let i = 1; i < line.length; i++) lengths.push(lengths[i - 1] + dist(line[i - 1], line[i]));
  const target = Math.min(Math.max(share, 0), 1) * lengths[lengths.length - 1];
  let k = 1;
  while (k < line.length - 1 && lengths[k] < target) k += 1;
  const piece = lengths[k] - lengths[k - 1] || 1, t = (target - lengths[k - 1]) / piece;
  const a = line[k - 1], b = line[k];
  return { at: [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], turn: Math.atan2(b[1] - a[1], b[0] - a[0]) };
}
const turnAbout = (centre, angle) => (u, v) => {
  const x = u - centre[0], y = v - centre[1];
  return [centre[0] + x * Math.cos(angle) - y * Math.sin(angle), centre[1] + x * Math.sin(angle) + y * Math.cos(angle)];
};
// ARRAYPATH: copies of the selected edges spread evenly along a path edge, from its start; aligned, each copy turns with the path.
export function pathPattern(model, names, pathName, count, align = true, samples = {}) {
  const line = pathOf(model, pathName, samples);
  if (!line) return { error: 'Click a line, arc, circle or curve to copy along.' };
  if (!names.length) return { error: 'Select the shapes to copy first, then click the path.' };
  if (!(count >= 2 && count <= 500)) return { error: 'Make 2 to 500 copies in all (the original counts as one).' };
  const closed = dist(line[0], line[line.length - 1]) < 1e-9;
  const edge = edgeItem(model, pathName);
  const exact = edge && (edge.t === 'arc' || edge.t === 'circle') ? (() => {      // on a circle or arc: exact, not on the polyline's chords
    const c = spot(model, edge.c), from = line[0], r = dist(c, from), a0 = Math.atan2(from[1] - c[1], from[0] - c[0]);
    const end = line[line.length - 1], way = edge.cw ? -1 : 1;
    const sweep = edge.t === 'circle' ? 2 * Math.PI : way * ((((way * (Math.atan2(end[1] - c[1], end[0] - c[0]) - a0)) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI));
    return share => { const t = a0 + sweep * share; return { at: [c[0] + r * Math.cos(t), c[1] + r * Math.sin(t)], turn: t + way * Math.PI / 2 }; };
  })() : null;
  const where = share => exact ? exact(share) : along(line, share);
  const start = where(0);
  let m = model;
  for (let i = 1; i < count; i++) {
    const here = where(i / (closed ? count : count - 1));
    const turn = align ? turnAbout(start.at, here.turn - start.turn) : (u, v) => [u, v];
    m = copyEdges(m, names, (u, v) => { const [x, y] = turn(u, v); return [x + here.at[0] - start.at[0], y + here.at[1] - start.at[1]]; },
      { keepRules: kind => kind !== 'horizontal' && kind !== 'vertical' });
  }
  return m;
}
// ALIGN: the selection moved and turned so source point 1 lands on target 1 and the line 1-2 runs along target 1-2.
export function alignSelected(model, selection, from1, to1, from2, to2) {
  const a = Math.atan2(from2[1] - from1[1], from2[0] - from1[0]), b = Math.atan2(to2[1] - to1[1], to2[0] - to1[0]);
  if (dist(from1, from2) < 1e-9 || dist(to1, to2) < 1e-9) return { error: 'Each pair needs two points apart.' };
  const turn = turnAbout(from1, b - a);
  return transformSelected(model, selection, (u, v) => { const [x, y] = turn(u, v); return [x + to1[0] - from1[0], y + to1[1] - from1[1]]; }, 1, { keep: false, turned: true });
}
// STRETCH: only the selected points move (a window round the end of a shape takes its points, not the whole shape), so the edges
// that run out of the window stretch to follow.
export function stretchSelected(model, selection, from, to) {
  const points = new Set([...selection].filter(key => key.startsWith('p:')));
  if (!points.size) return { error: 'Select the points to move with a window round them (the edges that run out of it stretch).' };
  return transformSelected(model, points, (u, v) => [u + to[0] - from[0], v + to[1] - from[1]], 1, { keep: false });
}
// LENGTHEN: a line or arc made longer or shorter at the end nearer the click, by a change, to a total, or by a percent of its length.
export function lengthenEdge(model, name, near, { change = null, total = null, percent = null } = {}) {
  const edge = edgeItem(model, name);
  if (!edge || !(isLine(edge) || edge.t === 'arc')) return { error: 'Click a line or an arc.' };
  const line = pathOf(model, name), length = line.slice(1).reduce((sum, p, i) => sum + dist(line[i], p), 0);
  const wanted = total !== null ? total : percent !== null ? length * percent / 100 : length + (change || 0);
  if (!(wanted > 1e-9)) return { error: `That leaves no length (it is ${Number((length * 1000).toFixed(4))} mm now).` };
  const end = dist(near, spot(model, edge.b)) <= dist(near, spot(model, edge.a)) ? 'b' : 'a';
  const fixedEnd = spot(model, end === 'b' ? edge.a : edge.b);
  let target;
  if (isLine(edge)) {
    const moving = spot(model, edge[end]), k = wanted / length;
    target = [fixedEnd[0] + (moving[0] - fixedEnd[0]) * k, fixedEnd[1] + (moving[1] - fixedEnd[1]) * k];
  } else {
    const c = spot(model, edge.c), r = dist(c, fixedEnd), sweep = wanted / r;
    if (sweep >= 2 * Math.PI - 1e-9) return { error: 'An arc that long would go all the way round: use a circle.' };
    const start = Math.atan2(fixedEnd[1] - c[1], fixedEnd[0] - c[0]);
    const way = (end === 'b') !== Boolean(edge.cw) ? 1 : -1;        // the arc runs from a to b counter-clockwise unless cw
    target = [c[0] + r * Math.cos(start + way * sweep), c[1] + r * Math.sin(start + way * sweep)];
  }
  const point = edge[end];
  if ((model.items.filter(item => endsOf(item).includes(point)).length) > 1) return { error: `The end ${point} is shared with another shape: break it away first.` };
  return { ...model, items: model.items.map(item => item.t === 'point' && item.name === point ? { ...item, u: target[0], v: target[1] } : item) };
}
// JOIN: selected lines that run on one line end to end become one line; arcs of one circle end to end become one arc.
export function joinEdges(model, names) {
  const edges = names.map(name => edgeItem(model, name)).filter(Boolean);
  if (edges.length < 2) return { error: 'Select two or more lines, or arcs of one circle, that meet end to end.' };
  const lines = edges.every(isLine), arcs = edges.every(edge => edge.t === 'arc');
  if (!lines && !arcs) return { error: 'Join takes lines with lines, or arcs with arcs.' };
  // the chain's two free ends: points used by exactly one of the edges
  const count = new Map();
  for (const edge of edges) for (const point of [edge.a, edge.b]) count.set(point, (count.get(point) || 0) + 1);
  const free = [...count].filter(([, n]) => n === 1).map(([point]) => point);
  if (free.length !== 2 || [...count.values()].some(n => n > 2)) return { error: 'The shapes must meet end to end in one open chain.' };
  if (lines) {
    const [p, q] = free.map(point => spot(model, point)), span = dist(p, q);
    const off = [...count.keys()].some(point => { const s = spot(model, point); return Math.abs((q[0] - p[0]) * (s[1] - p[1]) - (q[1] - p[1]) * (s[0] - p[0])) / span > 1e-7; });
    if (off) return { error: 'The lines do not run on one straight line: only lines in line join into one.' };
    const name = freshName(model, 'l');
    const joined = { ...model, items: [...model.items, { t: 'line', name, a: free[0], b: free[1] }] };
    return removeSelected(joined, new Set(names.map(n => `e:${n}`)));
  }
  const c = spot(model, edges[0].c), r = dist(c, spot(model, edges[0].a));
  if (edges.some(edge => dist(spot(model, edge.c), c) > 1e-7 || Math.abs(dist(spot(model, edge.c), spot(model, edge.a)) - r) > 1e-7))
    return { error: 'The arcs are not on one circle: only arcs of one circle join into one.' };
  const startAt = edges.find(edge => free.includes(edge.cw ? edge.b : edge.a));
  const endAt = edges.find(edge => free.includes(edge.cw ? edge.a : edge.b));
  const name = freshName(model, 'k');
  const [a, b] = [startAt.cw ? startAt.b : startAt.a, endAt.cw ? endAt.a : endAt.b];
  const joined = { ...model, items: [...model.items, { t: 'arc', name, c: edges[0].c, a, b, cw: false }] };
  return removeSelected(joined, new Set(names.map(n => `e:${n}`)));
}

// SPLINEDIT Kink: a spline split at one of its own fit points into two, so the curve may turn a corner there (each part leaves the
// point in its own direction).
// AutoCAD's spline weight: `weight E P W` pulls control point spline E harder towards its point P (W above 1) or less (below 1); 1 is plain
// and drops the statement. The spline is the bspline statement (kept as typed) that lists P after its name and degree.
export function weightSpline(model, point) {
  const words = item => (item.t === 'raw' ? item.text.trim().split(/\s+/) : []);
  const spline = model.items.find(item => { const w = words(item); return w[0] === 'bspline' && bsplineWords(item.text).poles.includes(point); });
  if (!spline) return { error: 'That point is not a control point of a control point spline (Spline > Control point spline).' };
  const name = words(spline)[1];
  const held = model.items.find(item => { const w = words(item); return w[0] === 'weight' && w[1] === name && w[2] === point; });
  return { ask: [{ key: 'weight', label: `Weight of ${point} (1 is plain, above 1 pulls harder)`, value: held ? words(held)[3] : '2' }],
    finish(current, answers) {
      const value = Number(String(answers.weight ?? '').trim());
      if (!Number.isFinite(value) || value <= 0) return { error: 'A weight is a number above zero.' };
      const rest = current.items.filter(item => { const w = words(item); return !(w[0] === 'weight' && w[1] === name && w[2] === point); });
      const next = { ...current, items: rest };
      return Math.abs(value - 1) < 1e-12 ? next : addStatements(next, [`weight ${name} ${point} ${value}`]);
    } };
}

// AutoCAD's spline elevate (SPLINEDIT > Elevate order): the clicked control point spline one degree higher, the curve exactly the same, with
// more control points to shape it by. An exact elevation repeats each inner knot once more, so the new spline is written with its own knots
// (`bspline NAME degree D knots K1 ... P1 ...`, sketch_more.given_knots) and gets a control point more per span. The new poles are found by
// least squares on that knot vector: the old curve lies in it, so the fit is the exact elevation (to rounding). Weighted splines are refused.
const clampedFlat = (count, degree) => {
  const inner = count - degree - 1;
  return [...Array(degree + 1).fill(0), ...Array.from({ length: Math.max(0, inner) }, (_, i) => (i + 1) / (inner + 1)), ...Array(degree + 1).fill(1)];
};
function basisRow(flat, degree, count, t) {      // N_i,degree(t) for every pole i (Cox-de Boor; t = 1 is the last pole's)
  if (t >= 1) return Array.from({ length: count }, (_, i) => (i === count - 1 ? 1 : 0));
  let row = flat.slice(0, -1).map((k, i) => (t >= k && t < flat[i + 1] ? 1 : 0));
  for (let d = 1; d <= degree; d += 1) {
    row = row.slice(0, -1).map((_, i) => {
      const left = flat[i + d] - flat[i], right = flat[i + d + 1] - flat[i + 1];
      return (left > 0 ? (t - flat[i]) / left * row[i] : 0) + (right > 0 ? (flat[i + d + 1] - t) / right * row[i + 1] : 0);
    });
  }
  return row.slice(0, count);
}
function solveSquare(matrix, rhs) {      // Gaussian elimination with partial pivoting; rhs has two columns (u and v)
  const n = matrix.length, a = matrix.map((row, i) => [...row, ...rhs[i]]);
  for (let c = 0; c < n; c += 1) {
    let best = c; for (let r = c + 1; r < n; r += 1) if (Math.abs(a[r][c]) > Math.abs(a[best][c])) best = r;
    [a[c], a[best]] = [a[best], a[c]];
    for (let r = 0; r < n; r += 1) if (r !== c) { const f = a[r][c] / a[c][c]; for (let k = c; k < n + 2; k += 1) a[r][k] -= f * a[c][k]; }
  }
  return a.map((row, i) => [row[n] / row[i], row[n + 1] / row[i]]);
}
// The words of a bspline statement: { name, degree, knots (inner, or null for uniform), poles } (as sketch_more.bspline_words reads them).
export function bsplineWords(text) {
  const w = String(text).trim().split(/\s+/);
  let rest = w.slice(2), degree = 3, knots = null;
  if (rest[0] === 'degree' && rest.length > 1) { degree = Number(rest[1]); rest = rest.slice(2); }
  if (rest[0] === 'knots') { rest = rest.slice(1); knots = []; while (rest.length && Number.isFinite(Number(rest[0]))) { knots.push(Number(rest[0])); rest = rest.slice(1); } }
  return { name: w[1], degree, knots, poles: rest };
}
const fmtKnot = k => String(Number(k.toFixed(12)));
export function elevateSpline(model, pick = {}) {
  const words = item => (item.t === 'raw' ? item.text.trim().split(/\s+/) : []);
  const spline = model.items.find(item => { const w = words(item); return w[0] === 'bspline' && (w[1] === pick.edge || (pick.point && bsplineWords(item.text).poles.includes(pick.point))); });
  if (!spline) return { error: 'Click a control point spline (Spline > Control point spline) or one of its control points.' };
  const { name, degree: given, knots, poles } = bsplineWords(spline.text);
  if (model.items.some(item => { const x = words(item); return x[0] === 'weight' && x[1] === name; })) return { error: `${name} has weights: set them back to 1 before raising its degree.` };
  const count = poles.length, degree = Math.max(1, Math.min(given, count - 1));
  if (degree >= 9) return { error: 'A control point spline goes up to degree 9.' };
  const at = poles.map(n => { const p = pointAt(model, n); return p ? [p.u, p.v] : null; });
  if (at.some(p => !p)) return { error: 'A control point of the spline could not be found.' };
  const innerOld = knots && knots.length ? knots : clampedFlat(count, degree).slice(degree + 1, count);
  const distinct = [...new Set(innerOld.map(fmtKnot))].map(Number);
  const innerNew = innerOld.flatMap((k, i) => (i === innerOld.length - 1 || fmtKnot(innerOld[i + 1]) !== fmtKnot(k) ? [k, k] : [k]));   // each knot once more
  const more = count + distinct.length + 1;     // a pole more per span
  const oldFlat = [...Array(degree + 1).fill(0), ...innerOld, ...Array(degree + 1).fill(1)];
  const newFlat = [...Array(degree + 2).fill(0), ...innerNew, ...Array(degree + 2).fill(1)];
  const size = more - 2, normal = Array.from({ length: size }, () => Array(size).fill(0)), rhs = Array.from({ length: size }, () => [0, 0]);
  const samples = 40 * more;
  for (let s = 0; s <= samples; s += 1) {
    const t = s / samples, old = basisRow(oldFlat, degree, count, t), row = basisRow(newFlat, degree + 1, more, t);
    const target = [0, 1].map(j => old.reduce((sum, b, i) => sum + b * at[i][j], 0) - row[0] * at[0][j] - row[more - 1] * at[count - 1][j]);
    for (let i = 0; i < size; i += 1) {
      for (let k = 0; k < size; k += 1) normal[i][k] += row[i + 1] * row[k + 1];
      rhs[i][0] += row[i + 1] * target[0]; rhs[i][1] += row[i + 1] * target[1];
    }
  }
  const inner = size ? solveSquare(normal, rhs) : [];
  let m = model; const names = [];
  for (const [u, v] of inner) { let n; [m, n] = addPoint(m, u, v); names.push(n); }
  const knotWords = innerNew.length ? ` knots ${innerNew.map(fmtKnot).join(' ')}` : '';
  const text = `bspline ${name} degree ${degree + 1}${knotWords} ${[poles[0], ...names, poles[count - 1]].join(' ')}`;
  m = { ...m, items: m.items.map(item => (item === spline ? { t: 'raw', text } : item)) };
  // the old inner control points go when nothing else names them (a rule or dimension on one keeps it)
  const named = new Set(m.items.filter(item => item.t !== 'point').flatMap(item => writeItem(item).split(/\s+/)));
  const loose = poles.slice(1, -1).filter(n => !named.has(n) && n !== poles[0] && n !== poles[count - 1]);
  return loose.length ? { ...m, items: m.items.filter(item => !(item.t === 'point' && loose.includes(item.name))) } : m;
}

export function kinkSpline(model, point) {
  const spline = model.items.find(item => item.t === 'spline' && item.points.includes(point));
  if (!spline) return { error: 'Click a point the spline runs through.' };
  const closed = spline.points.length > 2 && spline.points[0] === spline.points[spline.points.length - 1];
  const at = spline.points.indexOf(point);
  if (!closed && (at === 0 || at === spline.points.length - 1)) return { error: 'That is an end of the spline: a kink goes at a point inside it.' };
  const rest = model.items.filter(item => item !== spline);
  if (closed) {      // a closed spline opens at the point: one open spline from it round to it
    const open = [...spline.points.slice(at, -1), ...spline.points.slice(0, at), point];
    return { ...model, items: [...rest, { ...spline, points: open, handles: undefined }] };
  }
  const second = freshName(model, `${spline.name}b`);
  return { ...model, items: [...rest, { ...spline, points: spline.points.slice(0, at + 1), handles: undefined },
    { t: 'spline', name: second, points: spline.points.slice(at) }] };
}

export const CLICK_TOOLS = {
  'line:midpoint': { steps: ['point', 'point'], hints: ['Click the middle of the line.', 'Click one end: the line runs as far the other way.'],
    make(model, [middle, end]) {
      let m = model, a, b; [m, a] = pointOf(m, middle); [m, b] = pointOf(m, end);
      if (a === b) return { error: 'The end must be away from the middle.' };
      return addStatements(m, [`line ${freshName(m, 'l')} midpoint ${a} ${b}`]);
    } },
  'rect:three': { steps: ['point', 'point', 'place'], hints: ['Click one corner.', 'Click the next corner: the first side.', 'Click to set how tall it is.'],
    make(model, [p, q, far]) {
      let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q);
      const pa = spot(m, a), pb = spot(m, b), length = dist(pa, pb);
      if (length < 1e-9) return { error: 'The first side needs two different corners.' };
      const height = ((pb[0] - pa[0]) * (far.world[1] - pa[1]) - (pb[1] - pa[1]) * (far.world[0] - pa[0])) / length;
      if (Math.abs(height) < 1e-9) return { error: 'Click away from the first side to give the rectangle its height.' };
      return addStatements(m, [`rectangle ${freshName(m, 'R')} rotated ${a} ${b} ${mm(height)}`]);
    } },
  'rect:round': { steps: ['point', 'place'], hints: ['Click one corner.', { text: 'Click the opposite corner: the corners are rounded.', more: 'Click the opposite corner: the corners are rounded (change the radius after in the statement or with a dimension).' }],
    make(model, [p, q]) {
      let m = model, a; [m, a] = pointOf(m, p);
      const pa = spot(m, a), w = q.world[0] - pa[0], h = q.world[1] - pa[1];
      if (Math.abs(w) < 1e-9 || Math.abs(h) < 1e-9) return { error: 'The rectangle needs a width and a height.' };
      const radius = Math.max(1e-4, Math.min(Math.abs(w), Math.abs(h)) * 0.2);
      return addStatements(m, [`rectangle ${freshName(m, 'R')} ${a} ${mm(w)} ${mm(h)} round ${mm(radius)}`]);
    } },
  // AutoCAD comparison 2026-12-05 (docs/sketching/AUTOCAD_SKETCH_COMPARISON_2026-12-05.md): RECTANG's chamfer option, and ELLIPSE's arc
  'rect:chamfer': { steps: ['point', 'place'], hints: ['Click one corner.', { text: 'Click the opposite corner: the corners are cut at 45°.', more: 'Click the opposite corner: the corners are cut at 45 degrees (change the size after in the statement).' }],
    make(model, [p, q]) {
      let m = model, a; [m, a] = pointOf(m, p);
      const pa = spot(m, a), w = q.world[0] - pa[0], h = q.world[1] - pa[1];
      if (Math.abs(w) < 1e-9 || Math.abs(h) < 1e-9) return { error: 'The rectangle needs a width and a height.' };
      const size = Math.max(1e-4, Math.min(Math.abs(w), Math.abs(h)) * 0.2);
      return addStatements(m, [`rectangle ${freshName(m, 'R')} ${a} ${mm(w)} ${mm(h)} chamfer ${mm(size)}`]);
    } },
  earc: { steps: ['point', 'place', 'place', 'point', 'point'],
    hints: ['Click the centre.', 'Click the end of the long axis: its length and its turn.', 'Click to set the width across it.',
      'Click where the arc starts (it runs counter-clockwise).', 'Click where it ends.'],
    make(model, [centre, axisEnd, across, from, to]) {
      let m = model, c; [m, c] = pointOf(m, centre);
      const pc = spot(m, c), a = dist(pc, axisEnd.world), turn = Math.atan2(axisEnd.world[1] - pc[1], axisEnd.world[0] - pc[0]);
      const local = w => { const x = w[0] - pc[0], y = w[1] - pc[1]; return [x * Math.cos(turn) + y * Math.sin(turn), -x * Math.sin(turn) + y * Math.cos(turn)]; };
      const b = Math.abs(local(across.world)[1]);
      if (a < 1e-9 || b < 1e-9) return { error: 'The ellipse needs a length and a width.' };
      const angle = w => { const [x, y] = local(w); return deg(Math.atan2(y / b, x / a)); };
      const t0 = angle(from.world), t1 = angle(to.world);
      if (Math.abs(t0 - t1) < 1e-6) return { error: 'The arc needs a start and an end apart.' };
      // its two ends are points of the sketch, held on the ellipse: sizes and relations drive the arc (audit SK-018)
      const on = t => { const x = a * Math.cos(t * Math.PI / 180), y = b * Math.sin(t * Math.PI / 180); return [pc[0] + x * Math.cos(turn) - y * Math.sin(turn), pc[1] + x * Math.sin(turn) + y * Math.cos(turn)]; };
      let p, q; [m, p] = pointOf(m, { ...from, world: on(t0) }); [m, q] = pointOf(m, { ...to, world: on(t1) });
      if (p === q) return { error: 'The arc needs a start and an end apart.' };
      return addStatements(m, [`earc ${freshName(m, 'ea')} ${c} ${mm(a)} ${mm(b)} ${num(deg(turn))} ${p} ${q}`]);
    } },
  'pattern:path': { steps: ['edge'], hints: ['With the shapes selected, click the path to copy them along.'],
    make(model, [path], { selection = new Set(), samples = {} } = {}) {
      const names = [...selection].filter(key => key.startsWith('e:')).map(key => key.slice(2)).filter(name => name !== path.edge);
      if (!names.length) return { error: 'Select the shapes to copy first, then click the path.' };
      return { ask: [{ key: 'count', label: 'How many in all', value: '4' }, { key: 'align', label: 'Turn with the path (yes / no)', value: 'yes' }],
        finish(current, answers) { return pathPattern(current, names, path.edge, Math.round(Number(answers.count)), !/^n/i.test(String(answers.align || '')), samples); } };
    } },
  align: { steps: ['place', 'place', 'place', 'place'], hints: ['With the shapes selected, click the first point to move.', 'Click where it goes.',
    'Click a second point on the shapes.', 'Click the way it should point from the first.'],
    make(model, [from1, to1, from2, to2], { selection = new Set() } = {}) {
      return alignSelected(model, selection, from1.world, to1.world, from2.world, to2.world);
    } },
  stretch: { steps: ['place', 'place'], hints: ['With points selected by a window, click a base point.', { text: 'Click where it goes: the selected points move.', more: 'Click where it goes: the selected points move, the edges stretch.' }],
    make(model, [from, to], { selection = new Set() } = {}) { return stretchSelected(model, selection, from.world, to.world); } },
  lengthen: { steps: ['edge'], hints: ['Click a line or arc near the end to lengthen or shorten.'],
    make(model, [pick]) {
      return { ask: [{ key: 'change', label: 'Change by (mm, minus shortens)', value: '5' }, { key: 'total', label: 'Or total length (mm)', value: '' },
        { key: 'percent', label: 'Or percent of its length', value: '' }],
      finish(current, answers) {
        const read = key => { const text = String(answers[key] ?? '').trim(); return text === '' ? null : Number(text); };
        const total = read('total'), percent = read('percent'), change = read('change');
        if ([total, percent, change].some(value => value !== null && !Number.isFinite(value))) return { error: 'Type numbers only.' };
        return lengthenEdge(current, pick.edge, pick.world, total !== null ? { total: total / 1000 } : percent !== null ? { percent } : { change: (change || 0) / 1000 });
      } };
    } },
  ray: { steps: ['point', 'point'], hints: ['Click where the ray starts.', { text: 'Click a point it runs through (it has no end).', more: 'Click a point it runs through: it goes on past it without end.' }],
    make(model, [p, q]) {
      let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q);
      if (a === b) return { error: 'Two different points are needed.' };
      return addStatements(m, [`ray ${freshName(m, 'ray')} ${a} ${b}`]);
    } },
  weight: { steps: ['point'], hints: [{ text: 'Click a control point, then type how hard it pulls.', more: 'Click a control point of a control point spline: then type how hard it pulls the curve.' }],
    make(model, [pick]) { return pick.point ? weightSpline(model, pick.point) : { error: 'Click a control point of a control point spline.' }; } },
  elevate: { steps: ['place'], hints: [{ text: 'Click a control point spline: it goes up a degree.', more: 'Click a control point spline (or one of its control points): it goes up a degree, with one control point more.' }],
    make(model, [pick]) { return elevateSpline(model, pick); } },
  kink: { steps: ['point'], hints: [{ text: 'Click a point on the spline to split it there.', more: 'Click a point the spline runs through: the spline is split there, so it may turn a corner.' }],
    make(model, [pick]) { return pick.point ? kinkSpline(model, pick.point) : { error: 'Click a point the spline runs through.' }; } },
  join: { steps: ['place'], hints: [{ text: 'Click anywhere to join the selected lines or arcs.', more: 'With the lines (or arcs of one circle) selected, click anywhere to join them into one.' }],
    make(model, _picks, { selection = new Set() } = {}) { return joinEdges(model, [...selection].filter(key => key.startsWith('e:')).map(key => key.slice(2))); } },
  'circle:two': { steps: ['point', 'point'], hints: ['Click one end of the diameter.', 'Click the other end.'],
    make(model, [p, q]) {
      let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q);
      if (a === b || dist(spot(m, a), spot(m, b)) < 1e-9) return { error: 'The two ends must be apart.' };
      return addStatements(m, [`circle ${freshName(m, 'c')} diameter ${a} ${b}`]);
    } },
  'circle:tan2': { steps: ['edge', 'edge', 'place'], hints: ['Click the first line, circle or arc to touch.', 'Click the second.', { text: 'Click near where the circle goes: it sets the radius.', more: 'Click near where the circle goes: its distance to the first sets the radius.' }],
    make(model, [e, f, near]) {
      if (e.edge === f.edge) return { error: 'Pick two different lines or circles.' };
      const radius = Math.max(1e-4, distanceToEdge(model, e.edge, near.world));
      return addStatements(model, [`circle ${freshName(model, 'c')} tangent ${e.edge} ${f.edge} ${mm(radius)} near ${num(near.world[0])} ${num(near.world[1])}`]);
    } },
  'circle:tan3': { steps: ['edge', 'edge', 'edge', 'place'], hints: ['Click the first line, circle or arc to touch.', 'Click the second.', 'Click the third.', 'Click near where the circle goes.'],
    make(model, [e, f, g, near]) {
      if (new Set([e.edge, f.edge, g.edge]).size < 3) return { error: 'Pick three different lines or circles.' };
      return addStatements(model, [`circle ${freshName(model, 'c')} tangent ${e.edge} ${f.edge} ${g.edge} near ${num(near.world[0])} ${num(near.world[1])}`]);
    } },
  'arc:tangent': { steps: ['end', 'point'], hints: ['Click the end of a line or arc to carry on from.', 'Click the end of the arc.'],
    make(model, [start, end]) {
      const edge = edgesOf(model).find(row => (isLine(row) || row.t === 'arc') && (row.a === start.point || row.b === start.point));
      if (!edge) return { error: 'Start on the end of a line or an arc.' };
      let m = model, b; [m, b] = pointOf(m, end);
      if (b === start.point) return { error: 'The arc needs two different ends.' };
      return addStatements(m, [`arc ${freshName(m, 'k')} tangent ${edge.name} ${start.point} ${b}`]);
    } },
  'slot:centre': { steps: ['point', 'point', 'place'], hints: ['Click the middle of the slot.', 'Click the centre of one round end.', 'Click to set the width.'],
    make(model, [middle, end, width]) {
      let m = model, a, b; [m, a] = pointOf(m, middle); [m, b] = pointOf(m, end);
      const half = gap(spot(m, a), spot(m, b), width.world);
      if (half < 1e-6) return { error: 'Click away from the centre line to give the slot a width.' };
      return addStatements(m, [`slot ${freshName(m, 'S')} centre ${a} ${b} ${mm(half * 2)}`]);
    } },
  'slot:overall': { steps: ['point', 'point', 'place'], hints: ['Click one tip of the slot.', 'Click the other tip.', 'Click to set the width.'],
    make(model, [p, q, width]) {
      let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q);
      const half = gap(spot(m, a), spot(m, b), width.world);
      if (half < 1e-6 || dist(spot(m, a), spot(m, b)) <= 2 * half) return { error: 'The slot must be longer than it is wide.' };
      return addStatements(m, [`slot ${freshName(m, 'S')} overall ${a} ${b} ${mm(half * 2)}`]);
    } },
  'slot:arc': { steps: ['point', 'point', 'place', 'place'], hints: ['Click the centre of the arc the slot follows.', 'Click the centre of one round end.', { text: 'Click toward the other end (counter-clockwise).', more: 'Click toward the other end (counter-clockwise from the first).' }, 'Click to set the width.'],
    make(model, [centre, p, q, width]) {
      let m = model, c, a, b; [m, c] = pointOf(m, centre); [m, a] = pointOf(m, p);
      const pc = spot(m, c), pa = spot(m, a), r = dist(pc, pa), turn = Math.atan2(q.world[1] - pc[1], q.world[0] - pc[0]);
      if (r < 1e-9) return { error: 'The end centre must be away from the arc centre.' };
      [m, b] = addPoint(m, pc[0] + r * Math.cos(turn), pc[1] + r * Math.sin(turn));
      const half = Math.abs(dist(pc, width.world) - r);
      if (half < 1e-6 || half >= r) return { error: 'Click a little off the arc to set the width (less than the arc radius).' };
      return addStatements(m, [`slot ${freshName(m, 'S')} arc ${c} ${a} ${b} ${mm(half * 2)}`]);
    } },
  // SK-014: round what is drawn. The chain is offset to both sides with round ends; the shapes themselves become construction, and one size is the width.
  'slot:along': { steps: ['edge'], hints: ['Click the line, chain or curve the slot runs along.'],
    make(model, [pick], opts = {}) {
      const held = selectedEdgeNames(opts.selection || new Set()), names = chainFrom(model, held.includes(pick.edge) ? held : [pick.edge]);
      return { title: 'Slot along a shape', ask: [{ key: 'width', label: 'Width', value: '10 mm' }], finish: (current, answers) => slotAlong(current, names, answers.width, opts.parameters) };
    } },
  'slot:three': { steps: ['point', 'point', 'point', 'place'], hints: ['Click the centre of one round end.', 'Click a point the centre line passes through.', 'Click the centre of the other end.', 'Click to set the width.'],
    make(model, [p, mid, q, width]) {
      let m = model, a, b, c; [m, a] = pointOf(m, p); [m, b] = pointOf(m, mid); [m, c] = pointOf(m, q);
      const centre = circumcentre(spot(m, a), spot(m, b), spot(m, c));
      if (!centre) return { error: 'The three points are in a line: use a straight slot.' };
      const r = dist(centre, spot(m, a)), half = Math.abs(dist(centre, width.world) - r);
      if (half < 1e-6 || half >= r) return { error: 'Click a little off the centre line to set the width.' };
      return addStatements(m, [`slot ${freshName(m, 'S')} threepoint ${a} ${b} ${c} ${mm(half * 2)}`]);
    } },
  'polygon:edge': { steps: ['point', 'point'], hints: ['Click one end of a side.', { text: 'Click the other end: the polygon is built to its left.', more: 'Click the other end: the polygon is built to the left of the side.' }],
    make(model, [p, q], { sides = 6 } = {}) {
      let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q);
      if (a === b) return { error: 'The side needs two different ends.' };
      return addStatements(m, [`polygon ${freshName(m, 'G')} edge ${a} ${b} ${sides}`]);
    } },
  'polygon:circumscribed': { steps: ['point', 'place'], hints: ['Click the centre.', { text: 'Click the middle of a side (round the inner circle).', more: 'Click the middle of a side: the polygon is drawn round its inner circle.' }],
    make(model, [centre, side], { sides = 6 } = {}) {
      let m = model, c; [m, c] = pointOf(m, centre);
      const pc = spot(m, c), r = dist(pc, side.world);
      if (r < 1e-9) return { error: 'Click away from the centre.' };
      const turn = Math.atan2(side.world[1] - pc[1], side.world[0] - pc[0]) - Math.PI / sides;
      return addStatements(m, [`polygon ${freshName(m, 'G')} ${c} ${sides} ${mm(r)} circumscribed ${deg(turn)}`]);
    } },
  xline: { steps: ['point', 'point'], hints: ['Click a point the infinite line passes through.', 'Click a second point.'],
    make(model, [p, q]) {
      let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q);
      if (a === b) return { error: 'Two different points are needed.' };
      return addStatements(m, [`xline ${freshName(m, 'x')} ${a} ${b}`]);
    } },
  'cline:free': { steps: ['point', 'point'], hints: ['Click the start of the construction line.', 'Click its end.'],
    make(model, [p, q]) { let m = model, a, b; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q); return a === b ? { error: 'Two different points are needed.' } : addStatements(m, [`cline ${freshName(m, 'cl')} ${a} ${b}`]); } },
  'cline:horizontal': { steps: ['point'], hints: [{ text: 'Click the point the horizontal line goes through.', more: 'Click the point the horizontal construction line goes through.' }],
    make(model, [p]) { let m = model, a; [m, a] = pointOf(m, p); return addStatements(m, [`cline ${freshName(m, 'cl')} horizontal ${a}`]); } },
  'cline:vertical': { steps: ['point'], hints: ['Click the point the vertical construction line goes through.'],
    make(model, [p]) { let m = model, a; [m, a] = pointOf(m, p); return addStatements(m, [`cline ${freshName(m, 'cl')} vertical ${a}`]); } },
  'cline:angle': { steps: ['point', 'place'], hints: ['Click the point the line goes through.', 'Click its direction: the angle is kept as a dimension.'],
    make(model, [p, toward]) {
      let m = model, a; [m, a] = pointOf(m, p);
      const pa = spot(m, a), length = dist(pa, toward.world);
      if (length < 1e-9) return { error: 'Click away from the point to give the direction.' };
      return addStatements(m, [`cline ${freshName(m, 'cl')} angle ${a} ${deg(Math.atan2(toward.world[1] - pa[1], toward.world[0] - pa[0]))} ${mm(length)}`]);
    } },
  'cline:parallel': { steps: ['line', 'point'], hints: ['Click the line to run alongside.', 'Click the point it goes through.'],
    make(model, [e, p]) { let m = model, a; [m, a] = pointOf(m, p); return addStatements(m, [`cline ${freshName(m, 'cl')} parallel ${e.edge} ${a}`]); } },
  'cline:perpendicular': { steps: ['line', 'point'], hints: ['Click the line to stand square to.', 'Click the point it goes through.'],
    make(model, [e, p]) { let m = model, a; [m, a] = pointOf(m, p); return addStatements(m, [`cline ${freshName(m, 'cl')} perpendicular ${e.edge} ${a}`]); } },
  'cline:tangent': { steps: ['round', 'point', 'place'], hints: ['Click the circle or arc to touch.', 'Click the point outside it the line goes through.', 'Click the side it touches on.'],
    make(model, [k, p, near]) { let m = model, a; [m, a] = pointOf(m, p); return addStatements(m, [`cline ${freshName(m, 'cl')} tangent ${k.edge} ${a} near ${num(near.world[0])} ${num(near.world[1])}`]); } },
  'cline:tangentat': { steps: ['round', 'point'], hints: ['Click the circle or arc.', 'Click the point on it where the line touches.'],
    make(model, [k, p]) { let m = model, a; [m, a] = pointOf(m, p); return addStatements(m, [`cline ${freshName(m, 'cl')} tangentat ${k.edge} ${a}`]); } },
  'cline:common': { steps: ['round', 'round', 'place'], hints: ['Click the first circle or arc.', 'Click the second.', 'Click near where the tangent should run.'],
    make(model, [k1, k2, near]) { return k1.edge === k2.edge ? { error: 'Pick two different circles.' } : addStatements(model, [`cline ${freshName(model, 'cl')} common ${k1.edge} ${k2.edge} near ${num(near.world[0])} ${num(near.world[1])}`]); } },
  'cline:bisector': { steps: ['line', 'line'], hints: ['Click the first line.', { text: 'Click the second: the new line halves the angle.', more: 'Click the second: the construction line halves the angle between them.' }],
    make(model, [l, mline]) { return l.edge === mline.edge ? { error: 'Pick two different lines.' } : addStatements(model, [`cline ${freshName(model, 'cl')} bisector ${l.edge} ${mline.edge}`]); } },
  conic: { steps: ['point', 'point', 'point'], hints: ['Click the start of the conic.', 'Click its end.', { text: 'Click where its two end tangents meet.', more: 'Click where its two end tangents meet (rho 0.5: a parabola; change rho in the statement).' }],
    make(model, [p, q, apex], { rho = 0.5 } = {}) {
      let m = model, a, b, t; [m, a] = pointOf(m, p); [m, b] = pointOf(m, q); [m, t] = pointOf(m, apex);
      if (new Set([a, b, t]).size < 3) return { error: 'A conic needs three different points.' };
      return addStatements(m, [`conic ${freshName(m, 'cn')} ${a} ${t} ${b} ${rho}`]);
    } },
  text: { steps: ['point'], hints: ['Click where the text starts (the left end of its baseline).'],
    make(model, [p], { parameters = [] } = {}) {
      return askText((current, parts) => { const [m, a] = pointOf(current, p); return addStatements(m, [`text ${freshName(m, 'T')} ${a} ${parts.join(' ')}`]); }, parameters);
    } },
  'text:path': { steps: ['edge'], hints: ['Click the curve where the text starts, on its side.'],      // SK-025
    make(model, [e], { parameters = [], samples = {} } = {}) {
      const spot = onCurve(model, e.edge, e.world, samples);
      if (!spot) return { error: 'Click a line, an arc, a circle or a curve.' };
      return askText((m, parts, answers) => addStatements(m, [`text ${freshName(m, 'T')} ${curveAnchor(m, e.edge)} ${parts.join(' ')} ${pathOptions(spot, answers.align, curveClosed(m, e.edge)).join(' ')}`]), parameters, [ASK_LETTERS]);
    } },
  divide: { steps: ['edge'], hints: ['Click the line, arc or circle to divide.'],
    make(model, [e]) {
      return { ask: [{ key: 'count', label: 'Pieces', value: '4' }, { key: 'every', label: 'Or a point every (mm)', value: '' }], finish(current, answers) {
        const every = String(answers.every || '').trim();       // AutoCAD's MEASURE: a spacing instead of a count
        if (every) {
          const spacing = lengthToken(every, '');
          if (!spacing || !(parseFloat(spacing) > 0)) return { error: 'Type a spacing above zero, or leave it empty and give the pieces.' };
          return addStatements(current, [`divide ${freshName(current, 'dv')} ${e.edge} every ${spacing}`]);
        }
        const count = Math.round(Number(answers.count));
        if (!(count >= 2 && count <= 500)) return { error: 'Divide into 2 to 500 pieces.' };
        return addStatements(current, [`divide ${freshName(current, 'dv')} ${e.edge} ${count}`]);
      } };
    } },
  chamfer: { steps: ['point'], hints: ['Click a corner where two lines meet.'],
    make(model, [corner], { mode = 'equal' } = {}) {
      if (!corner.point) return { error: 'Click a corner point.' };
      const ask = [{ key: 'd', label: 'Distance', value: '2 mm' }];
      if (mode === 'two') ask.push({ key: 'd2', label: 'Second distance', value: '3 mm' });
      if (mode === 'angle') ask.push({ key: 'angle', label: 'Angle (deg)', value: '45' });
      // audit SK-070: the cut, dashed, while the distances are typed (as the fillet's radius box draws its arc)
      const metres = text => { const token = lengthToken(text, null); return token ? lengthOf(token) : NaN; };
      const ghost = answers => chamferCut(model, corner.point, { d1: metres(answers.d), d2: mode === 'two' ? metres(answers.d2) : metres(answers.d), angle: mode === 'angle' ? Number(answers.angle) : null });
      return { ask, ghost, finish(current, answers) {
        // The distances are entries of the dimensions list (like a fillet's radius), so the chamfer shows its size and a double click changes it.
        const dims = [...current.dims], entry = (text, fallback) => {
          const token = lengthToken(text, null);
          if (!token) return fallback;
          dims.push(token.replace(/(mm|cm|m|in|ft)$/, ' $1')); return `#${dims.length - 1}`;
        };
        const first = entry(answers.d, '2mm');
        const tail = mode === 'two' ? ` ${entry(answers.d2, '3mm')}` : mode === 'angle' ? ` angle ${Number(answers.angle) || 45}` : '';
        return addStatements({ ...current, dims }, [`chamfer ${freshName(current, 'ch')} ${corner.point} ${first}${tail}`]);
      } };
    } },
  blend: { steps: ['edge', 'edge'], hints: ['Click the first curve, near the end to join.', 'Click the second curve: a smooth bspline bridges the gap.'],
    make(model, [e, f], { g2 = false, level = null } = {}) {      // level g2 | g3 | g4 (P15); g2: true is the older way of asking for g2
      const word = ['g2', 'g3', 'g4'].includes(level) ? level : g2 ? 'g2' : '';
      return e.edge === f.edge ? { error: 'Pick two different curves.' } : addStatements(model, [`blend ${freshName(model, 'bl')} ${e.edge} ${f.edge}${word ? ` ${word}` : ''}`]);
    } },
  region: { steps: ['place'], hints: [{ text: 'Click inside a closed region to add it to the profile.', more: 'Click inside a closed region of crossing lines: it becomes (part of) the profile. Click more regions to join them.' }],
    make(model, [p]) { return addStatements(model, [`region ${num(p.world[0])} ${num(p.world[1])}`]); } },
  concentric: { steps: ['round', 'round'], hints: ['Click a circle or arc.', 'Click another: they share a centre.'],
    make(model, [a, b]) { return a.edge === b.edge ? { error: 'Pick two different circles or arcs.' } : addStatements(model, [`concentric ${a.edge} ${b.edge}`]); } },
  // Audit SK-034 (2026-12-08): Virtual sharp. Two lines that do not meet (a fillet or chamfer cut the corner off, or a gap) get a point where
  // their lines would cross, held on both (two `online` rules), so a dimension can run to the sharp corner as in SolidWorks.
  sharp: { steps: ['line', 'line'], hints: ['Click a line.', { text: 'Click another: a point goes where their lines would meet.', more: 'Click another: a point is put where their lines would meet, to dimension to.' }],
    make(model, [a, b]) { return virtualSharp(model, a.edge, b.edge); } },
  collinear: { steps: ['line', 'line'], hints: ['Click a line.', 'Click another: it moves onto the same straight line.'],
    make(model, [a, b]) { return a.edge === b.edge ? { error: 'Pick two different lines.' } : addStatements(model, [`collinear ${a.edge} ${b.edge}`]); } },
  curvature: { steps: ['edge', 'edge'], hints: ['Click a curve.', { text: 'Click the curve sharing its end: same curvature (G2).', more: 'Click the curve that shares its end: they meet with the same tangent and the same curvature (G2).' }],
    make(model, [a, b]) { return a.edge === b.edge ? { error: 'Pick two different curves.' } : addStatements(model, [`curvature ${a.edge} ${b.edge}`]); } },
  flow: { steps: ['edge', 'edge'], hints: ['Click a curve.', { text: 'Click the curve sharing its end: the bend flows on (G3).', more: 'Click the curve that shares its end: same tangent, same curvature, and the curvature changes at the same rate (G3).' }],
    make(model, [a, b]) { return a.edge === b.edge ? { error: 'Pick two different curves.' } : addStatements(model, [`flow ${a.edge} ${b.edge}`]); } },
  smooth: { steps: ['edge', 'edge'], hints: ['Click a curve.', { text: 'Click the curve sharing its end: they meet smoothly.', more: 'Click the curve that shares its end: they meet smoothly (G1).' }],
    make(model, [a, b]) { return a.edge === b.edge ? { error: 'Pick two different curves.' } : addStatements(model, [`smooth ${a.edge} ${b.edge}`]); } },
  symmetric: { steps: ['point', 'point', 'line'], hints: ['Click the first point.', 'Click the point to mirror it.', 'Click the line they are symmetric about.'],
    make(model, [a, b, l]) {
      if (!a.point || !b.point || a.point === b.point) return { error: 'Click two different points first.' };
      return appendItems(model, [{ t: 'symmetric', a: a.point, b: b.point, line: l.edge }]);
    } },
  break: { steps: ['edge'], hints: ['Click a line or arc where it should be broken in two.'],
    make(model, [pick]) { return breakEdge(model, pick.edge, pick.world); } },
  move: { steps: ['place', 'place'], hints: ['Click where the move starts.', 'Click where it ends: the selection moves by the same step.'],
    make(model, [from, to], { selection } = {}) { return transformSelected(model, selection, (u, v) => [u + to.world[0] - from.world[0], v + to.world[1] - from.world[1]]); } },
  'copy-move': { steps: ['place', 'place'], hints: ['Click where the copy starts.', 'Click where it ends: a copy of the selection is put there.'],
    make(model, [from, to], { selection } = {}) { return copySelected(model, selection, (u, v) => [u + to.world[0] - from.world[0], v + to.world[1] - from.world[1]]); } },
  rotate: { steps: ['place'], hints: ['Click the point to turn the selection about.'],
    make(model, [centre], { selection } = {}) {
      return { ask: [{ key: 'angle', label: 'Angle (deg, counter-clockwise)', value: '90' }, { key: 'keep', label: 'Keep relations (yes / no)', value: 'yes' }], finish(current, answers) {
        const turn = Number(answers.angle) * Math.PI / 180;
        if (!Number.isFinite(turn)) return { error: 'Type the angle in degrees.' };
        return transformSelected(current, selection, rotation(centre.world, turn), 1, { keep: !/^n/i.test(String(answers.keep ?? 'yes')), turned: true });
      } };
    } },
  scale: { steps: ['place'], hints: ['Click the point to scale the selection about.'],
    make(model, [centre], { selection } = {}) {
      return { ask: [{ key: 'factor', label: 'Scale factor', value: '2' }, { key: 'keep', label: 'Keep relations (yes / no)', value: 'yes' }], finish(current, answers) {
        const factor = Number(answers.factor);
        if (!(factor > 0)) return { error: 'The factor must be a positive number.' };
        return transformSelected(current, selection, (u, v) => [centre.world[0] + (u - centre.world[0]) * factor, centre.world[1] + (v - centre.world[1]) * factor], factor, { keep: !/^n/i.test(String(answers.keep ?? 'yes')) });
      } };
    } },
  // P15: paste at a point, spline handles and points, canvas calibration
  'paste-at': { steps: ['place'], hints: ['Click where the copied shapes go (their middle lands there).'],
    make(model, [at]) { const clip = sharedClipboard(); return clip ? pasteAt(model, clip, at.world) : { error: 'Copy or cut some shapes first.' }; } },
  // SK-114 / SK-030: the shape chosen in Insert shape, once for each click
  'place-block': { steps: ['place'], hints: ['Click where the shape goes, or the point to join it to.'],
    make(model, [at]) { return toPlace.now ? toPlace.now(model, at) : { error: 'Choose a shape first: Insert shape.' }; } },
  // SK-073 / SK-079: the editor asks the server which edge of the part was clicked (SketchEditor.jsx partClick); nothing is made here
  'convert-edge': { steps: ['part'], hints: ['Click an edge or corner. Ctrl+click: the whole loop.'] },
  'pick-new-edge': { steps: ['part'], hints: ['Click the edge that takes the place of the lost one.'] },
  'spline-handle': { steps: ['point', 'place'], hints: ['Click a fit point of a spline.', 'Click the way the curve should leave it: a tangent handle.'],
    make(model, [at, toward]) {
      const spline = splineOfPoint(model, at.point), p = spot(model, at.point);
      if (!spline || !p) return { error: 'Click a fit point of a spline first.' };
      if (dist(p, toward.world) < 1e-9) return { error: 'Click away from the point to give the direction.' };
      const had = (spline.handles || []).find(([q]) => q === at.point);      // a new direction keeps the pull the handle had (audit SK-069)
      return setSplineHandle(model, spline.name, at.point, deg(Math.atan2(toward.world[1] - p[1], toward.world[0] - p[0])), had?.[2] ?? 1);
    } },
  // audit SK-069: run the spline the other way round (its start becomes its end); the handles turn round with it
  'spline-reverse': { steps: ['edge'], hints: ['Click a spline to run it the other way round.'],
    make(model, [pick]) { return reverseSpline(model, pick.edge); } },
  'spline-point-add': { steps: ['edge'], hints: ['Click a spline where a new fit point should go.'],
    make(model, [pick], { samples = {} } = {}) { return insertSplinePoint(model, pick.edge, pick.world, samples[pick.edge]); } },
  'canvas-calibrate': { steps: ['place', 'place'], hints: [{ text: 'Click the first of two points a known distance apart.', more: 'Click the first of two points on the picture whose true distance you know.' }, 'Click the second point.'],
    make(model, [first, second]) {
      const name = lastCanvas(model);
      if (!name) return { error: 'There is no canvas in this sketch yet: use Canvas to lay a picture under it.' };
      return { ask: [{ key: 'd', label: 'True distance (mm)', value: String(Number((dist(first.world, second.world) * 1000).toFixed(3))) }],
        finish: (current, answers) => calibrateCanvas(current, name, first.world, second.world, Number(answers.d) / 1000) };
    } },
  'canvas-straighten': { steps: ['place', 'place'], hints: ['Click a point on the picture on a line that should be level.', { text: 'Click a second point along that line to level it.', more: 'Click a second point along that line: the picture turns until it is level.' }],
    make(model, [first, second]) { const name = lastCanvas(model); return name ? straightenCanvas(model, name, first.world, second.world) : { error: 'There is no canvas in this sketch yet.' }; } },
  'pattern-circular': { steps: ['place'], hints: ['Click the centre to repeat the selection round.'],
    make(model, [centre], { selection, parameters = [] } = {}) {
      const names = selectedEdgeNames(selection);
      // `orbs(answers, skip)`: the instances as the box has them now, for the orbs the editor draws (click one to skip it: answers.skip lists the skipped keys)
      return { ask: [{ key: 'count', label: 'Copies in all', value: '6' }, { key: 'angle', label: 'Total angle (deg)', value: '360' }],
        orbs: (answers, skip = []) => circularOrbs(model, names, centre.world, evalCount(withPrefix(String(answers?.count ?? ''), parameters), parameters), evalAngle(withPrefix(String(answers?.angle ?? ''), parameters), parameters) * 180 / Math.PI, skip),
        finish(current, answers) {
          if (!names.length) return { error: 'Select the shapes to copy first.' };
          const [m, centreName] = pointOf(current, centre);      // the copies are held round this point (linked, as SolidWorks does)
          const out = putPattern(m, { kind: 'circular', names, centre: centreName }, { count: answers.count, angle: answers.angle }, answers.skip || [], parameters);      // one statement: Edit pattern opens it again (SK-044)
          return out.error ? out : out.model;
        } };
    } },
  aerofoil: { steps: ['point', 'place'], hints: ['Click the leading edge.', 'Click the trailing edge: the chord and its angle.'],
    make(model, [lead, trail]) {
      return { ask: [{ key: 'code', label: 'NACA code', value: '2412' }], finish(current, answers) {
        const code = String(answers.code || '').replace(/naca/i, '').trim();
        if (!/^\d{4,5}$/.test(code)) return { error: 'Give a NACA 4- or 5-digit code, such as 2412 or 23012.' };
        let m = current, a; [m, a] = pointOf(m, lead);
        const pa = spot(m, a), chord = dist(pa, trail.world);
        if (chord < 1e-6) return { error: 'Click the trailing edge away from the leading edge.' };
        return addStatements(m, [`aerofoil ${freshName(m, 'W')} ${a} ${code} ${mm(chord)} ${deg(Math.atan2(trail.world[1] - pa[1], trail.world[0] - pa[0]))}`]);
      } };
    } },
};
// The last canvas of a sketch (the one Edit canvas works on), or null.
export function lastCanvas(model) {
  const rows = model.items.filter(item => item.t === 'raw' && item.text.split(/\s+/)[0] === 'canvas');
  return rows.length ? rows[rows.length - 1].text.split(/\s+/)[1] : null;
}
// The click tool a ribbon tool runs with its chosen way of taking clicks, or null for the editor's own tools.
export function clickToolOf(tool, variants = {}) {
  const variant = variants[tool];
  if (CLICK_TOOLS[`${tool}:${variant}`]) return `${tool}:${variant}`;
  if (tool === 'polygon' && variants.polygonMode && CLICK_TOOLS[`polygon:${variants.polygonMode}`]) return `polygon:${variants.polygonMode}`;
  return CLICK_TOOLS[tool] ? tool : null;
}
// Whether a pick suits a step: { ok } or { error }.
export function pickFits(model, step, pick) {
  if (step === 'point' || step === 'place') return { ok: true };
  const edge = pick.edge && edgeItem(model, pick.edge);
  if (step === 'end') {
    if (!pick.point) return { error: 'Click the end point of a line or arc.' };
    return edgesOf(model).some(row => (isLine(row) || row.t === 'arc') && (row.a === pick.point || row.b === pick.point)) ? { ok: true } : { error: 'That point is not the end of a line or an arc.' };
  }
  if (!pick.edge) return { error: step === 'line' ? 'Click a line.' : step === 'round' ? 'Click a circle or an arc.' : 'Click a line, circle or arc.' };
  if (step === 'line' && ORIGIN_AXES[pick.edge]) return { ok: true };      // the origin's own axis
  if (step === 'line' && !isLine(edge)) return { error: 'Click a line.' };
  if (step === 'round' && !isRound(edge)) return { error: 'Click a circle or an arc.' };
  return { ok: true };
}

// ---------------------------------------------------------------- geometry helpers
export function circumcentre(a, b, c) {
  const d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]));
  if (Math.abs(d) < 1e-18) return null;
  const s = p => p[0] * p[0] + p[1] * p[1];
  return [(s(a) * (b[1] - c[1]) + s(b) * (c[1] - a[1]) + s(c) * (a[1] - b[1])) / d, (s(a) * (c[0] - b[0]) + s(b) * (a[0] - c[0]) + s(c) * (b[0] - a[0])) / d];
}
const gap = (a, b, p) => { const l = dist(a, b) || 1; return Math.abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / l; };
export function distanceToEdge(model, name, p) {
  const edge = edgeItem(model, name);
  if (!edge) return 0;
  if (isLine(edge)) return gap(spot(model, edge.a), spot(model, edge.b), p);
  const c = spot(model, edge.c), r = edge.t === 'circle' ? edge.r : dist(c, spot(model, edge.a));
  return Math.abs(dist(c, p) - r);
}
const rotation = (centre, turn) => (u, v) => { const x = u - centre[0], y = v - centre[1], c = Math.cos(turn), s = Math.sin(turn); return [centre[0] + x * c - y * s, centre[1] + x * s + y * c]; };
function lengthToken(text, fallback) {
  const match = /^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft)?\s*$/i.exec(String(text ?? ''));
  return match ? `${match[1]}${(match[2] || 'mm').toLowerCase()}` : fallback;
}

// ---------------------------------------------------------------- the selection: transform, copy, clipboard, break
// The points a selection moves: selected points and every point of a selected edge.
export function selectedPoints(model, selection = new Set()) {
  const out = new Set();
  for (const key of selection) {
    if (key.startsWith('p:')) out.add(key.slice(2));
    if (key.startsWith('e:')) { const edge = edgeItem(model, key.slice(2)); if (edge) endsOf(edge).forEach(name => out.add(name)); }
  }
  out.delete(ORIGIN);
  return out;
}
// The copies of blocks any of `names` belongs to, moved, turned and scaled whole: their other points join `names`.
function movedCopies(model, names, map, factor) {
  const copies = new Set([...names].map(name => copyOf(model, name)).filter(Boolean));
  if (!copies.size) return model;
  const derived = { ...model.derived }, turn = deg(Math.atan2(map(1, 0)[1] - map(0, 0)[1], map(1, 0)[0] - map(0, 0)[0]));
  const items = model.items.map(item => {
    if (!copies.has(item)) return item;
    const row = readCopy(item.text), [u, v] = map(metresOf(row.u), metresOf(row.v));
    for (const [name, point] of Object.entries(derived)) if (point.raw === row.name) { const [pu, pv] = map(point.u, point.v); derived[name] = { ...point, u: pu, v: pv }; names.add(name); }
    return { ...item, text: writeCopy({ ...row, ...placeText(u, v), turn: row.turn + turn, scale: row.scale * factor }) };
  });
  return { ...model, items, derived };
}
const selectedEdgeNames = (selection = new Set()) => [...selection].filter(key => key.startsWith('e:')).map(key => key.slice(2));
// Move, turn or scale the selection where it is: each of its points goes through `map`, a circle's radius is scaled by `factor`.
// options.keep (P15): true (the default) keeps every rule and dimension; false lets go of the ones that tie the selection to the rest of the
// sketch (a rule or dimension naming both a moved and an unmoved point or edge), and, when `turned`, of the level / upright rules and the
// angles of the turned lines, so the selection lands where it was put instead of being pulled back.
export function transformSelected(model, selection, map, factor = 1, options = {}) {
  const scaled = new Set(selectedEdgeNames(selection));
  model = writtenOut(model, scaled);      // a side of a shape kept as one statement: its points are plain points first
  const names = selectedPoints(model, selection);
  model = movedCopies(model, names, map, factor);      // a block's copy goes as one piece, and turns and scales with it (SK-114)
  if (!names.size) return { error: 'Select the shapes first (Select, then click or Shift-click them).' };
  if (options.keep === false) model = letGo(model, names, scaled, Boolean(options.turned));
  const keep = options.keep !== false;
  const before = keep && options.turned ? turnFree(model, names) : model;
  const moved = { ...before, items: before.items.map(item => {
    if (item.t === 'point' && names.has(item.name)) { const [u, v] = map(item.u, item.v); return { ...item, u, v }; }
    if (item.t === 'circle' && scaled.has(item.name) && factor !== 1) return { ...item, r: item.r * factor };
    if (item.t === 'ellipse' && scaled.has(item.name) && factor !== 1) return { ...item, rx: item.rx * factor, ry: item.ry * factor };
    return item;
  }) };
  if (!keep) return moved;
  // Keep constraints: the rules stay, and every dimension the move changes takes the value it measures where the selection was put, so the
  // solver does not pull the selection back to where it was (before, a moved, turned or scaled shape that was dimensioned to the origin or to
  // itself jumped straight back). Changed: a distance from a moved point to one that stays, an angle between a turned line and one that does
  // not, and with a scale every length inside the selection and the size of a scaled circle or arc. A dimension that is a name or an
  // expression cannot take a new value and still holds.
  const changes = dimsChangedBy(moved, names, scaled, factor, Boolean(options.turned));
  const out = changes.length ? restoreDims(moved, changes).model : moved;
  return { ...out, items: out.items.map(item => {
    if (item.t === 'turned') return { t: 'dim', kind: 'angle', a: item.line, b: null, value: String(Number(angleOf(out, edgeItem(out, item.line)).toFixed(4))) };
    if (item.turnedFrom) { const { turnedFrom, ...rest } = item; return rest; }
    return item;
  }) };
}
// A turn: a level or upright line that turns with the selection gets an angle dimension for the way it will point instead (a turned line
// cannot stay level), and a dx or dy between two turned points along a level or upright line becomes the distance it measures (the same
// value, turned). Lines with one end turning keep their rules: those are the ties Keep constraints keeps.
function turnFree(model, names) {
  const inside = name => { const edge = edgeItem(model, name); return edge && isLine(edge) && names.has(edge.a) && names.has(edge.b); };
  const items = model.items.map(item => {
    if (['horizontal', 'vertical'].includes(item.t) && item.refs.length === 1 && inside(item.refs[0])) return { t: 'turned', rule: item.t, line: item.refs[0] };
    if (item.t === 'dim' && !item.driven && (item.kind === 'dx' || item.kind === 'dy') && names.has(item.a) && names.has(item.b)) {
      const p = pointAt(model, item.a), q = pointAt(model, item.b), across = item.kind === 'dx' ? q.v - p.v : q.u - p.u;
      if (Math.abs(across) < 1e-9) return { ...item, kind: 'distance', turnedFrom: item.kind };
    }
    return item;
  });
  return { ...model, items };
}
function dimsChangedBy(model, names, scaled, factor, turned) {
  const out = [], inEdge = edge => endsOf(edge).every(point => names.has(point));
  model.items.forEach((item, index) => {
    if (item.t === 'turned') return;
    if (item.t !== 'dim' || item.driven || item.ordinate) return;
    if (['dx', 'dy', 'distance'].includes(item.kind)) {
      const ins = [item.a, item.b].filter(point => names.has(point)).length;
      if (ins === 1 || (ins === 2 && (factor !== 1 || item.turnedFrom))) out.push(index);
    } else if (item.kind === 'radius' || item.kind === 'diameter') {
      const edge = edgeItem(model, item.edge);
      if (edge && (factor !== 1 ? (scaled.has(edge.name) || inEdge(edge)) : !inEdge(edge) && endsOf(edge).some(point => names.has(point)))) out.push(index);
    } else if (item.kind === 'angle' && turned) {
      const lines = [item.a, item.b].filter(Boolean).map(name => edgeItem(model, name));
      if (lines.every(Boolean) && (lines.length === 1 ? inEdge(lines[0]) : inEdge(lines[0]) !== inEdge(lines[1]))) out.push(index);
    }
  });
  return out;
}
const RULE_REFS = item => [...(item.refs || []), ...['a', 'b', 'c', 'line', 'edge', 'p'].map(key => item[key]).filter(value => typeof value === 'string')];
function letGo(model, points, edges, turned) {
  const moved = new Set([...points, ...edges]);
  const ownEdges = new Set(edgesOf(model).filter(edge => endsOf(edge).every(point => points.has(point))).map(edge => edge.name));
  edges.forEach(name => ownEdges.add(name));
  const cut = new Set();
  model.items.forEach((item, index) => {
    if (item.t === 'point' || item.t === 'raw' || item.t === 'construction' || ['line', 'axis', 'arc', 'circle', 'ellipse', 'spline'].includes(item.t)) return;
    const refs = RULE_REFS(item), inside = refs.filter(ref => moved.has(ref) || ownEdges.has(ref)).length;
    if (inside && inside < refs.length) cut.add(index);                 // ties a moved shape to one that stays
    else if (inside && turned && (['horizontal', 'vertical'].includes(item.t) || (item.t === 'dim' && ['angle', 'dx', 'dy'].includes(item.kind)))) cut.add(index);
  });
  return cut.size ? removeSelected(model, new Set([...cut].map(index => `r:${index}`))) : model;
}
// A copy of the selected edges through `map` (Move/Copy, circular pattern).
export function copySelected(model, selection, map) {
  const names = selectedEdgeNames(selection);
  if (!names.length) return { error: 'Select the shapes to copy first.' };
  return copyEdges(model, names, map, { keepRules: kind => kind !== 'horizontal' && kind !== 'vertical' });
}
// What Copy puts on the sketch clipboard: the selected edges and their points, as items.
export function clipboardOf(model, selection) {
  const picked = selectedEdgeNames(selection).map(name => edgeItem(model, name)).filter(Boolean), lines = new Set(picked.filter(edge => !edge.corner).flatMap(edge => drawnEnds(model, edge)));
  const edges = picked.filter(edge => !edge.corner || edge.made !== edge.name || !drawnEnds(model, edge).every(end => lines.has(end)));      // a fillet goes with neither of its lines: those run to the corner
  const names = new Set(edges.flatMap(endsOf));
  const points = [...names].filter(name => name !== ORIGIN).map(name => pointAt(model, name)).filter(Boolean).map(point => ({ t: 'point', name: point.name, u: point.u, v: point.v, fixed: Boolean(point.fixed) }));
  const origin = names.has(ORIGIN) ? [{ t: 'point', name: ORIGIN, u: 0, v: 0, fixed: false }] : [];
  return edges.length ? { edges, points: [...points, ...origin], construction: edges.filter(edge => isConstruction(model, edge.name)).map(edge => edge.name) } : null;      // construction shapes paste as construction
}
// The sketch clipboard (P15): one for the whole session, so what is copied in one sketch pastes into another.
let sharedClip = null;
export const rememberClip = clip => { sharedClip = clip; return clip; };
export const sharedClipboard = () => sharedClip;
// Where a clipboard is: the middle of its points' box. Paste at a point moves that there.
export function clipboardCentre(clip) {
  if (!clip?.points?.length) return [0, 0];
  const us = clip.points.map(p => p.u), vs = clip.points.map(p => p.v);
  return [(Math.min(...us) + Math.max(...us)) / 2, (Math.min(...vs) + Math.max(...vs)) / 2];
}
export function pasteAt(model, clip, at) {
  const [cu, cv] = clipboardCentre(clip);
  return pasteClipboard(model, clip, at[0] - cu, at[1] - cv);
}
// Paste: the clipboard's edges and points with new names, a step (du, dv) from where they were copied.
export function pasteClipboard(model, clip, du = 0, dv = 0) {
  if (!clip) return model;
  let m = model;
  const renamed = new Map(), made = [];
  for (const point of clip.points) {
    const [next, name] = addPoint(m, point.u + du, point.v + dv); m = next; renamed.set(point.name, name);
  }
  for (const edge of clip.edges) {
    const name = freshName(m, { line: 'l', axis: 'ax', arc: 'k', circle: 'c', ellipse: 'el', spline: 's' }[edge.t] || 'e');
    const copy = { ...edge, name };
    for (const key of ['a', 'b', 'c']) if (copy[key]) copy[key] = renamed.get(copy[key]) || copy[key];
    if (copy.points) copy.points = copy.points.map(p => renamed.get(p) || p);
    if (copy.handles) copy.handles = copy.handles.map(([p, d]) => [renamed.get(p) || p, d]);
    m = appendItems(m, [copy]); made.push(name);
    if ((clip.construction || []).includes(edge.name)) m = setConstruction(m, name, true);
  }
  return m;
}
// Cut: copy, then remove what was selected.
export const cutSelection = (model, selection) => removeSelected(model, selection);
// Break a line or arc in two at the point of it nearest `at`: the pieces share a new point and stay in line (collinear) or on one circle.
// What the two pieces keep of the rules on the old edge:
// - a rule about where it lies (level, upright, parallel, online, angle, radius, equal radius, concentric, ...) stays on the first piece; the
//   pieces are tied together so it holds for both: two lines by `parallel` (they share the new point, so they are in line: one equation; the
//   old `collinear` repeated what the shared point already gives and marked a fully defined sketch over-defined), a level or upright line by the
//   same rule on the second piece; two arcs by the shared centre and point (nothing to add);
// - a rule about how far it runs (equal length, the middle of a line or of an arc, an arc's sweep or length, edges mirrored end for end) goes to
//   a construction copy of the old edge between its old ends, so it still measures the whole span (before, an arc's sweep dimension squeezed the
//   second piece to nothing and a line's equal rule halved the other line); a middle of a line becomes the middle of its two old ends;
// - a rule at the old far end (tangent, smooth or curvature with a shape that touches only that end) moves to the second piece;
// - construction and fixed-curve marks are given to both pieces, and an offset that named the old edge names both, in chain order.
const SPAN_RULES = { line: ['equal'], arc: [] };
const AT_END_RULES = ['tangent', 'smooth', 'curvature', 'flow'];
export function breakEdge(model, name, at) {
  const edge = edgeItem(model, name);
  if (!edge || !(isLine(edge) || edge.t === 'arc')) return { error: 'Break works on lines and arcs.' };
  if (edge.t === 'axis') return { error: 'Break works on lines and arcs, not on a centre line.' };
  let m = model, middle;
  if (isLine(edge)) {
    const a = spot(m, edge.a), b = spot(m, edge.b), length2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2;
    const t = ((at[0] - a[0]) * (b[0] - a[0]) + (at[1] - a[1]) * (b[1] - a[1])) / (length2 || 1);
    if (!(t > 1e-6 && t < 1 - 1e-6)) return { error: 'Click between the ends of the line.' };
    [m, middle] = addPoint(m, a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]));
  } else {
    const c = spot(m, edge.c), r = dist(c, spot(m, edge.a)), turn = Math.atan2(at[1] - c[1], at[0] - c[0]);
    [m, middle] = addPoint(m, c[0] + r * Math.cos(turn), c[1] + r * Math.sin(turn));
  }
  const made = freshName(m, isLine(edge) ? 'l' : 'k');
  const piece = { ...edge, name: made, a: middle, b: edge.b };
  const takenWithPiece = takenNames(m); takenWithPiece.add(made);
  let n = 1; while (takenWithPiece.has(`${isLine(edge) ? 'lc' : 'kc'}${n}`)) n += 1;
  const span = `${isLine(edge) ? 'lc' : 'kc'}${n}`;      // the construction copy, made only when a rule needs it
  let needsSpan = false;
  const touchesOnlyFarEnd = other => {
    const ends = endsOf(edgeItem(m, other) || {});
    return ends.includes(edge.b) && !ends.includes(edge.a);
  };
  const rename = (refs, from, to) => refs.map(ref => ref === from ? to : ref);
  const level = [], later = [], marks = [];
  const items = m.items.flatMap(item => {
    if (item === edge || (item.name === name && item.t === edge.t)) return [{ ...item, b: middle }];
    if (item.t === 'construction' || item.t === 'fixcurve') { if (item.refs.includes(name)) marks.push(item.t); return [item]; }
    if (['horizontal', 'vertical'].includes(item.t) && item.refs.length === 1 && item.refs[0] === name) { level.push(item.t); return [item]; }
    if (EDGE_RULE_NAMES.has(item.t) && item.refs.includes(name)) {
      if (SPAN_RULES[edge.t === 'arc' ? 'arc' : 'line'].includes(item.t)) { needsSpan = true; later.push({ ...item, refs: rename(item.refs, name, span) }); return []; }
      if (AT_END_RULES.includes(item.t) && item.refs.length === 2 && touchesOnlyFarEnd(item.refs.find(ref => ref !== name))) { later.push({ ...item, refs: rename(item.refs, name, made) }); return []; }
      return [item];
    }
    if (item.t === 'midpoint' && !item.c && item.b === name) {
      if (isLine(edge)) return [{ ...item, b: edge.a, c: edge.b }];      // the middle of the old line is the middle of its old ends
      needsSpan = true; later.push({ ...item, b: span }); return [];     // the middle of the old arc: on the construction copy
    }
    if (item.t === 'symmetric' && (item.a === name || item.b === name)) { needsSpan = true; later.push({ ...item, a: item.a === name ? span : item.a, b: item.b === name ? span : item.b }); return []; }
    if (item.t === 'dim' && item.edge === name && ['arclength', 'arcangle'].includes(item.kind)) { needsSpan = true; later.push({ ...item, edge: span }); return []; }
    if (item.t === 'raw') {
      const words = item.text.trim().split(/\s+/);
      if (!words.includes(name)) return [item];
      if (words[0] === 'symmetric' && words.length === 4 && words.slice(1, 3).includes(name)) { needsSpan = true; later.push({ t: 'raw', text: rename(words, name, span).join(' ') }); return []; }
      if (AT_END_RULES.includes(words[0]) && words.length === 3 && touchesOnlyFarEnd(words[1] === name ? words[2] : words[1])) { later.push({ t: 'raw', text: rename(words, name, made).join(' ') }); return []; }
      if (words[0] === 'offset') {      // the offset runs along both pieces: the new one goes next to the old one, on the side it joins
        const at = words.indexOf(name), before = words[at - 1], next = words[at + 1];
        const joinsBefore = before && endsOf(edgeItem(m, before) || {}).includes(edge.b), joinsNext = next && endsOf(edgeItem(m, next) || {}).includes(edge.a);
        const pair = joinsBefore || joinsNext ? [made, name] : [name, made];
        later.push({ t: 'raw', text: [...words.slice(0, at), ...pair, ...words.slice(at + 1)].join(' ') }); return [];
      }
    }
    return [item];
  });
  m = { ...m, items };
  const tie = isLine(edge) ? (level.length ? level.map(t => ({ t, refs: [made] })) : [{ t: 'parallel', refs: [name, made] }]) : [];
  const spanItems = needsSpan ? [{ ...edge, name: span }, { t: 'construction', refs: [span] }] : [];
  return appendItems(m, [piece, ...tie, ...marks.map(t => ({ t, refs: [made] })), ...spanItems, ...later]);
}
const EDGE_RULE_NAMES = new Set(['horizontal', 'vertical', 'parallel', 'perpendicular', 'equal', 'tangent']);

// ---------------------------------------------------------------- Dynamic Mirror
// While a mirror line is chosen, every edge that appears (and is not the line, nor a twin made earlier) gets its linked mirror image, with symmetric rules between matching points.
// `seen` is the set of edge names already dealt with; returns { model, seen, gone } (gone: the mirror line no longer exists, so the mode should end).
export function dynamicMirror(model, axisName, seen) {
  const all = edgesOf(model), names = new Set(all.map(edge => edge.name));
  if (!names.has(axisName) && !ORIGIN_AXES[axisName]) return { model, seen: new Set(names), gone: true };
  const fresh = all.filter(edge => !seen.has(edge.name) && edge.name !== axisName && !edge.corner).map(edge => edge.name);
  if (!fresh.length) return { model, seen: new Set([...seen, ...names]), gone: false };
  const next = mirrorEdges(model, fresh, axisName, true);
  return { model: next, seen: new Set([...seen, ...edgesOf(next).map(edge => edge.name)]), gone: false };
}

// ---------------------------------------------------------------- offsets of a chain
// The selected lines, arcs and circles in chain order (each shares an end with the next), for `offset NAME D E1 E2 ...`.
// Where each edge ends as it is drawn: at the fillet or chamfer that cuts it back, as the solver gave it; the points of its statement when it has
// not been solved yet (then all of them are read so: a mix would not meet).
const drawnEnds = (model, edge) => model.made?.parts?.[edge.name]?.points || [edge.a, edge.b];
const endsAmong = (model, edges) => (edges.every(edge => model.made?.parts?.[edge.name]?.points?.length === 2) ? edge => model.made.parts[edge.name].points : edge => [edge.a, edge.b]);
// The fillets and chamfers between two of the named edges, with them: an offset follows them round the corner (audit SK-036: it had sharp corners).
export function withCorners(model, names) {
  const wanted = new Set(names), all = edgesOf(model), ends = new Set(all.filter(edge => wanted.has(edge.name)).flatMap(edge => drawnEnds(model, edge)));
  return [...names, ...all.filter(edge => edge.corner && !wanted.has(edge.name) && drawnEnds(model, edge).every(end => ends.has(end))).map(edge => edge.name)];
}
export function chainOrder(model, names) {
  const edges = names.map(name => edgeItem(model, name)).filter(Boolean);
  const open = edges.filter(edge => edge.t !== 'circle'), circles = edges.filter(edge => edge.t === 'circle');
  if (open.length < 2) return [...open, ...circles].map(edge => edge.name);
  const ends = endsAmong(model, open);
  const count = new Map();
  for (const edge of open) for (const end of ends(edge)) count.set(end, (count.get(end) || 0) + 1);
  let current = open.find(edge => ends(edge).some(end => count.get(end) === 1)) || open[0];
  const out = [current], used = new Set([current.name]);
  let here = ends(current).find(end => count.get(end) > 1 && open.some(other => other !== current && ends(other).includes(end))) || ends(current)[1];
  while (out.length < open.length) {
    const next = open.find(edge => !used.has(edge.name) && ends(edge).includes(here));
    if (!next) break;
    out.push(next); used.add(next.name);
    here = ends(next).find(end => end !== here);
  }
  return [...out, ...open.filter(edge => !used.has(edge.name)), ...circles].map(edge => edge.name);
}
// The distance (typed "2mm" or "-2 mm") is kept in the dimensions list, so it is a driving dimension: the statement reads `offset of1 #0 ...`
// (`-#0` for the other side) and the label on the drawing edits entry 0 (S-l). An unreadable distance is written as typed, as before.
// `options`: { both: true } also offsets to the other side (SolidWorks' Bi-directional; the solver's `symmetric`), { cap: 'line' | 'arc' } closes the two ends of an open chain
// (Cap ends; needs both), and `chain` selection is done beforehand by chainFrom.
// Audit SK-071 (2026-12-08): { copiesConstruction: true } makes the copies construction (Offset geometry), { free: true } breaks the link:
// the copies stay where they land and no longer follow the shapes they were offset from.
export function offsetWords(options = {}) {
  const both = !!(options.both || options.cap);
  return [both ? 'symmetric' : '', both && options.cap === 'arc' ? 'caparc' : both && options.cap === 'line' ? 'capline' : '', options.free ? 'free' : '', options.copiesConstruction ? 'construction' : ''].filter(Boolean);
}
// What is typed in the Offset box: "2", "-2 mm" or an expression with the model's parameters ("inputs.wall / 2"), as the statement takes it; null when it is none.
export function offsetDistance(text, unit, parameters = []) {
  const typed = String(text ?? '').trim(), plain = /^(-?\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft)?$/i.exec(typed);
  if (plain) return `${plain[1]}${plain[2] || unit}`;
  const body = withPrefix(typed.replace(/^-\s*/, ''), parameters), value = body && evalDimension(body, parameters);
  return Number.isFinite(value) && value > 0 ? `${typed.startsWith('-') ? '-' : ''}${body}` : null;
}
// A slot of one width round a chain of lines and arcs, a closed outline, a circle, an ellipse or a spline.
export function slotAlong(model, names, width, parameters = []) {
  const typed = offsetDistance(width, 'mm', parameters), edges = names.map(name => edgeItem(model, name)).filter(Boolean);
  if (!typed || typed.startsWith('-')) return { error: 'That is not a width. Type a length, or a parameter that holds one.' };
  if (edges.length > 1 && edges.some(edge => !['line', 'arc'].includes(edge.t))) return { error: 'Pick one chain of lines and arcs, or one curve.' };
  const chain = chainOrder(model, withCorners(model, names)), uses = new Map();
  for (const name of chain) { const edge = edgeItem(model, name); if (edge?.a && edge?.b) for (const end of drawnEnds(model, edge)) uses.set(end, (uses.get(end) || 0) + 1); }
  const open = edges[0]?.t === 'spline' ? edges[0].points[0] !== edges[0].points.at(-1) : [...uses.values()].some(count => count === 1);
  const made = addStatements({ ...model, dims: [...model.dims, typed.replace(/^([\d.]+)(mm|cm|m|in|ft)$/, '$1 $2')] }, [`offset ${freshName(model, 'S')} #${model.dims.length}*0.5 ${chain.join(' ')} symmetric${open ? ' caparc' : ''}`]);
  return madeConstruction(made, names);
}
export function offsetStatement(model, names, distance, options = {}) {
  const match = /^\s*(-?)(\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft)?\s*$/i.exec(String(distance));
  const chain = chainOrder(model, withCorners(model, names)).join(' '), tail = offsetWords(options).join(' '), more = tail ? ` ${tail}` : '';
  const value = match ? null : evalDimension(String(distance).replace(/^\s*-/, ''), options.parameters);
  if (!match && Number.isFinite(value) && value > 0) {      // an expression: inputs.gap, wall/2 (gap audit SK-046)
    const back = /^\s*-/.test(distance) ? '-' : '', made = addStatements({ ...model, dims: [...model.dims, String(distance).trim().replace(/^-\s*/, '')] }, [`offset ${freshName(model, 'of')} ${back}#${model.dims.length} ${chain}${more}`]);
    return options.baseConstruction ? madeConstruction(made, names) : made;
  }
  const statement = match ? `offset ${freshName(model, 'of')} ${match[1]}#${model.dims.length} ${chain}${more}` : `offset ${freshName(model, 'of')} ${distance} ${chain}${more}`;
  const made = match ? addStatements({ ...model, dims: [...model.dims, `${match[2]} ${match[3] || 'mm'}`] }, [statement]) : addStatements(model, [statement]);
  return options.baseConstruction ? madeConstruction(made, names) : made;
}
// "Base geometry" of SolidWorks' Offset Entities Construction geometry group: the shapes that were offset become construction (dashed, left out of the profile), so only
// the offset copies stay as the outline. Shapes that are construction already, or not edges of this sketch, are skipped.
export function madeConstruction(model, names = []) {
  const edges = new Set(edgesOf(model).map(edge => edge.name)), fresh = [...new Set(names)].filter(name => edges.has(name) && !isConstruction(model, name));
  return fresh.length ? addStatements(model, [`construction ${fresh.join(' ')}`]) : model;
}
// Select chain (Offset): the lines and arcs joined to the named ones, end to end, through points where exactly two of them meet (a junction of three or more stops the chain).
export function chainFrom(model, names) {
  const open = edgesOf(model).filter(edge => edge.t === 'line' || edge.t === 'arc'), ends = endsAmong(model, open);
  const meets = new Map();
  for (const edge of open) for (const end of ends(edge)) meets.set(end, [...(meets.get(end) || []), edge]);
  const out = new Set(names.filter(name => open.some(edge => edge.name === name)));
  const queue = [...out];
  while (queue.length) {
    const next = queue.pop(), edge = open.find(row => row.name === next);
    for (const end of ends(edge)) {
      const here = meets.get(end) || [];
      if (here.length !== 2) continue;
      for (const other of here) if (!out.has(other.name)) { out.add(other.name); queue.push(other.name); }
    }
  }
  return [...names.filter(name => !out.has(name)), ...out];
}

// ---------------------------------------------------------------- AutoConstrain and the constrainer list
// The rules the solver offered (editor state `suggest`), added as statements.
export const applySuggestions = (model, texts = []) => texts.length ? addStatements(model, texts) : model;
// Every rule and dimension of the sketch, for the Sketch Constrainer list: { index, text, kind }.
const RULE_WORDS = new Set(['horizontal', 'vertical', 'coincident', 'parallel', 'perpendicular', 'equal', 'tangent', 'midpoint', 'online', 'symmetric', 'fix',
  'concentric', 'collinear', 'bisect', 'along', 'smooth', 'curvature', 'flow', 'construction', 'infinite', 'oneway', 'equallength']);
export function constraintRows(model, writeItem) {
  const out = [];
  model.items.forEach((item, index) => {
    const text = writeItem(item), word = text.split(/\s+/)[0];
    if (item.t === 'dim' || RULE_WORDS.has(word) || word === 'ref') out.push({ index, text, kind: item.t === 'dim' || word === 'ref' ? 'dimension' : 'rule' });
  });
  return out;
}

// ---------------------------------------------------------------- references from the body under the sketch (mesh based)
// Where the sketch plane cuts the model's meshes: straight pieces [[u1, v1], [u2, v2]] in the plane's own axes.
export function meshSection(meshes = [], plane, axes) {
  const { origin, u, v, n } = axes;
  const out = [];
  const local = p => [(p[0] - origin[0]) * u[0] + (p[1] - origin[1]) * u[1] + (p[2] - origin[2]) * u[2], (p[0] - origin[0]) * v[0] + (p[1] - origin[1]) * v[1] + (p[2] - origin[2]) * v[2]];
  for (const mesh of meshes) {
    const vertices = mesh.vertices || mesh.positions || [], faces = mesh.faces || mesh.indices || mesh.triangles || [];
    const at = i => Array.isArray(vertices[i]) ? vertices[i] : [vertices[3 * i], vertices[3 * i + 1], vertices[3 * i + 2]];
    const corners = Array.isArray(faces[0]) ? faces : Array.from({ length: Math.floor(faces.length / 3) }, (_, i) => [faces[3 * i], faces[3 * i + 1], faces[3 * i + 2]]);
    for (const tri of corners) {
      const p = tri.map(at), s = p.map(q => (q[0] - origin[0]) * n[0] + (q[1] - origin[1]) * n[1] + (q[2] - origin[2]) * n[2]);
      const hits = [];
      for (let i = 0; i < 3; i++) {
        const j = (i + 1) % 3;
        if ((s[i] > 0) !== (s[j] > 0) && Math.abs(s[i] - s[j]) > 1e-15) { const t = s[i] / (s[i] - s[j]); hits.push(local([0, 1, 2].map(k => p[i][k] + t * (p[j][k] - p[i][k])))); }
      }
      if (hits.length === 2 && dist(hits[0], hits[1]) > 1e-9) out.push(hits);
    }
  }
  return out;
}
// The outline the meshes sweep spinning about a sketch line (a, b in the plane's u, v): stations along it, the furthest reach on one side.
export function meshSpun(meshes = [], axes, a, b, stations = 120) {
  const { origin, u, v, n } = axes;
  const d = [b[0] - a[0], b[1] - a[1]], length = Math.hypot(...d);
  if (length < 1e-12) return [];
  const dir = [d[0] / length, d[1] / length], side = [-dir[1], dir[0]];
  const start3 = [0, 1, 2].map(k => origin[k] + a[0] * u[k] + a[1] * v[k]), axis3 = [0, 1, 2].map(k => dir[0] * u[k] + dir[1] * v[k]);
  const reach = new Map();
  let low = Infinity, high = -Infinity;
  const spots = [];
  for (const mesh of meshes) {
    const vertices = mesh.vertices || mesh.positions || [];
    const count = Array.isArray(vertices[0]) ? vertices.length : Math.floor(vertices.length / 3);
    for (let i = 0; i < count; i++) {
      const p = Array.isArray(vertices[i]) ? vertices[i] : [vertices[3 * i], vertices[3 * i + 1], vertices[3 * i + 2]];
      const w = [0, 1, 2].map(k => p[k] - start3[k]), t = w[0] * axis3[0] + w[1] * axis3[1] + w[2] * axis3[2];
      const r = Math.sqrt(Math.max(w[0] ** 2 + w[1] ** 2 + w[2] ** 2 - t * t, 0));
      spots.push([t, r]); low = Math.min(low, t); high = Math.max(high, t);
    }
  }
  if (!spots.length) return [];
  const width = (high - low) / stations || 1e-6;
  for (const [t, r] of spots) { const k = Math.min(stations, Math.floor((t - low) / width)); reach.set(k, Math.max(reach.get(k) || 0, r)); }
  const line = [];
  for (let k = 0; k <= stations; k++) if (reach.has(k)) { const t = low + k * width, r = reach.get(k); line.push([a[0] + dir[0] * t + side[0] * r, a[1] + dir[1] * t + side[1] * r]); }
  void n;
  return line.slice(1).map((p, i) => [line[i], p]);
}

// ---------------------------------------------------------------- DXF and SVG into the sketch
// The files are read in drawingRead.js.
export { DXF_METRES, DXF_UNITS, dxfFacts, parseDxf, parseSvg, readDxf, readSvg } from './drawingRead.js';
// Shapes (from parseDxf / parseSvg, in file units) as sketch statements, scaled to metres and placed at `offset`. Points that meet are
// shared, so outlines close.
export function shapesToStatements(model, shapes, scale = 0.001, offset = [0, 0], placement = {}) {
  const angle = (placement.angle || 0) * Math.PI / 180;
  const cos = Math.cos(angle), sin = Math.sin(angle);
  let anchor = [0, 0];
  if (placement.height || (placement.align && placement.align !== 'origin')) {
    const [min, max] = shapesBox(shapes);
    if (placement.height) {
      if (!(max[1] > min[1])) throw new Error('This drawing has no height to scale. Leave Height blank to keep its file scale.');
      scale = placement.height / (max[1] - min[1]);
    }
    if (placement.align === 'centre') anchor = min.map((v, i) => (v + max[i]) / 2);
    else if (placement.align === 'lower-left') anchor = min;
  }
  const texts = [], points = [];
  const taken = takenNames(model);
  let n = 0;
  const fresh = prefix => { let name; do { n += 1; name = `${prefix}${n}`; } while (taken.has(name)); taken.add(name); return name; };
  const point = p => {
    const u = (p[0] - anchor[0]) * scale, v = (p[1] - anchor[1]) * scale;
    const at = [cos * u - sin * v + offset[0], sin * u + cos * v + offset[1]];
    const found = points.find(row => dist(row.at, at) <= (placement.tolerance ?? 1e-7));
    if (found) return found.name;
    const name = fresh('ip'); points.push({ at, name }); texts.push(`point ${name} ${at.map(value => placement.fixed ? mtLength(value, 9) : mm(value)).join(' ')}${placement.fixed ? ' fixed' : ''}`); return name;      // fixed: exact, or an arc's ends are not at one distance from its centre
  };
  for (const shape of shapes) {
    if (shape.kind === 'line' && dist(shape.a, shape.b) > 1e-12) {
      const name = fresh('il'), a = point(shape.a), b = point(shape.b);
      if (a !== b) texts.push(`line ${name} ${a} ${b}`);
    }
    else if (shape.kind === 'circle' && shape.r > 0) texts.push(`circle ${fresh('ic')} ${point(shape.c)} ${mm(shape.r * scale)}`);
    else if (shape.kind === 'arc' && shape.r > 0) {
      const a = [shape.c[0] + shape.r * Math.cos(shape.from), shape.c[1] + shape.r * Math.sin(shape.from)], b = [shape.c[0] + shape.r * Math.cos(shape.to), shape.c[1] + shape.r * Math.sin(shape.to)];
      const from = point(a), to = point(b);
      texts.push(from === to ? `circle ${fresh('ic')} ${point(shape.c)} ${mm(shape.r * scale)}` : `arc ${fresh('ik')} ${point(shape.c)} ${from} ${to}`);      // a whole turn drawn as an arc
    } else if (shape.kind === 'ellipse' && Math.hypot(...shape.q) > 0) {
      const lean = num(deg(Math.atan2(shape.p[1], shape.p[0]) + angle)), axes = `${mm(Math.hypot(...shape.p) * scale)} ${mm(Math.hypot(...shape.q) * scale)} ${lean}`, c = point(shape.c);
      if (shape.from === undefined) texts.push(`ellipse ${fresh('ie')} ${c} ${axes}`);
      else {      // a part of one has ends of its own: the points the next shapes share are put on them
        const sweep = sweepOf(shape), name = fresh('ie'), start = deg(Math.atan2(Math.sin(shape.from), Math.cos(shape.from))), end = deg(sweep) + start, ends = shapeOutline(shape, 1);
        texts.push(`earc ${name} ${c} ${axes} ${num(start)} ${num(end)}`, `coincident ${point(ends[0])} ${name}.p0`, `coincident ${point(ends[1])} ${name}.p${Math.max(1, Math.ceil(sweep / (Math.PI / 2) - 1e-9))}`);
      }
    } else if ((shape.kind === 'spline' || shape.kind === 'bspline') && shape.points.length >= 2) {
      const names = shape.points.map(point).filter((name, i, all) => i === 0 || name !== all[i - 1]);
      if (names.length >= 2) texts.push(shape.kind === 'spline' ? `spline ${fresh('is')} ${names.join(' ')}` : `bspline ${fresh('ib')} degree ${shape.degree || 3} ${names.join(' ')}`);
    }
  }
  return texts;
}
// A Selig or Lednicer aerofoil coordinate file (x y per line, chord 1) as a closed spline through fixed points, chord `chord` from `at`.
export function aerofoilStatements(model, text, chord = 0.1, at = [0, 0]) {
  const rows = String(text).split(/\r?\n/).map(line => line.trim().split(/[\s,]+/).map(Number)).filter(row => row.length >= 2 && row.every(Number.isFinite) && Math.abs(row[0]) <= 1.5 && Math.abs(row[1]) <= 1.5);
  if (rows.length < 5) return [];
  let spots = rows.map(([x, y]) => [x, y]);
  const lednicer = spots.length > 2 && spots[0][0] > 1.5;
  if (lednicer) spots = spots.slice(1);
  if (spots[0][0] < 0.5) {       // Lednicer: upper surface LE to TE, then lower LE to TE
    const split = spots.findIndex((p, i) => i > 0 && p[0] < spots[i - 1][0]);
    if (split > 0) spots = [...spots.slice(0, split).reverse(), ...spots.slice(split + 1)];
  }
  const shapes = [{ kind: 'spline', points: spots.map(p => [p[0] * chord / 0.001, p[1] * chord / 0.001]) }];
  return shapesToStatements(model, shapes, 0.001, at);
}
// A picture laid under the drawing to trace (Canvas): `canvas NAME "data:..." U V W H opacity O`.
export function canvasStatement(model, dataUrl, at, size, opacity = 0.5) {
  return `canvas ${freshName(model, 'img')} "${dataUrl}" ${num(at[0])} ${num(at[1])} ${num(size[0])} ${num(size[1])} opacity ${opacity}`;
}
// A canvas statement's values: { name, image, u, v, w, h, opacity, angle } (null for anything else).
export function canvasFields(model, name) {
  const item = model.items.find(row => row.t === 'raw' && row.text.split(/\s+/)[0] === 'canvas' && row.text.split(/\s+/)[1] === name);
  if (!item) return null;
  const image = /"([^"]*)"/.exec(item.text)?.[1] || '', rest = item.text.replace(/"[^"]*"/, '').trim().split(/\s+/).slice(2);
  const [u, v, w, h] = rest.slice(0, 4).map(Number), word = key => { const i = rest.indexOf(key); return i >= 0 ? Number(rest[i + 1]) : null; };
  return { name, image, u, v, w, h, opacity: word('opacity') ?? 0.5, angle: word('angle') ?? 0 };
}
// Calibrate a canvas (P15): two points picked on the picture are `distance` apart in truth: the picture is scaled about the first.
export function calibrateCanvas(model, name, first, second, distance) {
  const row = canvasFields(model, name), seen = dist(first, second);
  if (!row) return { error: 'There is no canvas to calibrate.' };
  if (!(seen > 1e-9) || !(distance > 0)) return { error: 'Pick two different points on the picture and give the true distance between them.' };
  const k = distance / seen;
  return editCanvas(model, name, { ...row, u: first[0] + (row.u - first[0]) * k, v: first[1] + (row.v - first[1]) * k, w: row.w * k, h: row.h * k });
}
// Straighten a canvas (P15): two points picked on the picture should be level: it is turned about the first until they are.
// (The picture turns counter-clockwise by `angle` about its lower left corner u, v.)
export function straightenCanvas(model, name, first, second, upright = false) {
  const row = canvasFields(model, name);
  if (!row) return { error: 'There is no canvas to straighten.' };
  if (!(dist(first, second) > 1e-9)) return { error: 'Pick two different points on the picture.' };
  let turn = Math.atan2(second[1] - first[1], second[0] - first[0]);
  if (upright) turn -= Math.PI / 2;
  turn = Math.atan2(Math.sin(turn), Math.cos(turn));
  if (!upright && Math.abs(turn) > Math.PI / 2) turn -= Math.sign(turn) * Math.PI;        // level either way round: the smaller turn
  const c = Math.cos(-turn), sn = Math.sin(-turn), x = row.u - first[0], y = row.v - first[1];
  return editCanvas(model, name, { ...row, u: first[0] + x * c - y * sn, v: first[1] + x * sn + y * c, angle: Number((row.angle - turn * 180 / Math.PI).toFixed(6)) });
}
// The canvas statement at item `index` with new values (Edit Canvas).
export function editCanvas(model, name, fields) {
  return { ...model, items: model.items.map(item => {
    if (item.t !== 'raw' || item.text.split(/\s+/)[0] !== 'canvas' || item.text.split(/\s+/)[1] !== name) return item;
    const image = /"([^"]*)"/.exec(item.text)?.[1] || '';
    return { t: 'raw', text: `canvas ${name} "${image}" ${num(fields.u)} ${num(fields.v)} ${num(fields.w)} ${num(fields.h)} opacity ${Number(fields.opacity)} angle ${Number(fields.angle || 0)}` };
  }) };
}

// ---------------------------------------------------------------- P15: spline handles and points, scale on the first dimension
const splineItem = (model, name) => model.items.find(item => item.t === 'spline' && item.name === name);
// The spline a point is a fit point of (the first one), or null.
export const splineOfPoint = (model, point) => model.items.find(item => item.t === 'spline' && item.points.includes(point)) || null;
// A tangent handle at a fit point: the curve leaves it at `degrees` from the first axis; null (or '') takes the handle away (reset).
// `pull` (audit SK-069): how hard the handle pulls, 1 the plain pull (left out of the statement), above 1 a fuller curve there.
// handlePull sets only the pull of handles already there (Handle size gives the angle and the length too: sketchHandles.js).
export function setSplineHandle(model, name, point, degrees, pull = 1) {
  const edge = splineItem(model, name);
  if (!edge || !edge.points.includes(point)) return { error: 'Pick a fit point of a spline.' };
  const reset = degrees === null || degrees === undefined || String(degrees).trim() === '';
  if (!reset && !/^@\d+$/.test(String(degrees)) && !Number.isFinite(Number(degrees))) return { error: 'Type the direction in degrees, or leave it empty to take the handle away.' };
  // an angle that is a size (@i) and a length instead of a pull (#i, 12mm) stay as they are written (DM-020, sketchHandles.js)
  const turn = /^@\d+$/.test(String(degrees)) ? String(degrees) : null, long = /^(#\d+(\*[\d.]+)?|[\d.]+[a-z]+)$/i.test(String(pull ?? ''));
  const weight = long ? String(pull) : String(pull ?? '').trim() === '' ? 1 : Number(pull);
  if (!reset && !long && !(weight > 0 && Number.isFinite(weight))) return { error: 'The pull is a number above 0: 1 is the plain pull, 2 twice as hard.' };
  const handles = (edge.handles || []).filter(([p]) => p !== point);
  if (!reset) handles.push([point, turn ?? num(Number(degrees)), ...(weight === 1 ? [] : [long ? weight : num(weight)])]);
  const next = { ...edge, handles };
  if (!handles.length) delete next.handles;
  return { ...model, items: model.items.map(item => item === edge ? next : item) };
}
export function handlePull(model, point, pull) {
  const spline = splineOfPoint(model, point), had = (spline?.handles || []).find(([q]) => q === point);
  if (!had) return { error: `${point} has no tangent handle: give it one with Spline handle first.` };
  return setSplineHandle(model, spline.name, point, had[1], pull);
}
// A spline run the other way round (audit SK-069): the fit points in reverse order, each handle turned half a turn so the curve keeps its
// shape. A handle typed as a list angle (@i) or an expression cannot be turned here: the spline is left as it is and says why.
export function reverseSpline(model, name) {
  const edge = splineItem(model, name);
  if (!edge) return { error: 'Click a spline (Reverse works on fit-point splines).' };
  const turned = (edge.handles || []).map(([p, d, ...rest]) => Number.isFinite(Number(d)) ? [p, num(((Number(d) + 180) % 360 + 540) % 360 - 180), ...rest] : null);
  if (turned.includes(null)) return { error: 'A handle of this spline is not a plain number of degrees: type it in degrees first, then reverse.' };
  const ends = [edge.points[0], edge.points.at(-1)], closed = ends[0] === ends[1];      // a length is read on the run after its point, which is another run once turned round
  if ((edge.handles || []).some(([p, , pull]) => pull !== undefined && !Number.isFinite(Number(pull)) && (closed || !ends.includes(p)))) return { error: 'A handle between the ends has a length. Give it a plain pull first, then reverse.' };
  const next = { ...edge, points: [...edge.points].reverse(), ...(turned.length ? { handles: turned } : {}) };
  return { ...model, items: model.items.map(item => item === edge ? next : item) };
}
// Add a fit point to a spline where it is clicked (`at`, on its drawn outline `samples`): the new point goes between the fit points either side.
export function insertSplinePoint(model, name, at, samples) {
  const edge = splineItem(model, name);
  if (!edge || !samples || samples.length < 2) return { error: 'Click on a spline.' };
  const along = p => {      // how far along the outline the nearest spot to p is, and that spot
    let best = { d: Infinity, s: 0, q: p }, run = 0;
    for (let i = 1; i < samples.length; i++) {
      const a = samples[i - 1], b = samples[i], du = b[0] - a[0], dv = b[1] - a[1], l2 = du * du + dv * dv, l = Math.sqrt(l2);
      const t = l2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * du + (p[1] - a[1]) * dv) / l2)) : 0, q = [a[0] + t * du, a[1] + t * dv], d = dist(p, q);
      if (d < best.d) best = { d, s: run + t * l, q };
      run += l;
    }
    return best;
  };
  const here = along(at), stations = edge.points.map(point => along(spot(model, point) || [0, 0]).s);
  const closed = edge.points[0] === edge.points[edge.points.length - 1];
  if (closed) stations[stations.length - 1] = Infinity;
  const index = stations.findIndex(s => s > here.s + 1e-9);
  if (index <= 0) return { error: 'Click between two fit points of the spline.' };
  const [m, made] = addPoint(model, here.q[0], here.q[1]);
  const points = [...edge.points.slice(0, index), made, ...edge.points.slice(index)];
  return { ...m, items: m.items.map(item => item.t === 'spline' && item.name === name ? { ...item, points } : item) };
}
// Take a fit point out of a spline (it keeps at least two; a closed one at least three): the point goes too if nothing else uses it.
export function removeSplinePoint(model, name, point) {
  const edge = splineItem(model, name);
  if (!edge || !edge.points.includes(point)) return { error: 'Select a fit point of a spline.' };
  const closed = edge.points[0] === edge.points[edge.points.length - 1];
  let points = edge.points.filter(p => p !== point);
  if (closed && point === edge.points[0]) points = [...points, points[0]];
  if (points.length < (closed ? 4 : 2)) return { error: 'A spline needs at least two fit points (a closed one three).' };
  const handles = (edge.handles || []).filter(([p]) => p !== point);
  const next = { ...edge, points, ...(handles.length ? { handles } : {}) };
  if (!handles.length) delete next.handles;
  let m = { ...model, items: model.items.map(item => item === edge ? next : item) };
  const used = m.items.some(item => item.t !== 'point' && JSON.stringify(item).includes(`"${point}"`));
  if (!used) m = { ...m, items: m.items.filter(item => !(item.t === 'point' && item.name === point)) };
  return m;
}
// Scale on the first dimension (P15): when the sketch had no dimension yet, the whole drawing is scaled so that the one just added already
// holds (its value `value`, metres): the shape keeps its proportions instead of only the dimensioned part moving.
// before: the sketch before the dimension, after: with it. Only lengths (distance, dx, dy, radius, diameter) scale; anything else is left.
// Audit SK-009 (2026-12-08): it scales about the dimensioned entity (the middle of the measured points, the centre of the circle), so what
// the user just clicked stays under the pointer; scaling about the origin sent the drawing away and the next click missed. A drawing held
// to the origin, a fixed point or an origin axis scales about that hold instead, or the solver would pull it back and bend the shape.
const mentions = (item, name) => item.t !== 'point' && Object.values(item).some(value => value === name || (Array.isArray(value) && value.includes(name)));
export function scalePivot(model, row) {
  const p = name => spot(model, name);
  let pivot = null;
  if (['distance', 'dx', 'dy'].includes(row.kind) && p(row.a) && p(row.b)) pivot = [(p(row.a)[0] + p(row.b)[0]) / 2, (p(row.a)[1] + p(row.b)[1]) / 2];
  else if (row.edge) { const edge = edgeItem(model, row.edge); pivot = edge?.c && p(edge.c) ? p(edge.c) : null; }
  if (!pivot) return [0, 0];
  if (model.items.some(item => mentions(item, ORIGIN))) return [0, 0];
  const fixed = model.items.find(item => item.t === 'fix' && p(item.a));
  if (fixed) return p(fixed.a);
  if (model.items.some(item => mentions(item, 'H'))) pivot = [pivot[0], 0];      // on the horizontal axis: keep v = 0 where it is
  if (model.items.some(item => mentions(item, 'V'))) pivot = [0, pivot[1]];
  return pivot;
}
export function scaleToFirstDimension(before, after, value) {
  if (before.items.some(item => item.t === 'dim' && !item.driven)) return after;
  // edges taken from the model have their true size: scaling moved a projected 120 mm plate to 160 mm and saved it so (hand trial 2026-12-13)
  if (before.items.filter(item => item.t === 'point' && item.fixed).length > 1 || before.items.some(item => item.t === 'fixcurve' || /^ref\d+\./.test(item.name || ''))) return after;
  // a drawing brought in (DXF) and a sketch opened again have their true size too, and shapes written with lengths of their own (text, a slot) would not scale with the points
  if (before.trueSize || before.items.some(item => item.t === 'raw' && !/^\s*(region|canvas)\b/.test(item.text) && /(?:^|\s)[-+]?[\d.]+(?:mm|cm|m|in|ft)\b/.test(item.text))) return after;
  const added = after.items.filter(item => item.t === 'dim' && !item.driven);
  if (added.length !== 1 || !(value > 0)) return after;
  const row = added[0], p = name => spot(after, name);
  let now = null;
  if (['distance', 'dx', 'dy'].includes(row.kind) && p(row.a) && p(row.b)) {
    const a = p(row.a), b = p(row.b);
    now = row.kind === 'distance' ? (row.arcs ? conditionedDistance(after, row.a, row.b, row.arcs) : dist(a, b)) : Math.abs(row.kind === 'dx' ? b[0] - a[0] : b[1] - a[1]);      // to a circle's side: the rim distance it holds (SK-010)
  } else if (['radius', 'diameter'].includes(row.kind)) {
    const edge = edgeItem(after, row.edge);
    const r = edge?.t === 'circle' ? edge.r : edge?.t === 'arc' && p(edge.c) && p(edge.a) ? dist(p(edge.c), p(edge.a)) : null;
    if (r) now = row.kind === 'diameter' ? 2 * r : r;
  }
  if (!(now > 1e-12)) return after;
  const k = value / now;
  if (Math.abs(k - 1) < 1e-9) return after;      // already the right size: nothing scaled (and no note)
  const [pu, pv] = scalePivot(after, row);
  return { ...after, items: after.items.map(item => {
    if (item.t === 'point') return { ...item, u: pu + (item.u - pu) * k, v: pv + (item.v - pv) * k };
    if (item.t === 'circle') return { ...item, r: item.r * k };
    if (item.t === 'ellipse') return { ...item, rx: item.rx * k, ry: item.ry * k };
    return item;
  }) };
}
