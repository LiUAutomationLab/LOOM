// One list drives both the keyboard handler and the shortcuts dialog, so they cannot disagree.
// Letter keys that insert a command come from the ribbon map (commandMap.js) and are passed in as `keymap`.
export const SHORTCUTS = [
  { keys: 'Ctrl+K', also: ['Ctrl+Shift+P', 'Ctrl+P'], action: 'palette', label: 'Command palette', text: 'Search commands, features, parameters and models. Ctrl+Shift+P and Ctrl+P work too' },
  { keys: 'Ctrl+S', action: 'save', label: 'Save', text: 'Save the open MT file' },
  { keys: 'Ctrl+O', action: 'open-file', label: 'Open MT file', text: 'Open an MT file from your computer (a file from outside the library opens as a copy in User Library)' },
  { keys: 'Ctrl+,', action: 'preferences', label: 'Preferences', text: 'Open the Preferences window' },
  { keys: '?', action: 'shortcuts', label: 'Keyboard shortcuts', text: 'Show this list' },
  { keys: 'Ctrl+Shift+M', action: 'problems', label: 'Problems', text: 'Open the Problems list: every error and warning of the open model, with fixes. In the code, Ctrl+. applies the fix at the caret and F8 goes to the next problem' },
  { keys: 'F9', action: 'zen', label: 'Zen mode', text: 'Only the model and the view switch: the ribbon, panels, tabs and status bar are put away. F9 or Esc brings them back' },
  { keys: 'Esc', action: 'close', label: 'Close', text: 'Close the palette, a dialog or the start screen' },
  { keys: 'Alt+1', action: 'tab:three', label: 'View: the model', text: 'Show the 3D view (the first button of the view switch in the top bar)' },
  { keys: 'Alt+2', action: 'tab:source', label: 'View: Code', text: 'Show the code' },
  { keys: 'Alt+3', action: 'tab:split', label: 'View: Split', text: 'Code and 3D side by side' },
  { keys: 'Alt+4', action: 'tab:recipe', label: 'View: Nodes', text: 'Show the node modeller' },
  { keys: 'Alt+5', action: 'tab:knowledge', label: 'View: Graph', text: 'Show the knowledge graph' },
  { keys: 'Alt+W', action: 'tab-close', label: 'Close model tab', text: 'Close the open model tab (its X shows when you point at the tab). Ctrl+W closes the browser tab' },
  { keys: 'Alt+PageDown', action: 'tab-next', label: 'Next model tab', text: 'Go to the model tab on the right' },
  { keys: 'Alt+PageUp', action: 'tab-previous', label: 'Previous model tab', text: 'Go to the model tab on the left' },
  { keys: 'Alt+L', action: 'library-toggle', label: 'Show or hide the Model Library', text: 'Show or hide the Model Library on the left' },
  { keys: 'Alt+I', action: 'dock-toggle', label: 'Show or hide the side panel', text: 'Show or hide the side panel on the right (Inspect, Chat ...): the button at the far right of the top bar' },
  { keys: 'Alt+Shift+I', action: 'panel:inspector', label: 'Side panel: Inspect', text: 'Open the side panel on Inspect: the selection, parameters and measurements' },
  { keys: 'Alt+Shift+C', action: 'panel:chat', label: 'Side panel: Chat', text: 'Open the side panel on Chat' },
  { keys: 'Alt+Shift+T', action: 'panel:timeline', label: 'Side panel: History', text: 'Open the side panel on History: earlier snapshots of the file. Problems is Ctrl+Shift+M' },
  // Audit PF-057 (2026-12-08): SolidWorks' rebuild keys. The model rebuilds by itself after each change; Ctrl+Q (Ctrl+B too) reads the file again and rebuilds every feature, as Manage > Compute all
  { keys: 'Ctrl+Q', also: ['Ctrl+B'], action: 'file:reload', label: 'Rebuild all', text: 'Read the MT file again and rebuild every feature (Manage > Compute all). The model already rebuilds by itself after each change' },
  // Audit X-007, PF-039 (2026-12-08): the S bar, a ring of commands at the pointer (ShortcutBar.jsx); S itself under the SolidWorks keys
  { keys: 'Shift+S', action: 'shortcut-bar', label: 'S bar (shortcut ring)', text: 'A ring of commands at the pointer; choose which on the Shortcuts page. With a mouse whose right button has no camera job, a right-drag opens it too (mouse gestures)' },
  { keys: 'F6', action: 'fit', label: 'Fit view', text: 'Fit the model in the 3D view' },
  { keys: '1', action: 'view:front', label: 'Front view', text: 'Camera looks at the front' },
  { keys: '2', action: 'view:right', label: 'Right view', text: 'Camera looks at the right side' },
  { keys: '3', action: 'view:top', label: 'Top view', text: 'Camera looks down' },
  { keys: '4', action: 'view:iso', label: 'Isometric view', text: 'The default three-quarter view' },
  // Audit PF-019 (2026-12-08): SolidWorks' key; 8 too, beside the view keys, for a browser that keeps Ctrl+8 for its tabs
  { keys: 'Ctrl+8', also: ['8'], action: 'view:normal-to', label: 'Normal To', text: 'Look straight at the flat face picked, or the sketch or plane selected in the Browser. Press again to look from the other side' },
  { keys: 'Alt+H', action: 'visibility:hide', label: 'Hide body', text: 'Hide the selected body so you can see or sketch on the others. Right-click a body for the same' },
  { keys: 'Alt+Shift+H', action: 'visibility:others', label: 'Hide other bodies', text: 'Show only the selected body' },
  { keys: 'Alt+G', action: 'visibility:ghost', label: 'Fade other bodies', text: 'Draw every body but the selected one see-through' },
  { keys: 'V', action: 'visibility:toggle', label: 'Show or hide body', text: 'Hide the selected body, or show every hidden body when nothing is selected' },
  { keys: 'Alt+Shift+A', action: 'visibility:all', label: 'Show all bodies', text: 'Bring back every hidden or faded body' },
  { keys: 'Shift+B', action: 'pickmode:body', label: 'Pick mode: Bodies', text: 'A click in the 3D view selects a body' },
  { keys: 'Shift+F', action: 'pickmode:face', label: 'Pick mode: Faces', text: 'A click picks a face (SolidWorks: X; here X is Mirror)' },
  { keys: 'Shift+E', action: 'pickmode:edge', label: 'Pick mode: Edges', text: 'A click picks an edge (SolidWorks: E; here E is Extrude)' },
  { keys: 'Shift+V', action: 'pickmode:vertex', label: 'Pick mode: Corners', text: 'A click picks a corner (SolidWorks: V; here V shows or hides a body)' },
  { keys: 'Shift+A', action: 'pickmode:all', label: 'Pick mode: All', text: 'A click picks a corner, edge or face, whichever is under the pointer' },
  { keys: 'F5', action: 'pickmode:step', label: 'Pick mode: next', text: 'Step through Bodies, Faces, Edges, Corners, All' },
  { keys: 'F7', action: 'pickmode:toggle', label: 'Pick mode: filters off or on', text: 'Switch between Bodies and the last face, edge or corner mode' },
  { keys: 'F2', action: 'rename-module', label: 'Rename feature', text: 'Rename the selected feature in the Browser' },
  { keys: 'Delete', action: 'delete-module', label: 'Delete feature', text: 'Delete the selected feature in the Browser' },
];

import { keyBelongsToField } from './keybindings.js';

const editable = (target, key) => keyBelongsToField(target, key) || (key === ' ' && target && ['INPUT', 'SELECT', 'BUTTON'].includes(target.tagName));

// The shortcut action for a keydown event, or null. Plain keys are ignored while typing in a field.
// `keymap` maps a lowercase letter to an action, for example { e: 'insert:Geometry.Solids.ExtrudedProfile' }.
export function shortcutAction(event, keymap = {}) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') return 'palette';
  if (event.ctrlKey || event.metaKey || event.altKey || editable(event.target, event.key)) return null;
  if (event.key === '?') return 'shortcuts';
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
  const row = SHORTCUTS.find(item => !item.keys.includes('+') && item.keys !== 'Esc' && item.keys.toLowerCase() === key.toLowerCase());
  if (row) return row.action;
  return event.shiftKey ? null : keymap[key] || null;
}
