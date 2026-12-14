// Where the screen handle (sweep end scale, end twist ...) puts its ring: by default 64 px right of and 26 px above its anchor. An open module panel can cover
// that spot, and a mouse cannot reach a ring under it; so the ring tries other offsets until it and its value pill sit inside the view, clear of the panel.
const DEFAULT = [64, -26], PILL = 78, PAD = 12;   // PILL: how far the value pill reaches right of the ring

// from: anchor in view pixels; size: [width, height] of the view; panel: { left, top, right, bottom } in view pixels, or null.
export function placeScreenHandle(from, size, panel, offset = DEFAULT) {
  const [dx, dy] = offset, [w, h] = size;
  const free = ([x, y]) => x - PAD >= 0 && x + PAD + PILL <= w && y - PAD >= 0 && y + PAD <= h
    && !(panel && x + PAD + PILL > panel.left && x - PAD < panel.right && y + PAD > panel.top && y - PAD < panel.bottom);
  const tries = [[dx, dy], [-dx, dy], [dx, -dy], [-dx, -dy], [dx * 2, dy], [-dx * 2, dy], [dx * 2, -dy], [-dx * 2, -dy]];
  for (const [ox, oy] of tries) { const point = [from[0] + ox, from[1] + oy]; if (free(point)) return point; }
  // no clear spot near the anchor: the ring goes to the nearest uncovered column of the view, at the default height
  const y = Math.min(Math.max(from[1] + dy, PAD), h - PAD), spots = [];
  if (!panel) spots.push(PAD + 6, w - PAD - PILL);
  else { if (panel.left - PAD - PILL >= PAD) spots.push(panel.left - PAD - PILL); if (panel.right + PAD <= w - PAD - PILL) spots.push(panel.right + PAD + 6); }
  if (!spots.length) return [Math.min(Math.max(from[0] + dx, PAD), Math.max(PAD, w - PAD - PILL)), y];
  spots.sort((a, b) => Math.abs(a - from[0]) - Math.abs(b - from[0]));
  return [spots[0], y];
}
