// A fillet between two shapes that do not share a plain corner (audit SK-039): a line and a circle, a line and a spline, two lines of a corner where
// three meet, or two that only cross. It is an arc of its own, tangent to both, with a radius to change. Each shape keeps the side that was clicked and
// ends where the arc touches it; a full circle or ellipse stays whole.
import { addDimension, addEdge, addMidpoint, addPoint, addRule, cutBackTo, dropLoosePoints, edgesOf, pointAt, writtenOut } from './sketchModel.js';
import { carrierCrossings } from './sketchIntersect.js';

export const ROUNDED = ['line', 'arc', 'circle', 'ellipse', 'spline'];
const sub = (p, q) => [p[0] - q[0], p[1] - q[1]], norm = d => Math.hypot(d[0], d[1]), FAR = 1e4;

// A shape as: its curves moved `r` to one side ([1, -1]), and the foot on it of a point.
function curveAt(model, edge, samples) {
  const c = edge.c && pointAt(model, edge.c);
  if (edge.t === 'line') {
    const a = pointAt(model, edge.a), b = pointAt(model, edge.b), d = [b.u - a.u, b.v - a.v], l = norm(d), way = [d[0] / l, d[1] / l], n = [-way[1], way[0]];
    if (!(l > 1e-12)) return null;
    const at = (t, off) => [a.u + t * way[0] + off * n[0], a.v + t * way[1] + off * n[1]];
    return { moved: off => [{ k: 'line', a: at(-FAR, off), b: at(FAR, off) }], foot: p => { const t = (p[0] - a.u) * way[0] + (p[1] - a.v) * way[1]; return at(t, 0); } };
  }
  if (edge.t === 'arc' || edge.t === 'circle') {
    const r = edge.t === 'circle' ? edge.r : norm([pointAt(model, edge.a).u - c.u, pointAt(model, edge.a).v - c.v]);
    return { moved: off => (Math.abs(r + off) > 1e-9 ? [{ k: 'circle', c: [c.u, c.v], r: Math.abs(r + off) }] : []), foot: p => { const d = sub(p, [c.u, c.v]), l = norm(d) || 1; return [c.u + d[0] * r / l, c.v + d[1] * r / l]; } };
  }
  const run = samples?.[edge.name];
  if (!run || run.length < 3) return null;
  const closed = norm(sub(run[0], run.at(-1))) < 1e-9, normals = run.map((_, i) => { const p = run[i ? i - 1 : closed ? run.length - 2 : 0], q = run[i < run.length - 1 ? i + 1 : closed ? 1 : i], d = sub(q, p), l = norm(d) || 1; return [-d[1] / l, d[0] / l]; });
  return {
    moved: off => run.slice(1).map((_, i) => ({ k: 'line', a: [run[i][0] + off * normals[i][0], run[i][1] + off * normals[i][1]], b: [run[i + 1][0] + off * normals[i + 1][0], run[i + 1][1] + off * normals[i + 1][1]] })),
    foot(p) {
      let best = null;
      for (let i = 1; i < run.length; i += 1) {
        const d = sub(run[i], run[i - 1]), w = sub(p, run[i - 1]), t = Math.max(0, Math.min(1, (w[0] * d[0] + w[1] * d[1]) / (d[0] * d[0] + d[1] * d[1] || 1))), spot = [run[i - 1][0] + t * d[0], run[i - 1][1] + t * d[1]], gap = norm(sub(p, spot));
        if (!best || gap < best.gap) best = { gap, spot };
      }
      return best.spot;
    } };
}
const onSegments = (one, two) => carrierCrossings(one, two).filter(spot => one.k !== 'line' || (p => p > -1e-9 && p < 1 + 1e-9)(((spot[0] - one.a[0]) * (one.b[0] - one.a[0]) + (spot[1] - one.a[1]) * (one.b[1] - one.a[1])) / ((one.b[0] - one.a[0]) ** 2 + (one.b[1] - one.a[1]) ** 2)));

// Where the arc goes: { centre, touch: [on the first, on the second] }, nearest the two clicks; null when none of that radius touches both.
export function filletPlace(model, first, second, radius, samples = null) {
  const picks = [first, second], edges = picks.map(pick => edgesOf(model).find(row => row.name === pick.name && ROUNDED.includes(row.t)));
  if (edges.some(edge => !edge) || edges[0] === edges[1]) return null;
  const curves = edges.map(edge => curveAt(model, edge, samples));
  if (curves.some(curve => !curve)) return null;
  let best = null;
  for (const one of [radius, -radius]) for (const two of [radius, -radius]) for (const a of curves[0].moved(one)) for (const b of curves[1].moved(two)) for (const centre of onSegments(a, b)) {
    const touch = curves.map(curve => curve.foot(centre));
    if (touch.some(spot => Math.abs(norm(sub(spot, centre)) - radius) > Math.max(radius * 0.01, 1e-6)) || norm(sub(...touch)) < radius * 1e-3) continue;
    const far = touch.reduce((sum, spot, i) => sum + norm(sub(spot, picks[i].world)), 0);
    if (!best || far < best.far) best = { far, centre, touch };
  }
  return best;
}

// The sketch with it, or { error }. `text`: the radius as typed.
export function filletBetween(whole, first, second, radius, text, samples = null) {
  const model = writtenOut(whole, [first.name, second.name]), place = filletPlace(model, first, second, radius, samples);
  if (!place) return { error: 'No arc of that radius touches both there. Try another radius.' };
  let m = model; const ends = [], names = [], old = [];
  for (const [i, pick] of [first, second].entries()) {
    const edge = edgesOf(m).find(row => row.name === pick.name);
    if (edge.t === 'circle' || edge.t === 'ellipse' || edge.t === 'spline' && edge.points[0] === edge.points.at(-1)) {
      let name; [m, name] = addPoint(m, ...place.touch[i]); m = addMidpoint(m, name, edge.name, 'online'); ends.push(name); names.push(edge.name); continue;
    }
    const made = cutBackTo(m, edge, pick.world, place.touch[i], samples);
    if (!made) return { error: 'The arc starts where you clicked. Click the sides that should stay, or try a smaller radius.' };
    m = made.model; ends.push(made.end); names.push(made.name); old.push(...(edge.points || [edge.a, edge.b]));
  }
  let centre, arc; [m, centre] = addPoint(m, ...place.centre);
  const [p, q] = place.touch.map(spot => sub(spot, place.centre)), cw = p[0] * q[1] - p[1] * q[0] < 0;      // the short way round
  [m, arc] = addEdge(m, 'arc', { c: centre, a: ends[0], b: ends[1], cw });
  for (const [i, name] of names.entries()) m = ['line', 'arc'].includes(edgesOf(m).find(row => row.name === name)?.t) ? addRule(m, 'tangent', [name, arc]) : addRule(m, 'tangent', [name, arc, ends[i]]);
  return { model: addDimension(dropLoosePoints(m, old), { kind: 'radius', edge: arc }, text), arc };
}
