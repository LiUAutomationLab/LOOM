// Pure helpers for panels the user can resize by dragging an edge. No React, no DOM, so they can be tested alone.

export const clampSize = (value, min, max) => Math.min(max, Math.max(min, Math.round(value)));

// A remembered width, or `fallback` when nothing usable is stored (missing, not a number, or outside min..max).
export function readSize(storage, key, fallback, min, max) {
  try {
    const raw = storage?.getItem(key);
    if (raw === null || raw === undefined || raw === '') return fallback;
    const saved = Number(raw);
    return Number.isFinite(saved) && saved >= min && saved <= max ? saved : fallback;
  } catch { return fallback; }
}

export function saveSize(storage, key, value) {
  try { storage?.setItem(key, String(value)); } catch { /* the width just is not remembered */ }
}

// The width after a drag. `direction` is 1 when the handle is on the panel's right edge (moving right grows it)
// and -1 when it is on the left edge (moving left grows it, as for a panel docked on the right).
export const draggedSize = (start, startX, nowX, direction, min, max) => clampSize(start + (nowX - startX) * direction, min, max);

const STEP = 16, BIG_STEP = 64;

// The width after an arrow key, or null for any other key. Home and End go to the limits.
export function keyedSize(current, key, direction, min, max, shift = false) {
  const step = (shift ? BIG_STEP : STEP) * direction;
  if (key === 'ArrowRight') return clampSize(current + step, min, max);
  if (key === 'ArrowLeft') return clampSize(current - step, min, max);
  if (key === 'End') return direction > 0 ? max : min;
  return null;
}

// The largest width worth offering: the panel's own cap, but never more than `share` of the window.
export const limitFor = (max, windowWidth, share = 0.6) => Math.max(1, Math.min(max, Math.floor(windowWidth * share)));
