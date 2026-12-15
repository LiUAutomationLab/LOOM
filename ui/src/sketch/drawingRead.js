// DXF and SVG drawings as plain shapes for the sketch (gap audit SK-119, SK-120): lines, circles, arcs, ellipses and their parts, polylines,
// splines and blocks, each with its layer; and what is left out, by kind. Pure text in, plain data out, so ui/test-drawing-read.mjs reads it.
// Shapes, in the file's own unit: { kind: 'line', a, b } | { kind: 'circle', c, r } | { kind: 'arc', c, r, from, to } (radians, counter-clockwise)
// | { kind: 'ellipse', c, p, q, from, to } (the place at t is c + p cos t + q sin t, p the long half-axis, q square to it and to its left; from and to
// absent for a full one) | { kind: 'spline', points } (through them) | { kind: 'bspline', points, degree } (control points).
const TURN = 2 * Math.PI, MOST = 20000;
const dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

// ---------------------------------------------------------------- a flat transform [a, b, c, d, e, f]: x' = a x + c y + e, y' = b x + d y + f
const SAME = [1, 0, 0, 1, 0, 0];
const times = (m, n) => [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3], m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]];
const place = (m, p) => [m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]];
const along = (m, p) => [m[0] * p[0] + m[2] * p[1], m[1] * p[0] + m[3] * p[1]];
const shift = (x, y) => [1, 0, 0, 1, x, y], stretch = (x, y) => [x, 0, 0, y, 0, 0], turnBy = angle => [Math.cos(angle), Math.sin(angle), -Math.sin(angle), Math.cos(angle), 0, 0];

// The ellipse c + p cos t + q sin t for any two directions p and q, on its own axes; a round one is a circle or an arc.
function ellipseOf(c, p, q, from = null, to = null) {
  const t0 = Math.atan2(2 * (p[0] * q[0] + p[1] * q[1]), p[0] ** 2 + p[1] ** 2 - q[0] ** 2 - q[1] ** 2) / 2, cos = Math.cos(t0), sin = Math.sin(t0);
  const major = [p[0] * cos + q[0] * sin, p[1] * cos + q[1] * sin], minor = [q[0] * cos - p[0] * sin, q[1] * cos - p[1] * sin];
  const a = Math.hypot(...major), b = Math.hypot(...minor), left = major[0] * minor[1] - major[1] * minor[0] >= 0;
  let start = from === null ? null : from - t0, end = to === null ? null : to - t0;
  if (!left && start !== null) [start, end] = [-end, -start];      // drawn the other way round: the same part, counter-clockwise
  if (Math.abs(a - b) <= 1e-9 * Math.max(a, b)) {
    if (start === null) return { kind: 'circle', c, r: a };
    const lean = Math.atan2(major[1], major[0]);
    return { kind: 'arc', c, r: a, from: lean + start, to: lean + end };
  }
  const across = left ? minor : [-minor[0], -minor[1]];
  return { kind: 'ellipse', c, p: major, q: across, ...(start === null ? {} : { from: start, to: end }) };
}
function moved(shape, m) {
  if (m === SAME) return shape;
  if (shape.kind === 'line') return { ...shape, a: place(m, shape.a), b: place(m, shape.b) };
  if (shape.points) return { ...shape, points: shape.points.map(p => place(m, p)) };
  const p = shape.p || [shape.r, 0], q = shape.q || [0, shape.r];
  return { ...ellipseOf(place(m, shape.c), along(m, p), along(m, q), shape.from ?? null, shape.to ?? null), ...(shape.layer === undefined ? {} : { layer: shape.layer }) };
}
// Places along a shape, for the preview and its size.
export function shapeOutline(shape, steps = 48) {
  if (shape.kind === 'line') return [shape.a, shape.b];
  if (shape.kind === 'spline') return shape.points;
  if (shape.kind === 'bspline') {
    const degree = Math.min(shape.degree || 3, shape.points.length - 1), knots = evenKnots(shape.points.length, degree);
    return Array.from({ length: steps + 1 }, (_, i) => splineAt(shape.points, knots, degree, i / steps * knots[knots.length - 1]));
  }
  const p = shape.p || [shape.r, 0], q = shape.q || [0, shape.r], from = shape.from ?? 0, sweep = shape.from === undefined ? TURN : sweepOf(shape);
  return Array.from({ length: steps + 1 }, (_, i) => { const t = from + sweep * i / steps; return [shape.c[0] + p[0] * Math.cos(t) + q[0] * Math.sin(t), shape.c[1] + p[1] * Math.cos(t) + q[1] * Math.sin(t)]; });
}
export const sweepOf = shape => { const sweep = ((shape.to - shape.from) % TURN + TURN) % TURN; return sweep < 1e-9 ? TURN : sweep; };
// The lowest and highest u and v the shapes reach: [min, max].
export function shapesBox(shapes) {
  const min = [Infinity, Infinity], max = [-Infinity, -Infinity];
  const take = p => { for (const i of [0, 1]) { min[i] = Math.min(min[i], p[i]); max[i] = Math.max(max[i], p[i]); } };
  for (const shape of shapes) {
    if (!shape.c) { (shape.kind === 'bspline' ? shapeOutline(shape, 200) : shape.points || [shape.a, shape.b]).forEach(take); continue; }
    const p = shape.p || [shape.r, 0], q = shape.q || [0, shape.r], at = t => [shape.c[0] + p[0] * Math.cos(t) + q[0] * Math.sin(t), shape.c[1] + p[1] * Math.cos(t) + q[1] * Math.sin(t)];
    const part = shape.from !== undefined, sweep = part ? sweepOf(shape) : TURN;
    if (part) { take(at(shape.from)); take(at(shape.from + sweep)); }
    for (const i of [0, 1]) for (const t of [Math.atan2(q[i], p[i]), Math.atan2(q[i], p[i]) + Math.PI]) if (!part || ((t - shape.from) % TURN + TURN) % TURN <= sweep) take(at(t));
  }
  return [min, max];
}

// ---------------------------------------------------------------- splines
const evenKnots = (count, degree) => [...Array(degree).fill(0), ...Array.from({ length: count - degree + 1 }, (_, i) => i), ...Array(degree).fill(count - degree)];
// The blossom of a spline in the span that starts at knot `k`: one value for each of `at` (all the same: the place on the curve).
function blossom(points, knots, degree, k, at) {
  let row = Array.from({ length: degree + 1 }, (_, i) => points[k - degree + i]);
  for (let r = 1; r <= degree; r++) row = row.slice(1).map((p, i) => {
    const j = k - degree + r + i, low = knots[j], high = knots[j + degree + 1 - r], w = high > low ? (at[r - 1] - low) / (high - low) : 0;
    return p.map((value, n) => row[i][n] * (1 - w) + value * w);
  });
  return row[0];
}
const spansOf = (knots, degree, count) => { const out = []; for (let k = degree; k < count; k++) if (knots[k + 1] > knots[k] + 1e-12) out.push(k); return out; };
function splineAt(points, knots, degree, t) {
  const spans = spansOf(knots, degree, points.length), k = spans.findLast(index => knots[index] <= t) ?? spans[0];
  return blossom(points, knots, degree, k, Array(degree).fill(t));
}
// A DXF spline as the sketch can hold it without changing its shape: one control-point curve when its knots are even, else one for each span;
// one with weights goes through places on it.
function splineShapes(points, knots, degree, weights) {
  const count = points.length;
  if (count < 2) return null;
  if (count <= degree || knots.length !== count + degree + 1) return weights?.some(w => Math.abs(w - weights[0]) > 1e-9) ? null : [{ kind: 'bspline', points, degree }];
  if (weights?.length === count && weights.some(w => Math.abs(w - weights[0]) > 1e-9)) {
    const four = points.map((p, i) => [p[0] * weights[i], p[1] * weights[i], weights[i]]), out = [];
    for (const k of spansOf(knots, degree, count)) for (let i = out.length ? 1 : 0; i <= 8; i++) {
      const [x, y, w] = blossom(four, knots, degree, k, Array(degree).fill(knots[k] + (knots[k + 1] - knots[k]) * i / 8));
      out.push([x / w, y / w]);
    }
    return [{ kind: 'spline', points: out }];
  }
  const size = (knots[count] - knots[degree]) / (count - degree), even = evenKnots(count, degree);
  if (size > 0 && knots.every((knot, i) => Math.abs((knot - knots[degree]) / size - even[i]) < 1e-6)) return [{ kind: 'bspline', points, degree }];
  return spansOf(knots, degree, count).map(k => ({ kind: 'bspline', degree,
    points: Array.from({ length: degree + 1 }, (_, i) => blossom(points, knots, degree, k, Array.from({ length: degree }, (__, n) => n < degree - i ? knots[k] : knots[k + 1]))) }));
}

// ---------------------------------------------------------------- DXF
export const DXF_UNITS = { 1: 'in', 2: 'ft', 4: 'mm', 5: 'cm', 6: 'm' };
export const DXF_METRES = { in: 0.0254, ft: 0.3048, mm: 0.001, cm: 0.01, m: 1 };
const WORDS = { TEXT: 'text', MTEXT: 'text', ATTRIB: 'text', ATTDEF: null, HATCH: 'hatch', DIMENSION: 'dimension', POINT: 'point', LEADER: 'leader', MULTILEADER: 'leader', INSERT: 'missing block', SOLID: 'filled shape', IMAGE: 'picture', VIEWPORT: null };
// What was left out, in words: [['text', 3], ['hatch', 1]].
export function leftOutWords(skipped) {
  const out = {};
  for (const [type, count] of Object.entries(skipped)) { const word = type in WORDS ? WORDS[type] : type.toLowerCase(); if (word) out[word] = (out[word] || 0) + count; }
  return Object.entries(out);
}
const entityAt = (g, code) => Number((g[code] || [])[0]);
const entityAll = (g, code) => (g[code] || []).map(Number);

// Everything in a DXF: { unit: 'in' | ... | null when the file does not say, shapes, layers: [{ name, count, shown }], skipped: [{ type, layer }] }.
export function readDxf(text) {
  const rows = String(text).split(/\r?\n/), pairs = [];
  if (/^AutoCAD Binary DXF/.test(rows[0])) throw new Error('This is a binary DXF. Save it as a text (ASCII) DXF and try again.');
  for (let i = 0; i + 1 < rows.length; i += 2) pairs.push([rows[i].trim(), rows[i + 1].trim()]);
  const entities = [], blocks = new Map(), hidden = new Set();
  let section = '', block = null, current = null;
  for (let i = 0; i < pairs.length; i++) {
    const [code, value] = pairs[i];
    if (code === '0') {
      current = null;
      if (value === 'SECTION') { section = pairs[i + 1]?.[0] === '2' ? pairs[i + 1][1] : ''; continue; }
      if (value === 'ENDSEC') { section = ''; block = null; continue; }
      if (section === 'BLOCKS' && value === 'ENDBLK') { block = null; continue; }
      if (!['ENTITIES', 'BLOCKS', 'TABLES'].includes(section)) continue;
      current = { type: value, groups: {}, order: [] };
      if (section === 'TABLES') { if (value !== 'LAYER') current = null; else current.table = true; }
      else if (section === 'BLOCKS' && value === 'BLOCK') { block = { head: current, entities: [] }; }
      else (section === 'ENTITIES' ? entities : block?.entities || []).push(current);
      continue;
    }
    if (!current) continue;
    (current.groups[code] = current.groups[code] || []).push(value);
    current.order.push([code, value]);
    if (current.table && (code === '62' && Number(value) < 0 || code === '70' && Number(value) & 1)) current.off = true;
    if (current.table && current.off) hidden.add((current.groups[2] || [])[0]);
    if (block && current === block.head && code === '2') blocks.set(value, block);
  }
  const unit = DXF_UNITS[/\$INSUNITS\s*\r?\n\s*70\s*\r?\n\s*(\d+)/.exec(String(text))?.[1]] || null, shapes = [], skipped = [];
  collect(entities, SAME, null, [], { blocks, shapes, skipped });
  const layers = new Map();
  for (const row of [...shapes, ...skipped]) layers.set(row.layer, (layers.get(row.layer) || 0) + (row.kind ? 1 : 0));
  return { unit, shapes, skipped, layers: [...layers].map(([name, count]) => ({ name, count, shown: !hidden.has(name) })).sort((a, b) => a.name.localeCompare(b.name)) };
}
function collect(entities, matrix, parent, path, found) {
  for (let index = 0; index < entities.length; index++) {
    const { type, groups: g, order } = entities[index], own = (g[8] || ['0'])[0], layer = own === '0' && parent ? parent : own;
    if (type === 'VERTEX' || type === 'SEQEND' || type === 'ATTDEF') continue;
    const leave = () => found.skipped.push({ type, layer });
    if (entityAt(g, 67) === 1) { leave(); continue; }       // on the paper sheet, not in the model
    const up = g[230] ? [entityAt(g, 210) || 0, entityAt(g, 220) || 0, entityAt(g, 230)] : [0, 0, 1];
    const flat = Math.hypot(up[0], up[1]) < 1e-6, back = flat && up[2] < 0;
    if (!flat && type !== 'LINE' && type !== 'SPLINE') { leave(); continue; }
    // circles, arcs, polylines and blocks are written in axes of their own: seen from behind, x runs the other way
    const m = back && ['CIRCLE', 'ARC', 'LWPOLYLINE', 'POLYLINE', 'INSERT'].includes(type) ? times(matrix, stretch(-1, 1)) : matrix;
    const at = (x, y) => [entityAt(g, x) || 0, entityAt(g, y) || 0];
    let made = null;
    if (type === 'LINE') made = [{ kind: 'line', a: at(10, 20), b: at(11, 21) }];
    else if (type === 'CIRCLE') made = [{ kind: 'circle', c: at(10, 20), r: entityAt(g, 40) }];
    else if (type === 'ARC') made = [{ kind: 'arc', c: at(10, 20), r: entityAt(g, 40), from: entityAt(g, 50) * Math.PI / 180, to: entityAt(g, 51) * Math.PI / 180 }];
    else if (type === 'ELLIPSE') {
      const p = at(11, 21), ratio = entityAt(g, 40), side = back ? -1 : 1, from = entityAt(g, 41) || 0, to = g[42] ? entityAt(g, 42) : TURN;
      const full = Math.abs(Math.abs(to - from) - TURN) < 1e-6;
      made = [ellipseOf(at(10, 20), p, [-p[1] * ratio * side, p[0] * ratio * side], full ? null : from, full ? null : to)];
    } else if (type === 'LWPOLYLINE') {
      const corners = [];
      for (const [code, value] of order) {
        if (code === '10') corners.push({ p: [Number(value), 0], bulge: 0 });
        else if (corners.length && code === '20') corners.at(-1).p[1] = Number(value);
        else if (corners.length && code === '42') corners.at(-1).bulge = Number(value);
      }
      made = polyline(corners, entityAt(g, 70) & 1);
    } else if (type === 'POLYLINE') {
      const corners = [], flags = entityAt(g, 70) || 0;
      for (let next = index + 1; next < entities.length && entities[next].type === 'VERTEX'; next++) {
        const v = entities[next].groups;
        if (!((entityAt(v, 70) || 0) & 16)) corners.push({ p: [entityAt(v, 10) || 0, entityAt(v, 20) || 0], bulge: entityAt(v, 42) || 0 });
      }
      made = flags & (16 | 64) ? null : polyline(corners, flags & 1);
    } else if (type === 'SPLINE') {
      const control = entityAll(g, 10).map((x, i) => [x, entityAll(g, 20)[i]]), fit = entityAll(g, 11).map((x, i) => [x, entityAll(g, 21)[i]]);
      made = control.length >= 2 ? splineShapes(control, entityAll(g, 40), entityAt(g, 71) || 3, entityAll(g, 41)) : fit.length >= 2 ? [{ kind: 'spline', points: fit }] : null;
    } else if (type === 'INSERT') {
      const name = (g[2] || [''])[0], block = found.blocks.get(name);
      if (!block || path.includes(name)) { leave(); continue; }
      const base = [entityAt(block.head.groups, 10) || 0, entityAt(block.head.groups, 20) || 0], scale = code => g[code] ? entityAt(g, code) : 1;
      const put = times(times(shift(...at(10, 20)), turnBy((entityAt(g, 50) || 0) * Math.PI / 180)), SAME);
      for (let row = 0; row < Math.max(1, entityAt(g, 71) || 1); row++) for (let column = 0; column < Math.max(1, entityAt(g, 70) || 1); column++)
        collect(block.entities, times(m, times(times(put, shift(column * (entityAt(g, 44) || 0), row * (entityAt(g, 45) || 0))), times(stretch(scale(41), scale(42)), shift(-base[0], -base[1])))), layer, [...path, name], found);
      continue;
    }
    if (!made || made.some(shape => ![shape.a, shape.b, shape.c, shape.p, shape.q, ...(shape.points || [])].filter(Boolean).flat().concat(shape.r ?? 1, shape.from ?? 0, shape.to ?? 0).every(Number.isFinite))) { leave(); continue; }
    for (const shape of made) found.shapes.push({ ...moved(shape, m), layer });
    if (found.shapes.length > MOST) throw new Error(`This drawing holds more than ${MOST} shapes, too many for one sketch. Save only the part you need.`);
  }
}
const polyline = (corners, closed) => corners.slice(0, closed ? undefined : -1).map((corner, i) => bulgeSegment(corner.p, corners[(i + 1) % corners.length].p, corner.bulge)).filter(shape => shape.kind !== 'line' || dist(shape.a, shape.b) > 0);
// One side of a polyline: bulge is the tangent of a quarter of the turn, above 0 to the left. More than half a circle has its centre on the other side.
function bulgeSegment(a, b, bulge) {
  const chord = dist(a, b);
  if (Math.abs(bulge) < 1e-12 || chord === 0) return { kind: 'line', a, b };
  const half = 2 * Math.atan(bulge), reach = chord / (2 * Math.tan(half));
  const c = [(a[0] + b[0]) / 2 - (b[1] - a[1]) / chord * reach, (a[1] + b[1]) / 2 + (b[0] - a[0]) / chord * reach];
  const from = Math.atan2(a[1] - c[1], a[0] - c[0]), to = Math.atan2(b[1] - c[1], b[0] - c[0]), r = chord / (2 * Math.abs(Math.sin(half)));
  return bulge > 0 ? { kind: 'arc', c, r, from, to } : { kind: 'arc', c, r, from: to, to: from };
}
export const parseDxf = text => readDxf(text).shapes.map(({ layer, ...shape }) => shape);
// What a DXF says about itself, and what of it is left out, by its own type names.
export function dxfFacts(text) {
  const { unit, skipped } = readDxf(text);
  return { unit, skipped: countTypes(skipped) };
}
export const countTypes = skipped => skipped.reduce((out, { type }) => ({ ...out, [type]: (out[type] || 0) + 1 }), {});

// ---------------------------------------------------------------- SVG
const numbers = text => (String(text || '').match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi) || []).map(Number);
const PIXELS = { px: 1, '': 1, pt: 96 / 72, pc: 16, mm: 96 / 25.4, cm: 96 / 2.54, in: 96 };
function svgTransform(text) {
  let m = SAME;
  for (const [, name, inside] of String(text || '').matchAll(/(\w+)\s*\(([^)]*)\)/g)) {
    const n = numbers(inside), rad = Math.PI / 180;
    const next = name === 'matrix' && n.length === 6 ? n : name === 'translate' ? shift(n[0] || 0, n[1] || 0) : name === 'scale' ? stretch(n[0], n[1] ?? n[0])
      : name === 'rotate' ? times(times(shift(n[1] || 0, n[2] || 0), turnBy(n[0] * rad)), shift(-(n[1] || 0), -(n[2] || 0)))
      : name === 'skewX' ? [1, 0, Math.tan(n[0] * rad), 1, 0, 0] : name === 'skewY' ? [1, Math.tan(n[0] * rad), 0, 1, 0, 0] : SAME;
    m = times(m, next);
  }
  return m;
}
// Shapes and what is left out: { shapes, skipped: { text: 2 } }. Lengths in pixels of 1/96 inch. SVG y runs down: the drawing is turned over.
export function readSvg(text) {
  const shapes = [], skipped = {}, stack = [stretch(1, -1)];
  let unseen = 0;
  for (const [whole, close, name, rest] of String(text).replace(/<!--[\s\S]*?-->/g, '').matchAll(/<(\/?)([\w:]+)((?:[^>"']|"[^"]*"|'[^']*')*)>/g)) {
    const kind = name.replace(/^svg:/, ''), alone = whole.endsWith('/>'), apart = ['defs', 'clipPath', 'mask', 'symbol', 'pattern', 'marker'].includes(kind);
    if (close) { if (apart) unseen--; else if (stack.length > 1 && ['g', 'svg', 'a'].includes(kind)) stack.pop(); continue; }
    if (apart) { if (!alone) unseen++; continue; }
    if (unseen) continue;
    const attr = key => { const m = new RegExp(`\\s${key}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`, 'i').exec(rest); return m ? m[1] ?? m[2] : null; }, A = key => numbers(attr(key))[0] || 0;
    let m = times(stack.at(-1), svgTransform(attr('transform')));
    if (kind === 'svg') {
      const box = numbers(attr('viewBox')), size = key => { const value = attr(key), hit = /^\s*([\d.]+)\s*(px|pt|pc|mm|cm|in|)\s*$/.exec(value || ''); return hit ? Number(hit[1]) * PIXELS[hit[2]] : null; };
      const w = size('width'), h = size('height');
      if (box.length === 4 && box[2] > 0 && box[3] > 0) {
        const fit = w && h ? attr('preserveAspectRatio')?.trim() === 'none' ? [w / box[2], h / box[3]] : Array(2).fill(Math.min(w / box[2], h / box[3])) : Array(2).fill(w ? w / box[2] : h ? h / box[3] : 1);
        m = times(m, times(stretch(...fit), shift(-box[0], -box[1])));
      }
    }
    if (['g', 'svg', 'a'].includes(kind)) { if (!alone) stack.push(m); continue; }
    const add = (...rows) => rows.forEach(row => shapes.push(moved(row, m))), run = (p, closed) => add(...p.slice(0, closed ? undefined : -1).map((q, i) => ({ kind: 'line', a: q, b: p[(i + 1) % p.length] })));
    if (kind === 'line') add({ kind: 'line', a: [A('x1'), A('y1')], b: [A('x2'), A('y2')] });
    else if (kind === 'circle') { if (A('r') > 0) add({ kind: 'circle', c: [A('cx'), A('cy')], r: A('r') }); }
    else if (kind === 'ellipse') { if (A('rx') > 0 && A('ry') > 0) add(ellipseOf([A('cx'), A('cy')], [A('rx'), 0], [0, A('ry')])); }
    else if (kind === 'polyline' || kind === 'polygon') { const n = numbers(attr('points')), p = []; for (let i = 0; i + 1 < n.length; i += 2) p.push([n[i], n[i + 1]]); run(p, kind === 'polygon'); }
    else if (kind === 'rect') {
      const x = A('x'), y = A('y'), w = A('width'), h = A('height'), rx = Math.min(attr('rx') === null ? A('ry') : A('rx'), w / 2), ry = Math.min(attr('ry') === null ? A('rx') : A('ry'), h / 2);
      if (!(w > 0 && h > 0)) continue;
      if (!(rx > 0 && ry > 0)) { run([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], true); continue; }
      add(...svgPath(`M${x + rx} ${y}H${x + w - rx}A${rx} ${ry} 0 0 1 ${x + w} ${y + ry}V${y + h - ry}A${rx} ${ry} 0 0 1 ${x + w - rx} ${y + h}H${x + rx}A${rx} ${ry} 0 0 1 ${x} ${y + h - ry}V${y + ry}A${rx} ${ry} 0 0 1 ${x + rx} ${y}Z`));
    } else if (kind === 'path') add(...svgPath(attr('d') || ''));
    else if (['text', 'image', 'use'].includes(kind)) { const word = { text: 'text', image: 'picture', use: 'reused shape' }[kind]; skipped[word] = (skipped[word] || 0) + 1; }
  }
  return { shapes, skipped };
}
export const parseSvg = text => readSvg(text).shapes;
function svgPath(d) {
  const out = [], bezier = points => out.push({ kind: 'bspline', points, degree: points.length - 1 });
  let at = [0, 0], start = [0, 0], handle = null, last = '';
  for (const [, command, inside] of String(d).matchAll(/([MLHVCSQTAZ])([^MLHVCSQTAZ]*)/gi)) {
    const C = command.toUpperCase(), rel = command !== C, size = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7, Z: 0 }[C];
    if (C === 'Z') { if (dist(at, start) > 1e-12) out.push({ kind: 'line', a: at, b: start }); at = start; last = 'Z'; continue; }
    const n = C === 'A' ? arcNumbers(inside) : numbers(inside);
    for (let i = 0; i + size <= n.length; i += size) {
      const v = n.slice(i, i + size), p = k => [v[k] + (rel ? at[0] : 0), v[k + 1] + (rel ? at[1] : 0)], mirror = () => [2 * at[0] - handle[0], 2 * at[1] - handle[1]];
      const line = to => { out.push({ kind: 'line', a: at, b: to }); at = to; };
      let next = null;
      if (C === 'M') { if (i === 0) { at = p(0); start = at; } else line(p(0)); }
      else if (C === 'L') line(p(0));
      else if (C === 'H') line([v[0] + (rel ? at[0] : 0), at[1]]);
      else if (C === 'V') line([at[0], v[0] + (rel ? at[1] : 0)]);
      else if (C === 'C') { const to = p(4); next = p(2); bezier([at, p(0), next, to]); at = to; }
      else if (C === 'S') { const to = p(2), first = handle && 'CS'.includes(last) ? mirror() : at; next = p(0); bezier([at, first, next, to]); at = to; }
      else if (C === 'Q') { const to = p(2); next = p(0); bezier([at, next, to]); at = to; }
      else if (C === 'T') { const to = p(0); next = handle && 'QT'.includes(last) ? mirror() : at; bezier([at, next, to]); at = to; }
      else if (C === 'A') { const to = p(5); out.push(...svgArc(at, to, v)); at = to; }
      handle = next; last = C;
    }
  }
  return out;
}
// The two flags of an arc may be written without a space after them: "a5 5 0 0110 10".
function arcNumbers(text) {
  const out = [], one = /[\s,]*([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)/iy, flag = /[\s,]*([01])/y;
  for (let at = 0; at < text.length;) {
    const read = out.length % 7 === 3 || out.length % 7 === 4 ? flag : one;
    read.lastIndex = at; const hit = read.exec(text);
    if (!hit) break;
    out.push(Number(hit[1])); at = read.lastIndex;
  }
  return out;
}
// An SVG arc by its ends, as the standard works out its centre.
function svgArc(a, b, [rx, ry, lean, large, sweep]) {
  rx = Math.abs(rx); ry = Math.abs(ry);
  if (dist(a, b) < 1e-12) return [];
  if (!(rx > 0 && ry > 0)) return [{ kind: 'line', a, b }];
  const t = lean * Math.PI / 180, cos = Math.cos(t), sin = Math.sin(t), dx = (a[0] - b[0]) / 2, dy = (a[1] - b[1]) / 2, x = cos * dx + sin * dy, y = cos * dy - sin * dx;
  const over = Math.sqrt((x / rx) ** 2 + (y / ry) ** 2);
  if (over > 1) { rx *= over; ry *= over; }
  const k = (large === sweep ? -1 : 1) * Math.sqrt(Math.max(0, (rx * rx * ry * ry - rx * rx * y * y - ry * ry * x * x) / (rx * rx * y * y + ry * ry * x * x)));
  const cx = k * rx * y / ry, cy = -k * ry * x / rx, from = Math.atan2((y - cy) / ry, (x - cx) / rx), to = Math.atan2((-y - cy) / ry, (-x - cx) / rx);
  const c = [cos * cx - sin * cy + (a[0] + b[0]) / 2, sin * cx + cos * cy + (a[1] + b[1]) / 2];
  return [ellipseOf(c, [rx * cos, rx * sin], [-ry * sin, ry * cos], sweep ? from : to, sweep ? to : from)];
}
