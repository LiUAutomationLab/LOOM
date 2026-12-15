// Where a sub-menu goes so that all of it can be reached. The sub-menu opens beside its row at the row's height; opened low on the screen (a right-click in the lower half of the
// sketch, then Quick snaps) it ran past the bottom and its last rows, the "Only <snap>" ones, could not be reached (found in a browser pass, 2026-11-20).
// `box` is the sub-menu's rectangle as drawn, `win` the window's size. Returns how far to move it up (dy >= 0), whether to open to the left of the row instead (flip),
// and the tallest it may be (maxHeight; it scrolls inside that).
export function submenuFit(box, win, gap = 4) {
  const room = Math.max(60, win.h - 2 * gap), height = Math.min(box.bottom - box.top, room);
  const bottom = box.top + height;
  const dy = bottom > win.h - gap ? Math.min(box.top - gap, bottom - (win.h - gap)) : 0;
  return { dy: Math.max(0, dy), flip: box.right > win.w - gap, maxHeight: room };
}

// The same for a sub-menu of a menu that scrolls: its place on the window, beside `menu` at the height of its row.
export function submenuOnWindow(box, row, menu, win, gap = 4) {
  const width = box.right - box.left, height = Math.min(box.bottom - box.top, Math.max(60, win.h - 2 * gap));
  const beside = menu.right + 2 + width > win.w - gap ? menu.left - 2 - width : menu.right + 2;
  return { left: Math.max(gap, beside), top: Math.max(gap, Math.min(row.top - 4, win.h - gap - height)) };
}

// Where a right-click menu goes so that all of it is on the screen (Audit PF-018, 2026-12-08: the face menu ran off the top and bottom of the window).
// `box` is the menu's rectangle as first drawn at the pointer, `win` the window's size. Returns the top and left to move it to (null: it stays) and,
// for a menu taller than the window, the tallest it may be (it scrolls inside that; null: no cap).
export function menuFit(box, win, gap = 4) {
  const room = Math.max(60, win.h - 2 * gap), height = box.bottom - box.top, width = box.right - box.left;
  const tall = height > room;
  const top = tall ? gap : box.bottom > win.h - gap ? Math.max(gap, win.h - height - gap) : box.top < gap ? gap : null;
  const left = box.right > win.w - gap ? Math.max(gap, win.w - width - gap) : box.left < gap ? gap : null;
  return { top, left, maxHeight: tall ? room : null };
}
