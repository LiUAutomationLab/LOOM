/* Which model the Optimise workspace is bound to. Nothing is chosen until the user chooses: opening the screen never attaches to the
   model that happens to be open. The choice lives for the session (module memory, mirrored in sessionStorage so a reload keeps it). */
const KEY = 'mt-optimise-target';
let current = null;
try { current = sessionStorage.getItem(KEY) || null; } catch { /* storage may be blocked */ }
const listeners = new Set();

export const optimiseTarget = () => current;
export function setOptimiseTarget(path) {
  current = path || null;
  try { if (current) sessionStorage.setItem(KEY, current); else sessionStorage.removeItem(KEY); } catch { /* nothing to keep */ }
  listeners.forEach(fn => fn(current));
}
export function subscribeOptimiseTarget(fn) { listeners.add(fn); return () => listeners.delete(fn); }

/* A sweep's "To a study" (Review > What if, OPT-045): the sweep's model becomes the study's model, Optimise comes forward, and the study page
   takes the sweep once it has loaded (it may not be on screen when the event fires). */
let pendingSweep = null;
if (typeof window !== 'undefined') window.addEventListener('mt-optimise-from-sweep', event => {
  if (!event.detail?.path) return;
  pendingSweep = event.detail;
  setOptimiseTarget(event.detail.path);
  window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'optimise' } }));
  window.dispatchEvent(new CustomEvent('mt-optimise-sweep-ready'));
});
export function takePendingSweep(path) {
  if (!pendingSweep || pendingSweep.path !== path) return null;
  const sweep = pendingSweep;
  pendingSweep = null;
  return sweep;
}

// Declarations (kind Definition) and Interfaces say what a thing is and are never built, so a study cannot run on one.
const NOT_BUILT = new Set(['Definition', 'Interface']);

/** Library models matching a search: name, project and path are all searched, every word must match. */
export function filterModels(entries, query) {
  const words = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
  return (entries || []).filter(e => e.source_path && e.source_path.endsWith('.mt') && !NOT_BUILT.has(e.kind)).filter(e => {
    const hay = `${e.name || ''} ${e.project || ''} ${e.source_path}`.toLowerCase();
    return words.every(w => hay.includes(w));
  });
}
