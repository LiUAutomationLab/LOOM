// Where a floating panel may stand (floatingPanel.jsx): kept apart so the tests can run it without React.
export const HEADER = 40;   // px of the header that must stay on screen
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

/** Where a panel of size `width` may stand: its header on screen, inside the window. */
export function placeWithin(at, width, view = { width: window.innerWidth, height: window.innerHeight }) {
  return { x: Math.round(clamp(at.x, 0, Math.max(0, view.width - Math.min(width, view.width)))), y: Math.round(clamp(at.y, 0, Math.max(0, view.height - HEADER))) };
}

