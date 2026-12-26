// Which ribbon tabs are hidden (the + menu beside the tabs). Kept per browser; a workspace always keeps at least one tab.
const KEY = 'mt-ribbon-hidden-tabs';

export function readHiddenTabs(storage) {
  try { const value = JSON.parse(storage?.getItem(KEY) || '[]'); return Array.isArray(value) ? value.filter(item => typeof item === 'string') : []; } catch { return []; }
}

export function saveHiddenTabs(storage, hidden) {
  try { if (hidden.length) storage?.setItem(KEY, JSON.stringify(hidden)); else storage?.removeItem(KEY); } catch { /* private window: not remembered */ }
}

/** The tab asked for before a ribbon was up (window.mtRibbonNext), if this ribbon takes it: a model's ribbon takes any; a page's own ribbon
 *  (home) only one of its workspace's tabs. So UR monitor and Camera open on the tab their button was on, not on Robot (audit ROB-006). */
export const askedTab = (home, asked, workspaces) => (asked && (!home || workspaces.find(item => item.id === home)?.tabs.includes(asked)) ? asked : null);

export const visibleTabs = (tabs, hidden = []) => { const shown = tabs.filter(tab => !hidden.includes(tab.id)); return shown.length ? shown : tabs.slice(0, 1); };

