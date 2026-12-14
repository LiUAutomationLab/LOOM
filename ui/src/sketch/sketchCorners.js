// Fillet and chamfer helpers for the sketch editor: the preview of a rounded corner, picking a corner by two of its lines, rounding several corners with one radius, and
// remembering the last value. Pure, so it is tested without a browser (ui/test-sketch-corners.mjs).
import { cornerEdges, filletCorner, pointAt, rulesOf } from './sketchModel.js';

// The arc that rounds a corner of two straight lines: `corner` and the far ends `a`, `b` of the two lines (sketch units), `radius` in the same units.
// Returns { t1, t2, centre, reach } (the two tangent points, the centre, how far from the corner the arc starts along each line) or null when there is no corner or the lines are
// too short for the radius (the arc may not start beyond the middle of a line's length: the corner point and the far end stay).
export function cornerArc(corner, a, b, radius) {
  const la = Math.hypot(a[0] - corner[0], a[1] - corner[1]), lb = Math.hypot(b[0] - corner[0], b[1] - corner[1]);
  if (la < 1e-12 || lb < 1e-12 || !(radius > 0)) return null;
  const ua = [(a[0] - corner[0]) / la, (a[1] - corner[1]) / la], ub = [(b[0] - corner[0]) / lb, (b[1] - corner[1]) / lb];
  const cross = ua[0] * ub[1] - ua[1] * ub[0], dot = Math.max(-1, Math.min(1, ua[0] * ub[0] + ua[1] * ub[1]));
  if (Math.abs(cross) < 1e-9) return null;
  const half = Math.acos(dot) / 2, reach = radius / Math.tan(half);
  if (reach >= la - 1e-9 || reach >= lb - 1e-9) return null;
  const bisector = [ua[0] + ub[0], ua[1] + ub[1]], length = Math.hypot(bisector[0], bisector[1]), away = radius / Math.sin(half);
  return { t1: [corner[0] + ua[0] * reach, corner[1] + ua[1] * reach], t2: [corner[0] + ub[0] * reach, corner[1] + ub[1] * reach],
    centre: [corner[0] + bisector[0] / length * away, corner[1] + bisector[1] / length * away], reach };
}

// The SVG path (screen px) of that arc: from t1 to t2 the short way round about the centre, radius `r` px.
export function arcPath(t1, t2, centre, r) {
  const v1 = [t1[0] - centre[0], t1[1] - centre[1]], v2 = [t2[0] - centre[0], t2[1] - centre[1]], sweep = v1[0] * v2[1] - v1[1] * v2[0] > 0 ? 1 : 0;
  return `M${Number(t1[0].toFixed(2))} ${Number(t1[1].toFixed(2))}A${Number(r.toFixed(2))} ${Number(r.toFixed(2))} 0 0 ${sweep} ${Number(t2[0].toFixed(2))} ${Number(t2[1].toFixed(2))}`;
}

// The point two edges share when exactly one end is common (their corner), or null: how a corner is picked by clicking its two lines.
export function sharedCorner(edges, first, second) {
  const one = edges.find(edge => edge.name === first), two = edges.find(edge => edge.name === second);
  if (!one || !two || one === two) return null;
  const ends = edge => [edge.a, edge.b].filter(Boolean), common = ends(one).filter(name => ends(two).includes(name));
  return common.length === 1 ? common[0] : null;
}

// Of some point names, the ones that are corners a fillet or chamfer can take (exactly two lines or arcs end there).
export const cornerPoints = (model, names) => names.filter(name => Boolean(cornerEdges(model, name)));

// Audit SK-070 (2026-12-08): the cut a chamfer would make at corner `name` of two lines, for its preview while the distances are typed:
// [[t1, t2]] in sketch units (one segment, from the cut's end on the first line to its end on the second), or [] when it does not fit.
// `d1`, `d2` in metres (d2 defaults to d1); `angle` in degrees between the first line and the cut (Distance and angle) replaces d2.
export function chamferCut(model, name, { d1, d2 = d1, angle = null } = {}) {
  const lines = cornerEdges(model, name), corner = pointAt(model, name);
  if (!lines || !corner || !lines.every(edge => edge.t === 'line') || !(d1 > 0)) return [];
  const far = edge => pointAt(model, edge.a === name ? edge.b : edge.a), [pa, pb] = lines.map(far);
  if (!pa || !pb) return [];
  const c = [corner.u, corner.v], la = Math.hypot(pa.u - c[0], pa.v - c[1]), lb = Math.hypot(pb.u - c[0], pb.v - c[1]);
  if (la < 1e-12 || lb < 1e-12) return [];
  const ua = [(pa.u - c[0]) / la, (pa.v - c[1]) / la], ub = [(pb.u - c[0]) / lb, (pb.v - c[1]) / lb];
  let second = d2;
  if (angle != null) {      // the triangle corner, t1, t2: the angle at t1 is `angle`, at the corner the lines' angle
    const corner_ = Math.acos(Math.max(-1, Math.min(1, ua[0] * ub[0] + ua[1] * ub[1]))), at1 = angle * Math.PI / 180, at2 = Math.PI - corner_ - at1;
    if (!(at1 > 0) || !(at2 > 1e-9)) return [];
    second = d1 * Math.sin(at1) / Math.sin(at2);
  }
  if (!(second > 0) || d1 >= la - 1e-12 || second >= lb - 1e-12) return [];
  return [[[c[0] + ua[0] * d1, c[1] + ua[1] * d1], [c[0] + ub[0] * second, c[1] + ub[1] * second]]];
}

// Audit SK-070 (2026-12-08): what holds a corner point beyond its two lines (dimensions to it, relations on it). A fillet or chamfer keeps the
// corner point as a virtual sharp on both lines' carriers, so these still hold (SolidWorks asks "Keep constrained corners?"; here they are
// always kept, and the editor says so). Returns how many.
export function cornerHolds(model, name) {
  const dims = model.items.filter(item => item.t === 'dim' && [item.a, item.b, item.c].includes(name)).length;
  return dims + rulesOf(model, 'p', name).filter(row => row.relation).length;
}

// Round several corners with one radius: each gets its fillet, and all of them share the one dimension, so changing that value changes every corner
// (as one radius does in SolidWorks). Returns { model, done: [names], failed: [names] }.
// Audit SK-070: `each` (SolidWorks' Dimension each fillet) keeps a dimension of its own on every fillet instead of the one they share.
export function filletCorners(model, names, radius, text, { each = false } = {}) {
  const first = model.dims.length;
  let current = model;
  const done = [], failed = [];
  for (const name of names) {
    const next = filletCorner(current, name, radius, text);
    if (next) { current = next; done.push(name); } else failed.push(name);
  }
  if (done.length > 1 && !each) {      // every fillet after the first points at the first one's dimension, and the repeated dimensions go
    const token = `#${first}`;
    current = { ...current, dims: current.dims.slice(0, first + 1), items: current.items.map(item => item.t === 'fillet' && item.value !== token && Number(String(item.value).slice(1)) >= first ? { ...item, value: token } : item) };
  }
  return { model: current, done, failed };
}

// The last value typed for a tool, kept in the browser so the next corner starts from it (`storage` is localStorage; a missing one just means nothing is kept).
export const lastValue = (storage, key, fallback) => { try { return storage?.getItem(key) || fallback; } catch { return fallback; } };
export function rememberValue(storage, key, text) {
  const clean = String(text || '').trim();
  if (!clean || clean.length > 60) return;
  try { storage?.setItem(key, clean); } catch { /* not kept */ }
}
