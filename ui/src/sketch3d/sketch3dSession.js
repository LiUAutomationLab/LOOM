// The 3D sketch editor's session (SC289): what a click, a drag, a key does to the sketch being drawn. Pure, so it can be tested; the panel
// (Sketch3DEditor.jsx) keeps the session in React state and the view (sketch3dView.js) supplies the picks: { at: [x, y, z], point: name | null }.
import { addEdge3D, addPoint3D, arcPoints3D, movePoint3D, pathEnd, pointNamed, points3D, readSketch3D, remove3D, setPointRule, splinePoints3D } from './sketch3dModel.js';

export const TOOLS3D = [['select', 'Select'], ['point', 'Point'], ['line', 'Line'], ['arc', 'Arc'], ['spline', 'Spline']];
export const HINTS3D = {
  select: 'Click a point to select it (Shift adds); drag it to move it. X, Y or Z locks the move to that axis. Delete removes the selection.',
  point: 'Click on a face, an edge, a corner or the work plane to place a point.',
  line: ['Click where the line starts (a corner, an edge, a face, the plane or a sketch point).', 'Click the next point. Esc or Enter ends the chain; X, Y or Z keeps it along an axis.'],
  arc: ['Click where the arc starts.', 'Click where the arc ends.', 'Click a point the arc passes through.'],
  spline: ['Click the first point of the spline.', 'Keep clicking through points. Enter or a double click finishes.'],
};

export function startSession3D(entities = [], options = {}) {
  const model = readSketch3D(entities);
  const last = points3D(model).at(-1);
  return { model, tool: options.tool || (entities.length ? 'select' : 'line'), drawing: [], selected: [], lock: null, plane: options.plane || 'XY',
    planeAt: last ? [...last.at] : [0, 0, 0], history: [], future: [], dragFrom: null, problem: '' };
}
const withModel = (session, model, extra = {}) => model === session.model ? { ...session, problem: '', ...extra }
  : { ...session, model, history: [...session.history, session.model].slice(-200), future: [], problem: '', ...extra };

export function hint3D(session) {
  const hint = HINTS3D[session.tool];
  return Array.isArray(hint) ? hint[Math.min(session.drawing.length, hint.length - 1)] : hint;
}
export const setTool3D = (session, tool) => ({ ...session, tool, drawing: [], problem: '' });
export const toggleLock3D = (session, axis) => ({ ...session, lock: session.lock === axis ? null : axis });

// Where an axis lock runs from: the point the chain is at, else the selected point, else the end of the path.
export function anchor3D(session) {
  const name = session.drawing.at(-1) || session.selected.at(-1) || pathEnd(session.model);
  return pointNamed(session.model, name)?.at || null;
}

// A point for a click: the sketch point under the mouse, or a new one where the mouse is.
function pointFor(session, pick) {
  if (pick.point && pointNamed(session.model, pick.point)) return [session.model, pick.point];
  return addPoint3D(session.model, pick.at);
}

export function click3D(session, pick, { shift = false } = {}) {
  if (!pick?.at && !pick?.point) return session.tool === 'select' ? { ...session, selected: [] } : session;
  const tool = session.tool;
  if (tool === 'select') {
    if (!pick.point) return { ...session, selected: shift ? session.selected : [] };
    const has = session.selected.includes(pick.point);
    return { ...session, selected: shift ? (has ? session.selected.filter(name => name !== pick.point) : [...session.selected, pick.point]) : [pick.point] };
  }
  const [model, name] = pointFor(session, pick), at = pointNamed(model, name).at;
  if (tool === 'point') return withModel(session, model, { selected: [name], planeAt: [...at] });
  if (tool === 'line') {
    if (!session.drawing.length) return { ...withModel(session, model), drawing: [name], planeAt: [...at] };
    const from = session.drawing.at(-1);
    if (from === name) return session;
    const [joined] = addEdge3D(model, 'line', [from, name]);
    return withModel(session, joined, { drawing: [name], planeAt: [...at] });
  }
  if (tool === 'arc') {
    if (session.drawing.length < 2) {
      if (session.drawing.includes(name)) return session;
      return withModel(session, model, { drawing: [...session.drawing, name], planeAt: [...at] });
    }
    const [start, end] = session.drawing;
    if (name === start || name === end) return session;
    const [joined] = addEdge3D(model, 'arc', [start, name, end]);
    return withModel(session, joined, { drawing: [end], planeAt: [...pointNamed(model, end).at] });   // the next arc carries on from the end
  }
  if (tool === 'spline') {
    if (session.drawing.length >= 2 && name === session.drawing[0]) return finish3D({ ...session, drawing: [...session.drawing, name] }, model);   // back to the first point: a closed spline
    if (session.drawing.at(-1) === name) return session;
    return withModel(session, model, { drawing: [...session.drawing, name], planeAt: [...at] });
  }
  return session;
}

// Enter or a double click: a spline is made from the points clicked so far; a line chain or an arc just stops.
export function finish3D(session, model = session.model) {
  if (session.tool === 'spline' && session.drawing.length >= 2) {
    const [joined] = addEdge3D(model, 'spline', session.drawing);
    return withModel(session, joined, { drawing: [] });
  }
  return { ...session, model, drawing: [] };
}
export const cancel3D = session => session.drawing.length ? { ...session, drawing: [] } : session.selected.length ? { ...session, selected: [] } : session;
export function delete3D(session) {
  if (!session.selected.length) return session;
  return withModel(session, remove3D(session.model, session.selected), { selected: [] });
}
// A drag moves the point live (no undo step for each move); the drop makes one undo step from where the drag began.
export const drag3D = (session, name, at) => ({ ...session, model: movePoint3D(session.model, name, at), dragFrom: session.dragFrom || session.model, selected: [name] });
export function drop3D(session, name, at) {
  const moved = movePoint3D(session.model, name, at), before = session.dragFrom || session.model;
  return { ...session, model: moved, history: [...session.history, before].slice(-200), future: [], dragFrom: null, selected: [name], planeAt: [...at] };
}
// A point's position typed in the panel (metres).
export const setPoint3D = (session, name, at) => withModel(session, movePoint3D(session.model, name, at), { planeAt: [...at] });
export const constrainPoint3D = (session, name, direction, anchor) => withModel(session, setPointRule(session.model, name, direction, anchor));
export const undo3D = session => session.history.length ? { ...session, model: session.history.at(-1), history: session.history.slice(0, -1), future: [session.model, ...session.future], drawing: [], selected: [] } : session;
export const redo3D = session => session.future.length ? { ...session, model: session.future[0], future: session.future.slice(1), history: [...session.history, session.model], drawing: [], selected: [] } : session;

// The rubber band of the edge being drawn, to the mouse: polylines of model points.
export function preview3D(session, at) {
  if (!at || !session.drawing.length) return [];
  const spots = session.drawing.map(name => pointNamed(session.model, name)?.at).filter(Boolean);
  if (session.tool === 'line') return [[spots.at(-1), at]];
  if (session.tool === 'arc') return spots.length === 2 ? [arcPoints3D(spots[0], at, spots[1])] : [[spots[0], at]];
  if (session.tool === 'spline') return [splinePoints3D([...spots, at])];
  return [];
}
