// A workspace's own tab in the Browser (BrowserTree.jsx, the user's choice C, 2026-12-19): the same Browser panel in every workspace, with a tab
// for the workspace beside the model's where the workspace has a tree (Robotics: the robot cell, with each robot's joints and poses, then targets, programs, sensors).
// The workspace publishes what its tab shows; the Browser draws it with its own sections, colours, search, menus and pin.
//
// A tab: { label, name, chip, status, sections: [{ key, label, icon, tone, count? (false: none shown), empty?, detail?, rows: [row], sections?: [section] }] }
// A row: { key, label, detail?, icon?, tone?, mark?: 'good'|'bad', active?, title?, onPick?, ids? (bodies a click also selects in 3D), menu?: [SceneMenu items with run()], eye?: { shown, toggle } }
// icon: a lucide icon name (SceneMenu ICONS or WORKSPACE_ICONS in BrowserTree); tone: a kind colour key of browserColours.js.
//
// Or a tab of controls, not rows: { label, icon, host } (Simulation: Motion). The Browser then gives `host` an empty element of the Browser on screen to
// draw in (a portal), and null when the tab or the Browser is closed.
//
// In every workspace the model's own tab is on the left, named after what is open (Assembly or Part) with its icon, and the workspace's tab on the right (2026-12-24).
import { useSyncExternalStore } from 'react';
import { browserOpenKey } from './browserOpen.js';

export { WORKSPACE_TABS } from './browserOpen.js';   // the workspaces that have a tab: the Browser starts open in them, on that tab

const tabs = new Map(), listeners = new Set();
const tell = () => listeners.forEach(listener => listener());

export function publishWorkspaceTab(space, tab) {
  if (tab) tabs.set(space, tab); else tabs.delete(space);
  tell();
}

/** Open the Browser on the workspace's own tab, also when the 3D view is only about to open. */
export function showWorkspaceTab(space) {
  try { localStorage.setItem(browserOpenKey(space), '1'); localStorage.setItem(`mt-browser-tab:${space}`, 'workspace'); } catch { /* not remembered */ }
  window.dispatchEvent(new CustomEvent('mt-browser-show', { detail: { space } }));
}

export function workspaceTabOf(space) { return tabs.get(space) || null; }

const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };
export function useWorkspaceTab(space) { return useSyncExternalStore(subscribe, () => tabs.get(space) || null); }
