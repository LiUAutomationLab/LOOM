// Whether the Browser starts open in a workspace (BrowserTree.jsx `collapsed`), kept apart so the tests run it without React.
// The workspaces that have a tab of their own in the Browser (workspaceTabs.js): it starts open in them, on that tab.
export const WORKSPACE_TABS = new Set(['robotics', 'simulation', 'optimise']);

// Where the Browser starts open (see `collapsed` in BrowserTree): the workspaces that model and check parts, and those with a tab of their own.
export const BROWSER_OPEN_IN = new Set(['design', 'analysis', 'review']);
export const browserOpenKey = space => (BROWSER_OPEN_IN.has(space) ? 'mt-browser-open' : `mt-browser-open:${space}`);
export function browserFolded(space, store = globalThis.localStorage) {
  try { const saved = store?.getItem(browserOpenKey(space)); if (saved === '0' || saved === '1') return saved === '0'; } catch { /* not readable */ }
  return !(BROWSER_OPEN_IN.has(space) || WORKSPACE_TABS.has(space));
}
