// The Dimension tool on the part itself (gap audit 2026-12-13, DM-032 and DM-134): a click on an edge or a corner of the part, or of a neighbour while the part
// is edited in its place, brings in that one only, linked, and measures to it in the same click. When the size is not made after all, it goes out again.
import { pointAt, writeItem } from './sketchModel.js';
import { underlaySnap } from './sketchUnderlay.js';
import { segmentUnder } from './sketchWake.js';

export const MODEL_PX = 8;
// Can this click of the Dimension tool take something new to measure? Not when it places a value: Ctrl (noAuto) always places.
export function takesModelEdge({ tool, variant = 'smart', draft, prompt, at }) {
  if (tool !== 'dimension' || !at || at.point || at.noAuto || prompt) return false;
  if (variant !== 'smart') return !draft?.series || draft.series.count > 0 || draft.series.row !== null;      // the click between places the row of values
  if (!draft) return true;
  if (draft.placing) return Boolean(draft.placing.line || draft.placing.edge) && !draft.placing.toLine;
  return Boolean(draft.a) && !draft.place;
}
// The edge or corner of the part under the pointer, to light up: { at, kind, segment } or null.
export function modelEdgeUnder(corners, segments, x, y, toScreen) {
  const snap = underlaySnap(corners, segments, x, y, toScreen, MODEL_PX, MODEL_PX);
  return snap && { ...snap, segment: snap.kind === 'edge' ? segments[segmentUnder(segments, x, y, toScreen, MODEL_PX)] || null : null };
}
export const lineSegments = lines => lines.flatMap(line => line.slice(1).map((q, i) => [line[i], q]));
// The same click again, on what came in: a corner is the point itself, an edge is found where the click was.
export function clickOn(model, name, at, toScreen) {
  const point = pointAt(model, name), world = point ? [point.u, point.v] : at.world, [x, y] = point ? toScreen(world) : [at.x, at.y];
  return { ...at, x, y, world, point: point || null };
}
// Does anything in the sketch use what this link brought in?
export function linkUsed(model, statement) {
  const head = `${String(statement).trim().split(/\s+/)[1]}.`;
  return model.items.some(item => item.linkedStatement !== statement && writeItem(item).split(/\s+/).some(word => word.startsWith(head)));
}
// What the tool brought in and nothing measures, last first: how many steps of the history go out with it. `brought`: [{ before, statement }].
export function unusedSteps(model, brought, history) {
  let steps = 0;
  for (const row of [...brought].reverse()) {
    if (linkUsed(model, row.statement) || history[history.length - 1 - steps] !== row.before) break;
    steps++;
  }
  return steps;
}
