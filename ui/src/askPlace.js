// Where the "Ask about this part" bar goes: above the menu it belongs to, over none of its rows (user, 2026-12-13).
const OVERHANG = 22, GAP = 6, EDGE = 8;      // px past each side of the menu, between bar and menu, and to the edge of the window

/** {left, top, width} of the bar; `menuTop`/`menuMax`: where the menu moves to and how tall it may then be, or null when it can stay. */
export function askPlace(menu, height, view) {
  const width = Math.min(menu.width + 2 * OVERHANG, view.w - 2 * EDGE);
  const left = Math.max(EDGE, Math.min(menu.left - OVERHANG, view.w - EDGE - width));
  const top = Math.max(EDGE, menu.top - GAP - height), room = top + height + GAP;
  const moved = room > menu.top;
  return { left, top, width, menuTop: moved ? room : null, menuMax: moved ? view.h - EDGE - room : null };
}
