import { edgesOf, pointAt, pointLine } from './sketchModel.js';

// Arc conditions of a distance dimension (audit SK-010, 2026-12-08), as SolidWorks has them: an end of a distance that is the centre of a
// circle or arc can measure to its centre, or to the near side of it (min: the centre distance less the radius, a ligament) or the far side
// (max: plus the radius). Written `dim distance P Q V condition min K [max L]` (sketchModel.readSketch / writeItem); the item holds
// `arcs: [{ condition, edge }]`. The solver adds the same radii (mtstudio/kernel/sketch.py _arc_conditions).

export const ARC_CONDITIONS = [['centre', 'Centre', 'To the centre of the circle or arc'], ['min', 'Min', 'To the near side of the circle or arc: the centre distance less its radius'],
  ['max', 'Max', 'To the far side of the circle or arc: the centre distance plus its radius']];
const SIGN = { min: -1, max: 1 };

const isRound = row => row.t === 'circle' || row.t === 'arc';
// The radius of a circle or arc as drawn now (null when it cannot be read).
export function radiusOf(model, name) {
  const edge = edgesOf(model).find(row => row.name === name && isRound(row));
  if (!edge) return null;
  if (edge.t === 'circle') return edge.r;
  const c = pointAt(model, edge.c), s = pointAt(model, edge.a);
  return c && s ? Math.hypot(s.u - c.u, s.v - c.v) : null;
}
// The circles and arcs centred on a point, by name.
export const roundsAt = (model, point) => edgesOf(model).filter(row => isRound(row) && row.c === point).map(row => row.name);

// The ends of a distance between points a and b that a condition can be set on: [{ end: 'a' | 'b', point, edges, edge, condition }], one for each
// end that is the centre of a circle or arc. `arcs` names the edge an end measures to (the one picked); without one it is the first circle there.
export function conditionEnds(model, a, b, arcs = []) {
  return [['a', a], ['b', b]].flatMap(([end, point]) => {
    const edges = roundsAt(model, point);
    if (!point || !edges.length) return [];
    const held = (arcs || []).find(row => edges.includes(row.edge));
    return [{ end, point, edges, edge: held ? held.edge : edges[0], condition: held ? held.condition : 'centre' }];
  });
}
// The arcs list with the condition of the end centred on `point` set to `condition` (on `edge`, or the circle that end already names).
export function setEndCondition(model, a, b, arcs, point, condition, edge = null) {
  const end = conditionEnds(model, a, b, arcs).find(row => row.point === point);
  if (!end) return arcs || [];
  const name = edge || end.edge;
  return [...(arcs || []).filter(row => !end.edges.includes(row.edge)), { condition, edge: name }];
}
// True when some end measures to a side (not the centre): such a dimension is a straight distance.
export const hasSide = arcs => (arcs || []).some(row => SIGN[row.condition]);

// How far apart the dimension's two ends are with its conditions: the centre distance less (min) or plus (max) each radius. Metres; null when a
// point is gone.
export function gapLength(model, point, line, arcs = []) {
  const found = pointLine(model, point, line);
  return found ? (arcs || []).reduce((sum, row) => sum + (SIGN[row.condition] ? SIGN[row.condition] * (radiusOf(model, row.edge) || 0) : 0), found.distance) : null;
}
// Where a gap dimension leaves the circle: [u, v] on the rim its condition names, else the point itself.
export function gapStart(model, point, line, arcs = []) {
  const p = pointAt(model, point), found = pointLine(model, point, line), row = (arcs || []).find(item => SIGN[item.condition]);
  if (!p || !found || !row || found.distance < 1e-12) return p ? [p.u, p.v] : null;
  const part = -SIGN[row.condition] * (radiusOf(model, row.edge) || 0) / found.distance;
  return [p.u + (found.foot[0] - p.u) * part, p.v + (found.foot[1] - p.v) * part];
}
export function conditionedDistance(model, a, b, arcs = []) {
  const p = pointAt(model, a), q = pointAt(model, b);
  if (!p || !q) return null;
  let length = Math.hypot(q.u - p.u, q.v - p.v);
  for (const row of arcs || []) if (SIGN[row.condition]) length += SIGN[row.condition] * (radiusOf(model, row.edge) || 0);
  return length;
}
// Where the dimension's two ends are drawn, [[u, v], [u, v]]: on the rim of each conditioned circle, on the line through the centres (min the
// side facing the other end, max the side away from it); a centre end stays at its point. null when nothing is conditioned or a point is gone.
export function conditionedEnds(model, a, b, arcs = []) {
  if (!hasSide(arcs)) return null;
  const p = pointAt(model, a), q = pointAt(model, b);
  if (!p || !q) return null;
  const length = Math.hypot(q.u - p.u, q.v - p.v) || 1, du = (q.u - p.u) / length, dv = (q.v - p.v) / length;
  const shift = (spot, toward, point) => {
    const row = (arcs || []).find(item => SIGN[item.condition] && edgesOf(model).some(edge => edge.name === item.edge && edge.c === point));
    const r = row ? radiusOf(model, row.edge) || 0 : 0, sign = row ? -SIGN[row.condition] : 0;      // min moves toward the other end, max away
    return [spot.u + toward * sign * r * du, spot.v + toward * sign * r * dv];
  };
  return [shift(p, 1, a), shift(q, -1, b)];
}

// The condition a Shift-click on the rim of circle or arc `edge` at `spot` [u, v] asks for, measured from `other` (a point name): the near side
// (min) when the click is on the half that faces the other end, the far side (max) on the half away from it. As SolidWorks, Shift picks the rim.
export function sideCondition(model, edge, spot, other) {
  const row = edgesOf(model).find(item => item.name === edge && isRound(item)), c = row && pointAt(model, row.c), o = pointAt(model, other);
  if (!c || !o || !spot) return 'centre';
  return (spot[0] - c.u) * (o.u - c.u) + (spot[1] - c.v) * (o.v - c.v) >= 0 ? 'min' : 'max';
}

// The dimension picks that end on a circle or arc, as the target the next click places (a straight distance between the two centres, with the
// rim condition of each circle picked), or null.
// point, then a circle or arc: `rimTarget(model, point, edge, shift, world)`.
export function rimTarget(model, point, edge, shift, world) {
  const row = edgesOf(model).find(item => item.name === edge && isRound(item));
  if (!row || !point || row.c === point) return null;
  const condition = shift ? sideCondition(model, edge, world, point) : 'centre';
  return { a: point, b: row.c, arcs: [{ condition, edge }], ...(condition !== 'centre' ? { kind: 'distance' } : {}) };
}
// a circle or arc picked first (target { edge, rim? }: rim is where a Shift-click landed on it), then a point (`pointName`) or another circle or
// arc (`other`, with this click's Shift and place).
export function rimPairTarget(model, target, pick) {
  const first = edgesOf(model).find(item => item.name === target?.edge && isRound(item));
  if (!first || target.a) return null;
  const second = !pick.pointName && pick.other ? edgesOf(model).find(item => item.name === pick.other && isRound(item)) : null;
  const b = pick.pointName || second?.c;
  if (!b || b === first.c) return null;
  const arcs = [{ condition: target.rim ? sideCondition(model, first.name, target.rim, b) : 'centre', edge: first.name }];
  if (second) arcs.push({ condition: pick.shift ? sideCondition(model, second.name, pick.world, first.c) : 'centre', edge: second.name });
  return { a: first.c, b, arcs, ...(hasSide(arcs) ? { kind: 'distance' } : {}) };
}

// ---- the value box (SketchEditor's prompt): which distance it is about, and a condition picked in its header
// { a, b, arcs, index? } for a box on a distance between two points (a new one, or one there whose value is #index), else null.
export function promptPair(model, prompt) {
  if (!prompt || prompt.edge || prompt.betweenOf || prompt.pattern || prompt.fillet || prompt.doubled) return null;
  // the centre of a circle or arc to a line (DM-011): the margin from an edge to the near or far side of a hole
  if (prompt.gapOf) return { a: prompt.gapOf.point, b: null, line: prompt.gapOf.line, arcs: prompt.arcs || [] };
  if (prompt.toLine) return prompt.index === undefined ? { a: prompt.a, b: null, line: prompt.toLine, arcs: prompt.arcs || [] } : null;
  if (prompt.index !== undefined) {
    const gap = model.items.find(row => row.t === 'dim' && row.kind === 'gap' && !row.driven && row.value === `#${prompt.index}`);
    if (gap) return { a: gap.a, b: null, line: gap.b, arcs: prompt.arcs ?? gap.arcs ?? [], index: prompt.index };
    const item = prompt.kind === 'distance' && model.items.find(row => row.t === 'dim' && row.kind === 'distance' && !row.driven && row.value === `#${prompt.index}`);
    return item ? { a: item.a, b: item.b, arcs: prompt.arcs ?? item.arcs ?? [], index: prompt.index } : null;
  }
  return prompt.a && prompt.b ? { a: prompt.a, b: prompt.b, arcs: prompt.arcs || [] } : null;
}
// The box after `condition` is picked for the end centred on `point`: a new dimension becomes a straight distance and its measured value is
// measured again (unless something was typed over it); a dimension that is there keeps the value typed, so the drawing moves to it.
export function pickCondition(model, row, point, condition, shown) {
  const pair = promptPair(model, row);
  if (!pair) return row;
  const arcs = setEndCondition(model, pair.a, pair.b, pair.arcs, point, condition);
  const fresh = row.index === undefined && row.auto !== undefined && row.text === row.auto;
  if (pair.line) {      // written `dim gap P L V condition min K`, also when the line is level or upright and the plain size was a dx or dy
    const size = row.index === undefined && (fresh || row.auto === undefined) ? gapLength(model, pair.a, pair.line, arcs) : null, text = size != null ? shown(size) : row.text;
    if (row.gapOf || row.index !== undefined) return { ...row, arcs, text, ...(size != null ? { auto: text } : {}) };
    const { toLine, a, b, kind: _, ...rest } = row;
    return { ...rest, gapOf: { point: pair.a, line: pair.line }, arcs, text, ...(size != null ? { auto: text } : {}) };
  }
  const kind = row.index === undefined && hasSide(arcs) ? 'distance' : row.kind;
  const measured = fresh && kind === 'distance' ? conditionedDistance(model, pair.a, pair.b, arcs) : null;
  const text = measured != null ? shown(measured) : row.text;
  return { ...row, arcs, kind, text, ...(measured != null ? { auto: text } : {}) };
}
// The conditions chosen in the box written onto the distance dimension(s) whose value is #index; undefined (nothing chosen) changes nothing.
export function setArcConditions(model, index, arcs) {
  if (arcs === undefined) return model;
  const kept = arcs.filter(row => SIGN[row.condition]);
  return { ...model, items: model.items.map(item => {
    if (item.t !== 'dim' || !['distance', 'gap'].includes(item.kind) || item.value !== `#${index}`) return item;
    const { arcs: _old, ...rest } = item;
    return kept.length ? { ...rest, arcs: kept } : rest;
  }) };
}
