// Audit SK-089 (2026-12-08): the helper's face sat in the view over the model and the panels while a feature panel or a sketch was open.
// While one is, he steps out (hidden; his window, if open, stays); he is back as soon as it closes. Pure but for the page it reads:
// ui/test-helper-tuck.mjs.
// a sketch, or a feature panel docked in the 3D view's slot (DockedPanel.jsx portals the panel into .feature-slot)
export const TUCK_SELECTOR = '.sketch-editor, .feature-slot > *';
export const helperTucked = (root = globalThis.document) => Boolean(root?.querySelector?.(TUCK_SELECTOR));
// The launcher's style: hidden while tucked away (unless his window is open), faded and click-through while a pick is going on (as before).
export function launcherStyle({ tucked = false, inert = false, open = false } = {}) {
  if (open) return null;
  if (tucked) return { visibility: 'hidden', pointerEvents: 'none' };
  return inert ? { pointerEvents: 'none', opacity: 0.4 } : null;
}
