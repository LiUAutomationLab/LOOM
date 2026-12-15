// Where the text of an info icon goes: under the icon, above it when there is no room below, and always inside the window.
const GAP = 6, EDGE = 8;

export function placeTip(at, box, win) {
  const left = Math.max(EDGE, Math.min(at.left - 8, win.width - box.width - EDGE));
  const below = at.bottom + GAP, above = at.top - GAP - box.height;
  const top = below + box.height <= win.height - EDGE || above < EDGE ? Math.max(EDGE, Math.min(below, win.height - box.height - EDGE)) : above;
  return { left, top };
}
