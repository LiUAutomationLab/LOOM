// Pure helpers for dialogs the user can move by their title bar. No React, no DOM, so they can be tested alone.

const KEEP = 80;   // how many pixels of a dialog must stay on screen so it can always be grabbed again

// The offset (from where the dialog is centred) after clamping, so the dialog never leaves the window.
// `home` is the dialog's rectangle at offset 0: { left, top, width, height }.
export function clampOffset(offset, home, viewport) {
  const minX = KEEP - (home.left + home.width), maxX = viewport.width - KEEP - home.left;
  const minY = -home.top, maxY = viewport.height - 40 - home.top;   // the title bar stays below the top edge and above the bottom
  const clamp = (value, lo, hi) => Math.round(Math.min(Math.max(value, lo), Math.max(lo, hi)));
  return { x: clamp(offset.x, minX, maxX), y: clamp(offset.y, minY, maxY) };
}

export const draggedOffset = (start, from, to) => ({ x: start.x + (to.x - from.x), y: start.y + (to.y - from.y) });

const keyFor = name => `mt-dialog-${name}`;

export function readOffset(storage, name) {
  try {
    const parsed = JSON.parse(storage?.getItem(keyFor(name)) ?? 'null');
    return parsed && Number.isFinite(parsed.x) && Number.isFinite(parsed.y) ? { x: parsed.x, y: parsed.y } : null;
  } catch { return null; }
}

export function saveOffset(storage, name, offset) {
  try {
    if (offset.x === 0 && offset.y === 0) storage?.removeItem(keyFor(name));
    else storage?.setItem(keyFor(name), JSON.stringify(offset));
  } catch { /* the position just is not remembered */ }
}

// ---- Resizing: drag an edge or a corner of a dialog. A dialog sits centred in the window with a translate offset, so growing it by
// `change` pixels on one side would also push the other side out by the same amount; the offset is moved by half of that change so
// the side you are not dragging stays where it is.
export const EDGES = ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw'];

// start: { width, height, x, y } (x and y the offset); edge: one of EDGES; delta: pointer movement; limits: { minWidth, minHeight, maxWidth, maxHeight }.
export function resizedBox(start, edge, delta, limits) {
  const clamp = (value, lo, hi) => Math.min(Math.max(value, lo), Math.max(lo, hi));
  let { width, height, x, y } = start;
  if (edge.includes('e')) { width = clamp(start.width + delta.x, limits.minWidth, limits.maxWidth); x = start.x + (width - start.width) / 2; }
  if (edge.includes('w')) { width = clamp(start.width - delta.x, limits.minWidth, limits.maxWidth); x = start.x - (width - start.width) / 2; }
  if (edge.includes('s')) { height = clamp(start.height + delta.y, limits.minHeight, limits.maxHeight); y = start.y + (height - start.height) / 2; }
  if (edge.includes('n')) { height = clamp(start.height - delta.y, limits.minHeight, limits.maxHeight); y = start.y - (height - start.height) / 2; }
  return { width: Math.round(width), height: Math.round(height), x: Math.round(x), y: Math.round(y) };
}

// How small and how large a dialog may be made in a window: never smaller than something usable, never bigger than the window.
export const sizeLimits = viewport => ({
  minWidth: Math.min(300, viewport.width - 24), minHeight: Math.min(200, viewport.height - 24),
  maxWidth: viewport.width - 24, maxHeight: viewport.height - 24,
});

const sizeKey = name => `mt-dialog-size-${name}`;

export function readSize(storage, name) {
  try {
    const parsed = JSON.parse(storage?.getItem(sizeKey(name)) ?? 'null');
    return parsed && Number.isFinite(parsed.width) && Number.isFinite(parsed.height) && parsed.width > 0 && parsed.height > 0 ? { width: parsed.width, height: parsed.height } : null;
  } catch { return null; }
}

export function saveSize(storage, name, size) {
  try {
    if (!size) storage?.removeItem(sizeKey(name));
    else storage?.setItem(sizeKey(name), JSON.stringify({ width: size.width, height: size.height }));
  } catch { /* the size just is not remembered */ }
}
