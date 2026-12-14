// A workspace (and tab) asked for before the ribbon that should show it exists: a new model starts on Design > Sketch, but its ribbon mounts
// only when its tab opens. The request is told to the ribbons there now (mt-choose-workspace) and kept for the next ribbon to mount, which takes
// it. Before, the event was sent 700 ms after Create, a guess at when the new ribbon had mounted: a fixed wait on every new file, and too early
// when the first build was slow.
let pending = null;
const KEEP_MS = 30000;   // a ribbon that mounts much later is not this request's

export function chooseWorkspace(detail, target = typeof window === 'undefined' ? null : window) {
  pending = { detail, at: Date.now() };
  target?.dispatchEvent(new CustomEvent('mt-choose-workspace', { detail }));
}

// The request kept for a ribbon that has just mounted, once: null when there is none, or it is too old.
export function takeWorkspaceRequest(now = Date.now()) {
  const found = pending;
  pending = null;
  return found && now - found.at <= KEEP_MS ? found.detail : null;
}
