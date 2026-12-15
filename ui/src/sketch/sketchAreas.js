// The closed areas of a drawing whose lines branch (gap audit SK-102), small gaps in an outline (SK-095) and an outline that crosses itself (SK-096).
// Pure, so ui/test-sketch-areas.mjs reads it without a browser. The solver's answer names the areas, loose ends and crossings.
import { addMidpoint, arcGeometry, isRegion, pointAt } from './sketchModel.js';
import { addStatements } from './sketchTools.js';
import { mtMillimetres } from '../format.js';

const list = names => names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;

// The middle of a line or an arc, where the pointer snaps (gap audit SK-088: only lines had one), or null.
export function middleOf(model, edge) {
  if (edge.t === 'arc') return arcGeometry(model, edge)?.mid || null;
  const a = edge.t === 'line' && pointAt(model, edge.a), b = a && pointAt(model, edge.b);
  return b ? [(a.u + b.u) / 2, (a.v + b.v) / 2] : null;
}
// Whether this click makes a point that a snap can hold on an edge.
export const holdsPoint = (tool, draft) => ['line', 'axis', 'arc', 'spline', 'rect'].includes(tool) || ['circle', 'polygon', 'ellipse'].includes(tool) && !draft || tool === 'slot' && !draft?.second;

// A double arrow through `at` along (u, v), `reach` long to each side: the way a point can still go (gap audit SK-091).
export function freeArrow([x, y], u, v, reach) {
  const head = reach * 0.3, tip = sign => [x + sign * u * reach, y + sign * v * reach], wing = (sign, side) => { const [a, b] = tip(sign); return `${a - sign * u * head + side * -v * head * 0.6} ${b - sign * v * head + side * u * head * 0.6}`; };
  return `M${tip(-1).join(' ')}L${tip(1).join(' ')}` + [1, -1].map(sign => `M${wing(sign, 1)}L${tip(sign).join(' ')}L${wing(sign, -1)}`).join('');
}

// What to offer when lines branch and no area is picked yet: { text, at: [area...] }, or null.
export function areaOffer(solved) {
  if (!solved?.solved || !solved.areas?.length || solved.areas.some(area => area.statement >= 0)) return null;
  if (solved.closed) {
    if (solved.areas.length < 2) return null;
    return { text: solved.crosses?.length ? 'The outline crosses itself. Choose the areas to use instead.' : 'Outlines that overlap are joined into one shape. Choose areas to use only part of it.', areas: solved.areas, closed: true };
  }
  const at = solved.inspect?.branches || [], where = at.length ? `Lines branch at ${list(at.slice(0, 3))}${at.length > 3 ? ` and ${at.length - 3} more` : ''}` : 'Lines cross';
  return { text: `${where}. Choose the areas to use (${solved.areas.length} closed ${solved.areas.length === 1 ? 'area' : 'areas'}).`, areas: solved.areas };
}
// The sketch with one area used, or no longer used when it was: area.statement is the number of its region statement, else -1.
export function toggleArea(model, area) {
  if (area.statement >= 0) {
    const rows = model.items.filter(isRegion), gone = rows[area.statement];
    return { ...model, items: model.items.filter(item => item !== gone) };
  }
  return addStatements(model, [`region ${mtMillimetres(area.at[0] * 1000, 6)} ${mtMillimetres(area.at[1] * 1000, 6)}`]);
}
export const useAllAreas = (model, areas) => areas.filter(area => !(area.statement >= 0)).reduce(toggleArea, model);

// The pairs of loose ends nearer to each other than `limit` metres, nearest first, each end once: [{ a, b, gap }].
export function smallGaps(solved, limit) {
  const ends = (solved?.inspect?.loose_ends || []).filter(name => solved.points?.[name]), found = [];
  ends.forEach((a, index) => ends.slice(index + 1).forEach(b => {
    const gap = Math.hypot(solved.points[a][0] - solved.points[b][0], solved.points[a][1] - solved.points[b][1]);
    if (gap <= limit) found.push({ a, b, gap });
  }));
  const used = new Set();
  return found.sort((p, q) => p.gap - q.gap).filter(({ a, b }) => { if (used.has(a) || used.has(b)) return false; used.add(a); used.add(b); return true; });
}
// The two ends made one point: a Coincident relation, so nothing that measures to either is lost.
export const closeGaps = (model, gaps) => gaps.reduce((next, { a, b }) => addMidpoint(next, a, b, 'coincident'), model);
