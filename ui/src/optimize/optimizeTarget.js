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
