// Audit SK-089 (2026-12-08): the helper's face sat in the view over the model and the panels while a feature panel or a sketch was open.
// While one is, he steps out (hidden; his window, if open, stays); he is back as soon as it closes. Pure but for the page it reads:
// ui/test-helper-tuck.mjs.
// a sketch, or a feature panel docked in the 3D view's slot (DockedPanel.jsx portals the panel into .feature-slot)
export const TUCK_SELECTOR = '.sketch-editor, .feature-slot > *';
export const helperTucked = (root = globalThis.document) => Boolean(root?.querySelector?.(TUCK_SELECTOR));

/** How big the helper is drawn (px wide; 15% smaller than before: the user, 2026-12-12), and the room he takes with his button's edge. */
export const HELPER_SIZE = 46;
export const HELPER_BOX = { width: HELPER_SIZE + 6, height: Math.round(HELPER_SIZE * 1.2) + 7 };

/** Where the helper stands while a large dialog (Preferences) is open: beside it, at the foot of the window, and there only. He used to step above
 * whichever of its controls lay under him, so every scroll and every section moved him. `boxes` are the open dialogs; null: none of them is large.
 * `hidden`: there is no room beside it, so he waits until it closes. */
export function besideDialog(boxes, view, box = HELPER_BOX) {
  const large = boxes.filter(r => r.width >= view.width * 0.5 && r.height > 0);
  if (!large.length) return null;
  const edge = Math.max(...large.map(r => r.right)), free = view.width - edge;
  return { right: Math.max(8, Math.round(free - box.width - 10)), bottom: 30, hidden: free < box.width + 14 };
}

// The launcher's style: hidden while tucked away (unless his window is open), faded and click-through while a pick is going on (as before).
export function launcherStyle({ tucked = false, inert = false, open = false } = {}) {
  if (open) return null;
  if (tucked) return { visibility: 'hidden', pointerEvents: 'none' };
  return inert ? { pointerEvents: 'none', opacity: 0.4 } : null;
}
