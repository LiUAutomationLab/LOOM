// How many feature panels (Insert or Edit) are open, so the Browser tree knows a click on one of its items means "use this in the field I am on"
// and not "select it". Each panel adds one while it is mounted; the tree reads it on each click. (An Insert panel from the ribbon and an Edit
// panel from the tree can be open together, so this counts rather than flags.)
let open = 0, closedAt = -Infinity;
export const setFeaturePanelOpen = value => {
  open = Math.max(0, open + (value ? 1 : -1)); if (!value) closedAt = Date.now();
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('mt-feature-panel', { detail: { open } }));   // the flyout tree follows (Round 3 PF-030)
};
export const featurePanelOpen = () => open > 0;
// A panel is open, or one closed a moment ago (its OK's build lands just after it closes): what changes in the model now comes from that command.
export const featureCommandRecent = (now = Date.now(), within = 4000) => open > 0 || now - closedAt < within;

// A click for an edge that lands on a face just inside its edge (the opening of a bore, a hole's rim) names that edge when it is this close on screen.
export const EDGE_NEAR_FACE_PX = 6;
// An axis is never a flat face, so a click on one this close to a hole's rim means the rim (hand-built assembly GAP-105).
export const AXIS_NEAR_RIM_PX = 16;
// What the panel says to a click that landed on a part but named nothing (GAP-079, GAP-105): `want` is what the open row takes; `mode`: the View pick mode asked for it.
export const missedPick = (want, mode = false) => ({
  edge: mode ? 'No edge here: click nearer to one, or choose Faces' : 'No edge here: click nearer to one',
  axis: 'A flat face has no axis: click a hole rim, a round face or a straight edge',
  round: 'No hole here: click the rim or the wall of a hole, or a round face',
  face: 'No face here: click on a face', vertex: 'No corner here: click nearer to one' })[want] || '';
// The drawn edge segment nearest the cursor on screen: `segments` are [[ax, ay], [bx, by]] in pixels (null for one that is not a candidate), `cursor` is [x, y].
// Returns { index, t, gap } (t along the segment from a to b) for the nearest within `maxPx`, else null.
export function nearestSegmentOnScreen(segments, cursor, maxPx = EDGE_NEAR_FACE_PX) {
  let best = null;
  segments.forEach((segment, index) => {
    if (!segment) return;
    const [[ax, ay], [bx, by]] = segment, dx = bx - ax, dy = by - ay, length = dx * dx + dy * dy;
    const t = length > 1e-12 ? Math.min(1, Math.max(0, ((cursor[0] - ax) * dx + (cursor[1] - ay) * dy) / length)) : 0;
    const gap = Math.hypot(ax + t * dx - cursor[0], ay + t * dy - cursor[1]);
    if (gap <= maxPx && (!best || gap < best.gap)) best = { index, t, gap };
  });
  return best;
}
