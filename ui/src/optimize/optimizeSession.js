/* What the Optimise page shows for a model, kept outside the page (OPT-015): "Show in 3D" and other layout changes mount the page again, and the
   selected design, the view, the preview and the decision weights must not be lost then. Lives for the session, per model path. */
const kept = new Map();

export function sessionOf(path) { return kept.get(path) || {}; }
export function keepSession(path, change) { kept.set(path, { ...sessionOf(path), ...change }); }
export function forgetSession(path) { kept.delete(path); }

/** The preview last sent to the 3D view (detail of mt-design-preview), so a 3D view that opens later can draw it at once. */
let lastPreview = null;
if (typeof window !== 'undefined') window.addEventListener('mt-design-preview', event => { lastPreview = event.detail || null; });   // whoever sent it (Optimise, the gallery)
export function sendPreview(detail) {
  window.dispatchEvent(new CustomEvent('mt-design-preview', { detail }));
}
export const currentPreview = () => lastPreview;
