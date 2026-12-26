import { effectiveMap, gestureOf, presetOf } from '../mouseMapping.js';

// Pure helpers for how the sketch editor reads the pointer, the wheel and the keyboard: kept apart from SketchEditor.jsx so they can be
// tested without a browser (ui/test-sketch-input.mjs).

// Screen-space pick radii (px). A point wins over a line when both are in reach, and a point (the origin too) wins over the grid.
export const SNAP_PX = 12, EDGE_PX = 10;

export function distanceToSegment(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], len = dx * dx + dy * dy;
  const t = len ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}

// The nearest point within `radius` px of (x, y), skipping the names in `except` (a name, or a list of names: the points being dragged).
export function nearestPointOf(points, x, y, toScreen, radius = SNAP_PX, except = null) {
  const skip = new Set(except == null ? [] : Array.isArray(except) ? except : [except]);
  let best = null, bestD = radius;
  for (const point of points) {
    if (skip.has(point.name)) continue;
    const [sx, sy] = toScreen([point.u, point.v]), d = Math.hypot(sx - x, sy - y);
    if (d < bestD || (best && point.end && !best.end && d < bestD + 1e-3)) { best = point; bestD = d; }      // at one place: the end of a curve, so that the outline closes there (an equation curve that starts in the origin)
  }
  return best;
}

// The nearest edge within `radius` px; `lineOf(edge)` gives its polyline in sketch units.
export function nearestEdgeOf(edges, lineOf, x, y, toScreen, radius = EDGE_PX) {
  let best = null, bestD = radius;
  for (const edge of edges) {
    const line = lineOf(edge).map(toScreen);
    for (let i = 1; i < line.length; i++) { const d = distanceToSegment([x, y], line[i - 1], line[i]); if (d < bestD) { best = edge; bestD = d; } }
  }
  return best;
}

// Dimension tool: a click near a corner of a short line but on the line itself, between its ends, means the line (hand build item 28: at
// 1.7 px/mm a 10 mm edge was all within the corner's snap radius, so the edge could never be picked). `point`, `a`, `b` and `click` are
// screen positions; true when the line wins: the click is nearer the line than the point, along it, and more than `clearance` px off the point.
export function edgeBeatsPoint(point, a, b, click, clearance = 5) {
  const du = b[0] - a[0], dv = b[1] - a[1], length2 = du * du + dv * dv;
  if (!length2) return false;
  const t = ((click[0] - a[0]) * du + (click[1] - a[1]) * dv) / length2;
  const toPoint = Math.hypot(click[0] - point[0], click[1] - point[1]), toLine = distanceToSegment(click, a, b);
  return t > 0 && t < 1 && toPoint > clearance && toLine < toPoint;
}

// The same for a circle or arc (centre and radius in px): a click on its rim, nearer the rim than the point and more than `clearance` px off
// the point, means the circle, so a small circle's radius can be dimensioned rather than its centre point (hand build item 34).
export function roundBeatsPoint(point, centre, radius, click, clearance = 5) {
  const toPoint = Math.hypot(click[0] - point[0], click[1] - point[1]), toRim = Math.abs(Math.hypot(click[0] - centre[0], click[1] - centre[1]) - radius);
  return radius > 0 && toPoint > clearance && toRim < toPoint;
}

// The point that sets a size from a centre (a circle's radius, a polygon's corner): where the click snapped, unless the snap put it on the
// centre itself (Snap to grid, a radius click 13 px out at the default zoom: hand build item 35); then where the pointer really was.
export function sizePoint(snapped, raw, centre) {
  return Math.hypot(snapped[0] - centre[0], snapped[1] - centre[1]) > 1e-9 ? snapped : raw;
}

// Select uses Shift to add geometry, including by box. Other picking tools pan on empty paper.
export const PICKING_TOOLS = ['select', 'offset-pick', 'dimension', 'trim', 'extend', 'fillet', 'mirror', 'horizontal', 'vertical', 'coincident', 'midpoint', 'parallel', 'perpendicular', 'equal', 'tangent'];
export const shiftPans = (tool, overShape) => tool !== 'select' && (!PICKING_TOOLS.includes(tool) || !overShape);

// Rapid sketch (SolidWorks): press, drag and let go draws a line or a rectangle with no second click. It applies to the straight line and to a rectangle drawn from a corner or its
// centre, when nothing of the shape is drawn yet (a press with the first corner already down is the second click as ever), with the left button. A press that moves less than
// `limit` px is a plain click and works as it always did.
export const rapidSketchTool = (tool, variant, hasDraft, button = 0) => !hasDraft && button === 0 && ((tool === 'line' && (!variant || variant === 'line')) || (tool === 'rect' && (!variant || variant === 'corner' || variant === 'centre')));
export const rapidDragged = (press, release, limit = 12) => Boolean(press && release) && Math.hypot(release[0] - press[0], release[1] - press[1]) > limit;

// What Enter does. It finishes the sketch only under the Select tool with nothing half-drawn and no value box open, so a value typed while
// a click missed (Dimension waiting for a pick) can never commit an unfinished sketch. Ctrl+Enter (and the Finish button) always finish.
// Audit SK-084 (2026-12-08): with the option "Enter repeats the last tool" on (`repeatTool`: the last drawing tool, else null), a plain Enter
// under Select with nothing drawn takes that tool up again, as SolidWorks' Enter repeats the last command.
export function enterAction({ tool, draft = null, prompt = null, typed = null, ctrl = false, repeat = false, sincePromptClosed = Infinity, repeatTool = null }) {   // eslint-disable-line no-unused-vars
  if (prompt || typed || repeat) return 'none';
  if (ctrl) return 'finish';
  if (tool === 'spline' && draft?.points) return 'spline';
  if (draft && (tool === 'line' || tool === 'axis')) return 'end-chain';
  if (tool === 'select' && !draft && repeatTool && repeatTool !== 'select') return 'repeat-tool';
  // a plain Enter never leaves the sketch: one pressed while typing values somewhere it did not land finished the sketch (hand build
  // item 45); Ctrl+Enter, the Finish button or the ribbon's Finish do
  return 'none';
}

// Zoom factor for one wheel event, from how far it scrolled, so one notch (100 px) is about 15 % like the 3D view and a burst that
// arrives as one big event zooms as much as the notches it stands for. deltaMode 1 is lines, 2 is pages.
export function wheelFactor(event, speed = 1, reverse = false) {
  const unit = event.deltaMode === 1 ? 33 : event.deltaMode === 2 ? 800 : 1;
  const delta = (event.deltaY || 0) * unit * (reverse ? -1 : 1);
  return Math.min(20, Math.max(1 / 20, Math.exp(-delta * 0.0014 * speed)));
}

// A view (px per sketch unit, and where the origin is on screen) that shows every spot with `margin` px to spare on each side.
// `insets` ({ left, top, right, bottom } px, from overlayInsets) is what floats over the drawing (the Browser panel, the Finish bar, the view
// toolbar): the spots are fitted into the part left clear, so Fit does not put half the sketch under the Browser.
export function fitView(spots, size, margin = 100, origin = true, insets = null) {
  const us = [...(origin ? [0] : []), ...spots.map(p => p[0])], vs = [...(origin ? [0] : []), ...spots.map(p => p[1])];
  const low = [Math.min(...us), Math.min(...vs)], high = [Math.max(...us), Math.max(...vs)];
  const edge = insets || { left: 0, top: 0, right: 0, bottom: 0 };
  const w = Math.max(size.w - edge.left - edge.right, size.w * 0.4), h = Math.max(size.h - edge.top - edge.bottom, size.h * 0.4);
  const left = Math.min(edge.left, size.w - w), top = Math.min(edge.top, size.h - h);
  const room = Math.min(margin, w / 6, h / 6);
  const scale = Math.min(2e6, Math.max(50, Math.min((w - 2 * room) / Math.max(high[0] - low[0], 0.02), (h - 2 * room) / Math.max(high[1] - low[1], 0.02))));
  return { scale, ox: left + w / 2 - scale * (low[0] + high[0]) / 2, oy: top + h / 2 + scale * (low[1] + high[1]) / 2 };
}

// How far panels and bars that float over the drawing reach into it from each side, from their rectangles (canvas and rects: { left, top, right,
// bottom } in page px). A tall narrow one at a side (the Browser panel) narrows the drawing from that side; a low one along the top or bottom (the
// Finish bar, the status chip, the view toolbar) from there. One that covers most of the drawing (a dialog) or sits in the middle is left out.
export function overlayInsets(canvas, rects) {
  const W = canvas.right - canvas.left, H = canvas.bottom - canvas.top, insets = { left: 0, top: 0, right: 0, bottom: 0 };
  for (const r of rects) {
    const left = Math.max(r.left, canvas.left), right = Math.min(r.right, canvas.right), top = Math.max(r.top, canvas.top), bottom = Math.min(r.bottom, canvas.bottom);
    const w = right - left, h = bottom - top;
    if (w <= 0 || h <= 0 || w * h > 0.5 * W * H) continue;
    if (h >= 0.3 * H && w <= 0.45 * W) {
      if (left - canvas.left <= 24) insets.left = Math.max(insets.left, right - canvas.left);
      else if (canvas.right - right <= 24) insets.right = Math.max(insets.right, canvas.right - left);
    } else if (h <= 0.25 * H) {
      if (top - canvas.top <= 0.2 * H) insets.top = Math.max(insets.top, bottom - canvas.top);
      else if (canvas.bottom - bottom <= 0.2 * H) insets.bottom = Math.max(insets.bottom, canvas.bottom - top);
    }
  }
  return insets;
}

// Dimension between two points, placed by a click (as in SolidWorks): above or below them, between their sides, is the horizontal distance; to the left or right,
// between their heights, is the vertical one; anywhere else (inside the box they make, or off past a corner) is the straight distance. a, b, at: [u, v].
export function placementKind(a, b, at) {
  const eps = 1e-9;
  if (Math.abs(a[1] - b[1]) < eps) return 'dx';
  if (Math.abs(a[0] - b[0]) < eps) return 'dy';
  const within = (value, p, q) => value >= Math.min(p, q) && value <= Math.max(p, q);
  const inU = within(at[0], a[0], b[0]), inV = within(at[1], a[1], b[1]);
  if (inU && !inV) return 'dx';
  if (inV && !inU) return 'dy';
  return 'distance';
}

// The spots on the plane of what is selected (keys 'p:name' for a point, 'e:name' for an edge): for Zoom to selection. `pointUV(name)` gives [u, v] or undefined; `samples` is the solved outline of each edge.
export function selectionSpots(keys, pointUV, samples = {}) {
  const spots = [];
  for (const key of keys) {
    if (key.startsWith('p:')) { const at = pointUV(key.slice(2)); if (at) spots.push(at); }
    else if (key.startsWith('e:')) spots.push(...(samples[key.slice(2)] || []));
  }
  return spots;
}

// The views before this one, newest last, for "previous view": remember `view` unless it is the one already on top, keep the last `limit`.
export function rememberView(history, view, limit = 20) {
  if (!view) return history;
  const top = history[history.length - 1];
  if (top && Math.abs(top.scale - view.scale) < 1e-9 && Math.abs(top.ox - view.ox) < 0.5 && Math.abs(top.oy - view.oy) < 0.5) return history;
  return [...history, view].slice(-limit);
}

// After a dimension changes the size: the drawing has gone off screen, or shrunk to a speck, so the view should fit it again.
export function needsRefit(spots, view, size) {
  if (!spots.length || !view) return false;
  const xs = spots.map(p => view.ox + p[0] * view.scale), ys = spots.map(p => view.oy - p[1] * view.scale);
  const left = Math.min(...xs), right = Math.max(...xs), top = Math.min(...ys), bottom = Math.max(...ys);
  const outside = right < 0 || left > size.w || bottom < 0 || top > size.h;
  const speck = Math.max(right - left, bottom - top) < 0.05 * Math.min(size.w, size.h);
  return outside || speck;
}

// A refit after a typed dimension only when that dimension sent the drawing off screen or shrank it to a speck (hand build item 3): a sketch
// drawn small on purpose was already a speck, so the first dimension zoomed to fit and every point moved under the cursor.
export const refitAfterDimension = (before, after, view, size) => needsRefit(after, view, size) && !needsRefit(before, view, size);

// A point measured to a line: a vertical line gives the horizontal distance to it, a horizontal one the vertical distance; any other
// line has no dimension the solver can hold yet (null).
export function pointToLineKind(a, b) {
  if (!a || !b) return null;
  const tol = 1e-9 * Math.max(1, Math.abs(a.u), Math.abs(a.v), Math.abs(b.u), Math.abs(b.v));
  if (Math.abs(a.u - b.u) <= tol && Math.abs(a.v - b.v) > tol) return 'dx';
  if (Math.abs(a.v - b.v) <= tol && Math.abs(a.u - b.u) > tol) return 'dy';
  return null;
}

// Select tool: a plain click selects only what was clicked (or clears on empty space); Shift, Ctrl or Cmd adds it, or takes it out again.
export function toggleSelection(previous, key, additive = false) {
  if (!key) return additive ? new Set(previous) : new Set();
  const next = new Set(additive ? previous : []);
  if (additive && next.has(key)) next.delete(key); else next.add(key);
  return next;
}

const LINE_KINDS = ['line', 'axis'], ROUND_KINDS = ['circle', 'arc'], BENT_KINDS = ['spline', 'ellipse'], CURVE_KINDS = [...LINE_KINDS, ...ROUND_KINDS, ...BENT_KINDS];
const isLineKind = kind => LINE_KINDS.includes(kind), isCurveKind = kind => CURVE_KINDS.includes(kind) && !isLineKind(kind);
// What each two-shape relation takes (gap audit 2026-12-13, SK-058 to SK-064: splines and ellipses were left out)
const pairFits = { parallel: (a, b) => isLineKind(a) && isLineKind(b) || isLineKind(a) && b === 'ellipse' || a === 'ellipse' && isLineKind(b) || a === 'ellipse' && b === 'ellipse', perpendicular: (a, b) => isLineKind(a) && (isLineKind(b) || isCurveKind(b)) || isLineKind(b) && isCurveKind(a),
  equal: (a, b) => [LINE_KINDS, ROUND_KINDS, ['ellipse']].some(kinds => kinds.includes(a) && kinds.includes(b)), tangent: (a, b) => CURVE_KINDS.includes(a) && CURVE_KINDS.includes(b) && !(isLineKind(a) && isLineKind(b)) };
// An ellipse is parallel by its long axis, which the solver knows as E.major
const refOf = (tool, name, kind) => tool === 'parallel' && kind === 'ellipse' ? `${name}.major` : name;
const firstFits = { parallel: kind => isLineKind(kind) || kind === 'ellipse', perpendicular: kind => CURVE_KINDS.includes(kind), equal: kind => CURVE_KINDS.includes(kind) && kind !== 'spline', tangent: kind => CURVE_KINDS.includes(kind) };
const HAS_MIDDLE = [...LINE_KINDS, 'arc', 'spline'], endsOfShape = edge => edge.t === 'spline' && edge.points?.length ? [edge.points[0], edge.points[edge.points.length - 1]] : [edge.a, edge.b];
// A point can be put on a line, circle or arc (Coincident) unless it already ends that shape or is its centre. `edge` is { t, a, b, c }
// (a hit edge) or a draft ({ kind, a, b, c }).
const onCurve = (point, edge) => CURVE_KINDS.includes(edge.t || edge.kind) && ![edge.a, edge.b, edge.c, ...((edge.t || edge.kind) === 'spline' ? edge.points || [] : [])].includes(point);
// A constraint tool taking two items, one click after the other: what a click does. `draft` is the first item remembered ({ point } or
// { edge, kind }), `hit` what is under the pointer ({ point: name | null, edge: { name, t, a, b } | null }; a point wins over a line).
// The answer is { draft } (remember this and wait), { apply: { t, refs } | { merge: [keep, drop] } | { midpoint | online: [point, edge] } } (do it,
// then forget the draft), or null (nothing to do with that click).
export function constraintClick(tool, draft, hit) {
  const point = hit?.point || null, edge = point ? null : hit?.edge || null;
  const line = edge && LINE_KINDS.includes(edge.t) ? edge : null;
  if (tool === 'horizontal' || tool === 'vertical') {
    if (draft?.point && point) return point === draft.point ? null : { apply: { t: tool, refs: [draft.point, point] } };
    if (line) return { apply: { t: tool, refs: [line.name] } };
    if (point) return { draft: { point } };
    return draft ? { draft: null } : null;
  }
  if (tool === 'coincident') {     // two points merge; a point and a line, circle or arc (either order) puts the point on it (`online`)
    if (draft?.point && edge) return onCurve(draft.point, edge) ? { apply: { online: [draft.point, edge.name] } } : null;
    if (draft?.edge && point) return onCurve(point, draft) ? { apply: { online: [point, draft.edge] } } : null;
    if (draft?.edge) return null;
    if (!point) return edge && CURVE_KINDS.includes(edge.t) ? { draft: { edge: edge.name, kind: edge.t, a: edge.a, b: edge.b, c: edge.c, ...(edge.points ? { points: edge.points } : {}) } } : null;
    if (!draft?.point) return { draft: { point } };
    return point === draft.point ? null : { apply: { merge: [draft.point, point] } };
  }
  if (tool === 'midpoint') {      // a point and a line, an arc or a spline, in either order
    const run = edge && HAS_MIDDLE.includes(edge.t) ? edge : null;
    if (draft?.point && run && !endsOfShape(run).includes(draft.point)) return { apply: { midpoint: [draft.point, run.name] } };
    if (draft?.edge && point && point !== draft.a && point !== draft.b) return { apply: { midpoint: [point, draft.edge] } };
    if (!draft && point) return { draft: { point } };
    if (!draft && run) { const [a, b] = endsOfShape(run); return { draft: { edge: run.name, kind: run.t, a, b } }; }
    return null;
  }
  if (pairFits[tool]) {      // two lines cannot be tangent; a line and a curve can be at a right angle; equal takes two of one kind
    if (!edge || !firstFits[tool](edge.t)) return null;
    if (!draft?.edge) return { draft: { edge: edge.name, kind: edge.t } };
    return edge.name === draft.edge || !pairFits[tool](draft.kind, edge.t) ? null : { apply: { t: tool, refs: [refOf(tool, draft.edge, draft.kind), refOf(tool, edge.name, edge.t)] } };
  }
  return null;
}

// The same constraints from what is already selected, when the tool is picked: two points (Horizontal, Vertical, Coincident), two
// lines (Parallel, Perpendicular, Equal; Equal also two circles or arcs), or a point and a line (Midpoint). `edges` are the selected
// edges as { name, t, a, b }. null when the selection does not fit the tool.
export function constraintFromSelection(tool, points = [], edges = []) {
  if (points.length === 2 && !edges.length) {
    if (tool === 'horizontal' || tool === 'vertical') return { t: tool, refs: points };
    if (tool === 'coincident') return { merge: points };
  }
  if (points.length === 1 && edges.length === 1 && tool === 'coincident' && onCurve(points[0], edges[0])) return { online: [points[0], edges[0].name] };
  if (points.length === 1 && edges.length === 1 && tool === 'midpoint' && HAS_MIDDLE.includes(edges[0].t) && !endsOfShape(edges[0]).includes(points[0])) return { midpoint: [points[0], edges[0].name] };
  if (!points.length && edges.length === 2 && edges[0].name !== edges[1].name && pairFits[tool]?.(edges[0].t, edges[1].t)) return { t: tool, refs: edges.map(e => refOf(tool, e.name, e.t)) };
  return null;
}

// Whether the pointer gets the drawing aids (the midpoint mark, the "in line horizontally / vertically" guides): every tool that places
// points, and Select only while it drags a point or a line (`dragging`). Hovering under Select only picks (21 Nov: the guides showed there).
export const alignsPointer = (tool, dragging = false) => tool !== 'select' || Boolean(dragging);

const overlaps = (a, b, pad) => Math.abs(a.x - b.x) * 2 < a.w + b.w + pad * 2 && Math.abs(a.y - b.y) * 2 < a.h + b.h + pad * 2;
const EDGE_GAP = 4;      // px between a value and the drawing's edge, or a panel's
// A value hanging over the edge of the drawing (within its own size of it) is brought in; one panned well away is left where it is
// (sketch pass 7: with the library panel open the 60 mm value sat just past the right edge, so it could not be clicked)
export const overEdge = (box, view) => Boolean(view) && !inView(box, view) && box.x > -box.w && box.x < view.w + box.w && box.y > -box.h && box.y < view.h + box.h;
const inView = (box, view) => !view || (box.x - box.w / 2 >= EDGE_GAP - 1e-9 && box.x + box.w / 2 <= view.w - EDGE_GAP + 1e-9 && box.y - box.h / 2 >= EDGE_GAP - 1e-9 && box.y + box.h / 2 <= view.h - EDGE_GAP + 1e-9);
export const underCover = (box, covers = []) => covers.some(c => box.x + box.w / 2 > c.left - EDGE_GAP + 1e-9 && box.x - box.w / 2 < c.right + EDGE_GAP - 1e-9 && box.y + box.h / 2 > c.top - EDGE_GAP + 1e-9 && box.y - box.h / 2 < c.bottom + EDGE_GAP - 1e-9);
// A box ({ x, y, w, h }, centred) moved inside the drawing (`view` { w, h }) and out from under the panels over it (`covers`, rects in drawing px):
// to the nearest spot beside a panel, left, right, above or below it, that is in the drawing and under no panel. Unchanged when it is clear;
// only kept in the drawing when no such spot is left (the panels cover it all).
export function clearOfCovers(box, view, covers = []) {
  const clamp = b => !view ? b : { ...b, x: Math.min(Math.max(b.x, b.w / 2 + EDGE_GAP), Math.max(b.w / 2 + EDGE_GAP, view.w - b.w / 2 - EDGE_GAP)), y: Math.min(Math.max(b.y, b.h / 2 + EDGE_GAP), Math.max(b.h / 2 + EDGE_GAP, view.h - b.h / 2 - EDGE_GAP)) };
  const kept = clamp(box);
  if (!underCover(kept, covers)) return kept;
  const tries = covers.flatMap(c => [{ x: c.left - kept.w / 2 - EDGE_GAP }, { x: c.right + kept.w / 2 + EDGE_GAP }, { y: c.top - kept.h / 2 - EDGE_GAP }, { y: c.bottom + kept.h / 2 + EDGE_GAP }])
    .map(move => clamp({ ...kept, ...move })).filter(b => inView(b, view) && !underCover(b, covers));
  if (!tries.length) return kept;
  return tries.reduce((best, b) => Math.hypot(b.x - kept.x, b.y - kept.y) < Math.hypot(best.x - kept.x, best.y - kept.y) ? b : best);
}
// Dimension values laid out so none sits on another: each box ({ x, y, w, h }, centred on x, y) is kept where it is when it is clear of
// the boxes already placed and of `obstacles` (rule marks), else nudged to the nearest clear spot found stepping out up, down, right,
// left and on the diagonals. Returns the centres, in order.
// `view` { w, h } is the drawing's size and `covers` the panels that lie over it ({ left, top, right, bottom }, drawing px): a value is kept
// inside the drawing and out from under them (a narrow drawing put an ellipse's value under the Inspect panel), see clearOfCovers.
export function placeLabels(boxes, obstacles = [], { pad = 2, step = 12, rings = 8, view = null, covers = [] } = {}) {
  const placed = [...obstacles], out = [];
  const DIRECTIONS = [[0, -1], [0, 1], [1, 0], [-1, 0], [1, -1], [-1, -1], [1, 1], [-1, 1]];
  const blocked = box => placed.some(other => overlaps(box, other, pad)) || underCover(box, covers) || !inView(box, view);
  for (const given of boxes) {
    const box = clearOfCovers(given, view, covers);
    let spot = box;
    if (blocked(box)) {
      search: for (let ring = 1; ring <= rings; ring++) {
        for (const [dx, dy] of DIRECTIONS) {
          const tryBox = { ...box, x: box.x + dx * ring * Math.max(step, dx ? box.w / 2 : step), y: box.y + dy * ring * step };
          if (!blocked(tryBox)) { spot = tryBox; break search; }
        }
      }
    }
    placed.push(spot); out.push([spot.x, spot.y]);
  }
  return out;
}

// ---- inference: what the pointer is on, so the sketch can snap to it and relate to it (as SolidWorks does)
// The closest point of a polyline (screen px) to (x, y): { at: [x, y], d }.
export function closestOnPolyline(line, x, y) {
  let best = null;
  for (let i = 1; i < line.length; i++) {
    const a = line[i - 1], b = line[i], dx = b[0] - a[0], dy = b[1] - a[1], len = dx * dx + dy * dy;
    const t = len ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / len)) : 0, at = [a[0] + t * dx, a[1] + t * dy], d = Math.hypot(x - at[0], y - at[1]);
    if (!best || d < best.d) best = { at, d };
  }
  return best;
}

// Where the segments a-b and c-d cross (inside both), or null.
export function segmentIntersection(a, b, c, d) {
  const r = [b[0] - a[0], b[1] - a[1]], q = [d[0] - c[0], d[1] - c[1]], cross = r[0] * q[1] - r[1] * q[0];
  if (Math.abs(cross) < 1e-12) return null;
  const t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / cross, u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / cross;
  return t >= 0 && t <= 1 && u >= 0 && u <= 1 ? [a[0] + t * r[0], a[1] + t * r[1]] : null;
}

// The edges within `radius` px of (x, y), nearest first (at most two), each with where the pointer would sit on it; and, when the two nearest cross within
// `radius` px of the pointer, that crossing. Returns null when no edge is within reach. `lineOf(edge)` is the polyline in sketch units, `toScreen` makes px.
export function edgeSnap(edges, lineOf, x, y, toScreen, radius = SNAP_PX) {
  const near = [];
  for (const edge of edges) {
    const line = lineOf(edge).map(toScreen), hit = closestOnPolyline(line, x, y);
    if (hit && hit.d <= radius) near.push({ edge, line, ...hit });
  }
  if (!near.length) return null;
  near.sort((p, q) => p.d - q.d);
  const [first, second] = near;
  let crossing = null;
  if (second) {
    let best = null;
    for (let i = 1; i < first.line.length; i++) for (let j = 1; j < second.line.length; j++) {
      const hit = segmentIntersection(first.line[i - 1], first.line[i], second.line[j - 1], second.line[j]);
      const d = hit && Math.hypot(hit[0] - x, hit[1] - y);
      if (hit && d <= radius && (!best || d < best.d)) best = { at: hit, d };
    }
    crossing = best && best.at;
  }
  return { edges: near.slice(0, 2).map(row => ({ name: row.edge.name, at: row.at, d: row.d })), crossing };
}

// The quadrant point (0, 90, 180 or 270 degrees: the left, right, top and bottom of the round) of a circle or arc nearest the pointer, when it is within `radius` px of it.
// `round`: { c: [u, v], r, start?, sweep? } (an arc gives its start angle and counter-clockwise sweep in radians, a clockwise one a negative sweep; a circle gives neither).
// Returns { at: [u, v], angle } or null. A quadrant that lies off the arc is not offered.
export function quadrantSnap(round, x, y, toScreen, radius = SNAP_PX) {
  if (!round?.c || !(round.r > 0)) return null;
  const full = 2 * Math.PI, hasArc = Number.isFinite(round.start) && Number.isFinite(round.sweep) && Math.abs(round.sweep) < full - 1e-9;
  let best = null;
  for (let k = 0; k < 4; k++) {
    const angle = k * Math.PI / 2;
    if (hasArc) {
      const from = round.sweep >= 0 ? round.start : round.start + round.sweep, span = Math.abs(round.sweep), inside = (((angle - from) % full) + full) % full;
      if (inside > span + 1e-9) continue;
    }
    const at = [round.c[0] + round.r * Math.cos(angle), round.c[1] + round.r * Math.sin(angle)], [sx, sy] = toScreen(at), d = Math.hypot(sx - x, sy - y);
    if (d <= radius && (!best || d < best.d)) best = { at, angle, d };
  }
  return best && { at: best.at, angle: best.angle };
}

// The same for an ellipse: the four ends of its two axes (the major axis lies `turn` degrees from the sketch's u axis). `ellipse`: { c: [u, v], rx, ry, turn? }.
export function ellipseQuadrantSnap(ellipse, x, y, toScreen, radius = SNAP_PX) {
  if (!ellipse?.c || !(ellipse.rx > 0) || !(ellipse.ry > 0)) return null;
  const turn = (ellipse.turn || 0) * Math.PI / 180, cos = Math.cos(turn), sin = Math.sin(turn);
  let best = null;
  for (let k = 0; k < 4; k++) {
    const along = k % 2 === 0 ? (k === 0 ? ellipse.rx : -ellipse.rx) : 0, across = k % 2 === 1 ? (k === 1 ? ellipse.ry : -ellipse.ry) : 0;
    const at = [ellipse.c[0] + along * cos - across * sin, ellipse.c[1] + along * sin + across * cos], [sx, sy] = toScreen(at), d = Math.hypot(sx - x, sy - y);
    if (d <= radius && (!best || d < best.d)) best = { at, angle: k * 90, d };
  }
  return best && { at: best.at, angle: best.angle };
}

// Angle snap (SolidWorks' Angle sketch snap): a line from `from` to `to` ([u, v]) that points within `tolerance` degrees of a multiple of `step` degrees is turned to that angle,
// keeping its length. Returns { at, angle } (degrees) or null. `step` 0 or less is off.
export function angleSnap(from, to, step, tolerance = 2) {
  if (!from || !to || !(step > 0)) return null;
  const du = to[0] - from[0], dv = to[1] - from[1], length = Math.hypot(du, dv);
  if (length < 1e-12) return null;
  const degrees = Math.atan2(dv, du) * 180 / Math.PI, nearest = Math.round(degrees / step) * step;
  if (Math.abs(degrees - nearest) > tolerance || Math.abs(degrees - nearest) < 1e-9) return null;      // already exactly on it: nothing to do
  const radians = nearest * Math.PI / 180;
  return { at: [from[0] + length * Math.cos(radians), from[1] + length * Math.sin(radians)], angle: ((nearest % 360) + 360) % 360 };
}

// The angle between two lines, placed by a click (SolidWorks: the placement chooses which of the four angles is measured). `first` and `second` are { a: [u, v], b: [u, v] }
// (the lines' end points, taken as endless lines), `click` is [u, v]. The angle counted counter-clockwise from `first` to `second` is d (0 to 180); the click sits in one of the
// four sectors the lines make: in one of the two of size d the angle is d, in one of the other two it is 180 - d, measured the other way round (`flip`: the lines swap places).
// Returns { flip, degrees }, or null when the lines are parallel or the click is on the crossing.
export function angleSideChoice(first, second, click) {
  const f = [first.b[0] - first.a[0], first.b[1] - first.a[1]], e = [second.b[0] - second.a[0], second.b[1] - second.a[1]], cross = f[0] * e[1] - f[1] * e[0];
  if (Math.abs(cross) < 1e-12) return null;
  const t = ((second.a[0] - first.a[0]) * e[1] - (second.a[1] - first.a[1]) * e[0]) / cross, x = [first.a[0] + t * f[0], first.a[1] + t * f[1]];
  const toward = [click[0] - x[0], click[1] - x[1]];
  if (Math.hypot(...toward) < 1e-12) return null;
  const deg = value => value * 180 / Math.PI, mod = (value, by) => ((value % by) + by) % by;
  const d = mod(deg(Math.atan2(e[1], e[0]) - Math.atan2(f[1], f[0])), 180), alpha = mod(deg(Math.atan2(toward[1], toward[0]) - Math.atan2(f[1], f[0])), 180);
  const flip = !(alpha < d);
  return { flip, degrees: flip ? 180 - d : d };
}

// Length snap (SolidWorks: hold Shift while sketching): a line from `from` to `to` ([u, v]) keeps its direction but its length is rounded to a whole number of `step`s (the grid step),
// whether or not the grid is shown. At least one step long. Returns { at, length } or null when there is no direction yet or `step` is not positive.
export function lengthSnap(from, to, step) {
  if (!from || !to || !(step > 0)) return null;
  const du = to[0] - from[0], dv = to[1] - from[1], length = Math.hypot(du, dv);
  if (length < 1e-12) return null;
  const snapped = Math.max(step, Math.round(length / step) * step);
  return { at: [from[0] + du / length * snapped, from[1] + dv / length * snapped], length: snapped };
}

// ---- tangent arc from the end of a line or arc (S2): the line tool turns into an arc that leaves the last point along the last edge
// The direction an edge continues in at its end point `endName` (unit [u, v], pointing away from the edge), or null. `edge` is a sketch row: a line (a, b) or an arc (c, a, b, cw).
export function tangentAtEnd(edge, endName, pointOf) {
  if (!edge || !endName) return null;
  const unit = v => { const l = Math.hypot(v[0], v[1]); return l < 1e-12 ? null : [v[0] / l, v[1] / l]; };
  if (edge.t === 'line' || edge.t === 'axis') {
    const here = pointOf(endName), other = pointOf(endName === edge.b ? edge.a : edge.b);
    return here && other && (edge.a === endName || edge.b === endName) ? unit([here[0] - other[0], here[1] - other[1]]) : null;
  }
  if (edge.t === 'arc' && (edge.a === endName || edge.b === endName)) {
    const c = pointOf(edge.c), here = pointOf(endName);
    if (!c || !here) return null;
    const radial = unit([here[0] - c[0], here[1] - c[1]]); if (!radial) return null;
    const ccw = [-radial[1], radial[0]], leavingCcw = edge.cw ? edge.a === endName : edge.b === endName;   // the way the arc was travelling when it reached this end
    return leavingCcw ? ccw : [-ccw[0], -ccw[1]];
  }
  return null;
}

// The arc that leaves `start` along the unit direction `dir` and ends at `end`: { centre: [u, v], cw, radius }, or null when `end` lies on the line (no arc).
export function tangentArcFrom(start, dir, end) {
  const left = [-dir[1], dir[0]], d = [end[0] - start[0], end[1] - start[1]], side = left[0] * d[0] + left[1] * d[1];
  if (Math.abs(side) < 1e-12 * Math.max(1, Math.hypot(...d))) return null;
  const t = (d[0] * d[0] + d[1] * d[1]) / (2 * side);
  return { centre: [start[0] + left[0] * t, start[1] + left[1] * t], cw: t < 0, radius: Math.abs(t) };
}

// The points of that arc from `start` to `end`, for the preview: counter-clockwise or clockwise as `cw` says.
export function arcPoints(centre, radius, start, end, cw, count = 48) {
  const tau = 2 * Math.PI, from = Math.atan2(start[1] - centre[1], start[0] - centre[0]), to = Math.atan2(end[1] - centre[1], end[0] - centre[0]);
  const sweep = cw ? -((((from - to) % tau) + tau) % tau) : (((to - from) % tau) + tau) % tau;
  return Array.from({ length: count + 1 }, (_, i) => [centre[0] + radius * Math.cos(from + sweep * i / count), centre[1] + radius * Math.sin(from + sweep * i / count)]);
}

// The rule a line from `from` to `to` ([u, v]) would be given on its own because it is nearly level or upright (within 5% of its length), so the pointer can say so before
// the click: 'horizontal', 'vertical' or null. The same test the line tool applies when the line is made.
export function autoLevel(from, to) {
  if (!from || !to) return null;
  const wide = Math.abs(to[0] - from[0]), tall = Math.abs(to[1] - from[1]);
  if (wide < 1e-12 && tall < 1e-12) return null;
  if (tall <= wide * 0.05) return 'horizontal';
  if (wide <= tall * 0.05) return 'vertical';
  return null;
}

// What the pointer is on, in the order SolidWorks puts it: a point (or a centre), a midpoint, a crossing of two lines, an edge, the body behind the sketch,
// then the guides that line it up with another point. `at` is what SketchEditor.locate returns; `centres` is the set of point names that are a circle or arc's centre.
export function pointerKind(at, centres = new Set()) {
  if (!at) return null;
  if (at.point) return centres.has(at.point.name) ? 'centre' : 'point';
  if (at.midpoint) return 'midpoint';
  if (at.quadrant) return 'quadrant';
  if (at.angleSnap != null) return 'angle';
  if (at.lengthSnap) return 'length';
  if (at.crossing) return 'intersection';
  if (at.onEdges?.length) return 'edge';
  if (at.direction) return at.direction.kind;
  if (at.onBody) return 'body';
  const across = (at.guides || []).some(guide => guide.axis === 'u'), along = (at.guides || []).some(guide => guide.axis === 'v');
  return across && along ? 'aligned' : across ? 'vertical' : along ? 'horizontal' : null;
}
export const POINTER_LABELS = { parallel: 'parallel', perpendicular: 'perpendicular', tangent: 'tangent', point: 'coincident', centre: 'centre', midpoint: 'midpoint', intersection: 'intersection', quadrant: 'quadrant', angle: 'angle snap', length: 'length snap', edge: 'on line', body: 'on the body', aligned: 'aligned', vertical: 'vertical', horizontal: 'horizontal' };

// ---- perpendicular and tangent: a line started at an end point or on an edge snaps square to a line there, or along the tangent of a circle or arc
// The edges a new line's start point touches, in sketch units: a line (`a`, `b`) or a circle or arc (`c`, the centre). A start point touches an edge when it is one of its
// end points (`start.name`) or when it was made on it (`start.onEdges`). `edges` are the sketch's edge rows ({ name, t, a, b, c }); `pointOf(name)` gives [u, v] or null.
export function touchingEdges(edges, start, pointOf) {
  const out = [], on = new Set((start?.onEdges || []).map(name => name.replace(/^mid:/, '')));
  for (const edge of edges) {
    const touches = on.has(edge.name) || (start?.name && (edge.a === start.name || edge.b === start.name));
    if (!touches) continue;
    if (edge.t === 'line' || edge.t === 'axis') { const a = pointOf(edge.a), b = pointOf(edge.b); if (a && b) out.push({ name: edge.name, kind: 'line', a, b }); }
    else if (edge.t === 'circle' || edge.t === 'arc') { const c = pointOf(edge.c); if (c) out.push({ name: edge.name, kind: 'round', c }); }
  }
  return out;
}

// Where the pointer (px) would sit if it were held square to a touching line, or along the tangent of a touching circle or arc, from the start point.
// Within `tolerance` px of that direction (either way along it) and at least `minimum` px from the start, it snaps onto it:
// { kind: 'perpendicular' | 'tangent', edge, point: [x, y] px }. The nearest direction wins. `startWorld` is in sketch units, `toScreen` makes px.
export function directionSnap(startWorld, cursor, touching, toScreen, tolerance = 7, minimum = 18) {
  const start = toScreen(startWorld);
  const along0 = [cursor[0] - start[0], cursor[1] - start[1]];
  if (Math.hypot(along0[0], along0[1]) < minimum) return null;
  let best = null;
  for (const edge of touching) {
    let dir;
    if (edge.kind === 'line') {
      const a = toScreen(edge.a), b = toScreen(edge.b), l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (l < 1e-9) continue;
      dir = [-(b[1] - a[1]) / l, (b[0] - a[0]) / l];                  // square to the line
    } else {
      const c = toScreen(edge.c), r = [start[0] - c[0], start[1] - c[1]], l = Math.hypot(r[0], r[1]);
      if (l < 1e-9) continue;
      dir = [-r[1] / l, r[0] / l];                                    // square to the radius: along the tangent
    }
    const along = along0[0] * dir[0] + along0[1] * dir[1], off = Math.abs(along0[0] * dir[1] - along0[1] * dir[0]);
    if (Math.abs(along) < minimum || off > tolerance) continue;
    if (!best || off < best.off) best = { off, kind: edge.kind === 'line' ? 'perpendicular' : 'tangent', edge: edge.name, point: [start[0] + dir[0] * along, start[1] + dir[1] * along] };
  }
  return best && { kind: best.kind, edge: best.edge, point: best.point };
}

// Parallel inference (SolidWorks "Parallel" snap): a line being drawn from `startWorld` snaps to run parallel to a line already there when the pointer comes within `tolerance` px of that
// direction, at least `minimum` px from the start. `lines`: [{ name, a, b }] in sketch units (the lines to compare with, not ones that end at the start). Returns
// { kind: 'parallel', edge, point: [x, y] px } or null; the nearest direction wins.
export function parallelSnap(startWorld, cursor, lines, toScreen, tolerance = 7, minimum = 18) {
  const start = toScreen(startWorld), along0 = [cursor[0] - start[0], cursor[1] - start[1]];
  if (Math.hypot(along0[0], along0[1]) < minimum) return null;
  let best = null;
  for (const line of lines) {
    const a = toScreen(line.a), b = toScreen(line.b), l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (l < 1e-9) continue;
    const dir = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], along = along0[0] * dir[0] + along0[1] * dir[1], off = Math.abs(along0[0] * dir[1] - along0[1] * dir[0]);
    if (Math.abs(along) < minimum || off > tolerance) continue;
    if (!best || off < best.off) best = { off, edge: line.name, point: [start[0] + dir[0] * along, start[1] + dir[1] * along] };
  }
  return best && { kind: 'parallel', edge: best.edge, point: best.point };
}

// ---- the mouse in the sketch follows the same mapping as the 3D view (Preferences > Navigation: a preset of another CAD program and the gesture table)
// What a mouse press does in the sketch: 'pan', 'zoom' (a drag zooms about where it began), 'none' (the button has no job: the right one then opens the menu), or 'tool' (a press
// that belongs to the tool: the left button, also with Shift or Ctrl, which add to a selection). The sketch is flat, so a gesture that orbits the 3D view pans it. Alt + left drag
// is only a view gesture when the preset or the gesture table says so (Maya does), because Alt alone turns the snaps off. The MT preset keeps the middle button as pan here
// (it zooms in the 3D view), as the sketch always has.
export function sketchMouseAction(event, preset = 'default', overrides = {}) {
  const gesture = gestureOf(event);
  if (!gesture) return 'tool';
  const middleOrRight = gesture.endsWith('middle') || gesture.endsWith('right');
  const altLeft = gesture === 'alt+left' && (presetOf(preset).map['alt+left'] !== undefined || Boolean(overrides && overrides['alt+left']));
  if (!middleOrRight && !altLeft) return 'tool';
  if (preset === 'default' && gesture === 'middle' && !(overrides && overrides.middle)) return 'pan';
  const action = effectiveMap(preset, overrides)[gesture];
  return action === 'zoom' ? 'zoom' : action === 'none' ? 'none' : 'pan';
}

// The view after a drag-zoom: dragging up zooms in, down zooms out, about the point the drag began at (`row`: its px and the view then). Scale is kept within the limits of the wheel.
export function dragZoomView(row, y, speed = 1) {
  const scale = Math.min(2e6, Math.max(50, row.scale * Math.exp((row.y - y) * 0.008 * speed)));
  return { scale, ox: row.x - (row.x - row.ox) * scale / row.scale, oy: row.y - (row.y - row.oy) * scale / row.scale };
}

// Where the value box goes (its top-left, px): below-right of the click, else whichever corner around the click covers least of `avoid`
// (the picked shapes' box on screen, {x0, y0, x1, y1}), kept inside the view. The box opened below-right always and sat over the hole whose
// diameter it asked for (sketch pass 3).
// panels: the panels over the drawing ({ left, right, top, bottom }); a box under one cannot be used (the Offset box opened under the Browser, sketch pass 7)
// Audit SK-006 (2026-12-08): `avoid` may be a list of boxes, each with an optional `weight` (the dimension's own value counts more than the
// shapes); `box` is the box's measured size where the editor has it (the 232 x 240 guess was too tall for a plain dimension and too short with help open).
export function promptSpot(click, view, avoid, box = { w: 232, h: 240 }, gap = 10, panels = []) {      // h: the box with its Doubled and Reference rows (~230 px)
  const [x, y] = click, inside = ([left, top]) => [Math.max(8, Math.min(left, (view?.w || 1e6) - box.w - 8)), Math.max(8, Math.min(top, (view?.h || 1e6) - box.h - 8))];
  const rects = !avoid ? [] : (Array.isArray(avoid) ? avoid : [avoid]).filter(Boolean);
  const all = rects.length ? { x0: Math.min(...rects.map(r => r.x0)), y0: Math.min(...rects.map(r => r.y0)), x1: Math.max(...rects.map(r => r.x1)), y1: Math.max(...rects.map(r => r.y1)) } : null;
  const near = [[x + gap, y + gap], [x + gap, y - gap - box.h], [x - gap - box.w, y + gap], [x - gap - box.w, y - gap - box.h]];
  // beyond the shapes to keep clear, when every corner round the click is over them (a pattern's copies all round its centre, sketch pass 6)
  const beyond = all ? [[all.x1 + gap, y - box.h / 2], [all.x0 - gap - box.w, y - box.h / 2], [x - box.w / 2, all.y1 + gap], [x - box.w / 2, all.y0 - gap - box.h]] : [];
  const spots = [...near, ...beyond].map(inside);
  const covers = ([left, top]) => {
    const overClick = x >= left && x <= left + box.w && y >= top && y <= top + box.h ? 1e6 : 0;      // never over the place just clicked
    const under = panels.reduce((sum, c) => sum + Math.max(0, Math.min(left + box.w, c.right) - Math.max(left, c.left)) * Math.max(0, Math.min(top + box.h, c.bottom) - Math.max(top, c.top)) * 4, 0);
    const over = rects.reduce((sum, r) => sum + Math.max(0, Math.min(left + box.w, r.x1) - Math.max(left, r.x0)) * Math.max(0, Math.min(top + box.h, r.y1) - Math.max(top, r.y0)) * (r.weight ?? 1), 0);
    return over + overClick + under;
  };
  return spots.reduce((best, spot) => covers(spot) < covers(best) - 1 ? spot : best, spots[0]);
}

// The screen box a value box keeps clear of (audit SK-006): the picked shapes' spots, padded so a level or upright line (a box of no height)
// still has a band the box must not cover, and the dimension's value where it was placed (`label`: { x, y, text }), which counts double.
export function promptAvoidBoxes(spots, label, pad = 14) {
  const out = [];
  if (spots.length) {
    const xs = spots.map(q => q[0]), ys = spots.map(q => q[1]);
    out.push({ x0: Math.min(...xs) - pad, y0: Math.min(...ys) - pad, x1: Math.max(...xs) + pad, y1: Math.max(...ys) + pad });
  }
  if (label && Number.isFinite(label.x) && Number.isFinite(label.y)) {
    const w = Math.max(44, String(label.text || '').length * 7.2 + 16);
    out.push({ x0: label.x - w / 2, y0: label.y - 14, x1: label.x + w / 2, y1: label.y + 14, weight: 2 });
  }
  return out.length ? out : null;
}

// Audit SK-004 (2026-12-08): Horizontal, Vertical or Aligned is a choice only for two points that are neither level nor one above the other;
// for any other pair the three give one answer, so the box shows no switch and follows where the value was placed. a, b: [u, v].
export const obliquePair = (a, b, eps = 1e-9) => Boolean(a && b) && Math.abs(a[0] - b[0]) > eps && Math.abs(a[1] - b[1]) > eps;
export const PAIR_KINDS = ['dx', 'dy', 'distance'];
// Space in the box steps through them in this order.
export const nextPairKind = kind => PAIR_KINDS[(PAIR_KINDS.indexOf(kind) + 1) % PAIR_KINDS.length];
// What the pair measures as that kind, in metres.
export const pairMeasure = (a, b, kind) => kind === 'dx' ? Math.abs(b[0] - a[0]) : kind === 'dy' ? Math.abs(b[1] - a[1]) : Math.hypot(b[0] - a[0], b[1] - a[1]);

// The insets of what floats over the drawing `element` right now, read from the page (SketchEditor's clearOf).
export function clearInsets(element) {
  if (!element) return null;
  const box = element.getBoundingClientRect(), rects = [];
  for (const node of document.body.querySelectorAll('*')) {
    if (node.contains(element) || node.closest('svg')) continue;
    const r = node.getBoundingClientRect();
    if (r.width < 24 || r.height < 16 || r.right <= box.left || r.left >= box.right || r.bottom <= box.top || r.top >= box.bottom) continue;
    const style = getComputedStyle(node);
    if ((style.position === 'absolute' || style.position === 'fixed' || style.position === 'sticky') && style.visibility !== 'hidden' && Number(style.opacity) > 0.05) rects.push(r);
  }
  return overlayInsets(box, rects);
}
