// What a ribbon action, or a key bound to it, does. Components listen for the events; nothing here edits a model.
//   fit, view:<name>      move the 3D camera              -> mt-view-command (the 3D view)
//   parameters[:tab]      open the Parameters dialog       -> mt-open-parameters (the Browser tree)
//   inspect:*, export:*   properties, interference, files  -> mt-action (the open model's workspace)
//   opt:<command>         Optimise ribbon commands         -> mt-opt-command (the Optimise screen)
//   forming:<tab>         dieless folding study dialog     -> mt-forming (the app)
//   flight:<command>      throw the model as a glider      -> mt-flight (the app)
//   motion:<command>      rigid-body drop and joint sweep  -> mt-motion (the app)
//   robot:<page>[:<option>] a page of the Robotics panel     -> mt-robotics (the app)
//   sketch:<command>      new sketch, drawing tools, finish -> mt-sketch-command (the model workspace and the sketch editor)
//   theme, preferences, shortcuts                          -> mt-action (the app)
//   setting:<id>          toggle a true/false setting;  projection / style:<name> change Graphics settings
import { getSetting, getValues, setValues, updateSetting } from './settings.js';
import { lightAction } from './lighting.js';
import { actionId, record } from './help/recorder.js';
import { startLightAim } from './lightAim.js';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

export function runAction(action, target) {   // target: what a ribbon button names beside its action, such as the output a Preview opens on
  record('action', actionId(action));   // the help bot's trail of recent steps: the command id only
  if (action.startsWith('visibility:')) { fire('mt-visibility', { kind: action.slice(11) }); return; }   // hide, others, ghost, all: the open model's 3D view
  if (action.startsWith('help:')) {   // Oscar: open, report a problem, suggest an idea
    if (getSetting('assistant.helpBot') === false) { window.__mtHelpPending = { command: action.slice(5) }; updateSetting('assistant.helpBot', true); return; }   // hidden: show the helper, who takes the command when mounted
    fire('mt-help', { command: action.slice(5) }); return;
  }
  if (action === 'shortcut-bar') { fire('mt-shortcut-bar', { mode: 'part' }); return; }   // the S bar at the pointer (ShortcutBar.jsx, audit X-007)
  if (action === 'fit' || action.startsWith('view:')) { fire('mt-view-command', { action }); return; }
  if (action === 'explore:gallery') { fire('mt-open-gallery', {}); return; }   // Review > What if > Gallery: the variants as pictures (VariantGallery.jsx)
  if (action === 'parameters' || action.startsWith('parameters:')) { fire('mt-open-parameters', { tab: action.split(':')[1] || 'parameters' }); return; }
  if (action.startsWith('sketch:')) { fire('mt-sketch-command', { command: action.slice(7) }); return; }   // the sketch editor, or the model workspace to begin one
  if (action.startsWith('camera:')) { fire('mt-camera-command', { command: action.slice(7) }); return; }   // the Robotics camera vision
  if (action.startsWith('twin:')) { fire('mt-twin-command', { command: action.slice(5) }); return; }   // the Robotics digital twin
  if (action.startsWith('robot:')) { fire('mt-robotics', { command: action.slice(6) }); return; }   // the Robotics panel: one page per button (robotics/pages.js)
  if (action.startsWith('opt:')) { fire('mt-opt-command', { command: action.slice(4) }); return; }   // the Optimise screen handles these
  if (action.startsWith('forming:')) { fire('mt-forming', { tab: action.slice(8) }); return; }   // the dieless folding study dialog
  if (action === 'frame:check' || action === 'solid:check' || action === 'thermal:check' || action === 'thermal-stress:check' || action === 'heat-over-time:check' || action === 'large:check' || action === 'buckling:check') { fire('mt-frame-check', { kind: action.split(':')[0] }); return; }   // Simulation > Strength and heat > Frame check, Solid stress, Thermal (audit SIM-002, SIM-042, SIM-043)
  if (action === 'fatigue:check') { window.mtFatigueNext = true; fire('mt-frame-check', { kind: 'solid' }); return; }   // Simulation > Fatigue: Solid stress with a repeated load (audit SIM-044)
  if (action.startsWith('flight:')) { fire('mt-flight', { command: action.slice(7) }); return; }   // Simulation > Flight: the example model and the flight panel
  if (action.startsWith('motion:')) { fire('mt-motion', { command: action.slice(7) }); return; }   // Simulation: Kinematics and Dynamics, their panels
  if (action === 'sheet:flatten') { fire('mt-sheet-flatten', {}); return; }   // Sheet > Flatten: the open model's 3D view shows its sheet parts flat (audit SM-005)
  if (action.startsWith('sheet-tools:')) { fire('mt-sheet-tools', { command: action.slice(12) }); return; }   // Sheet > Tool catalogue: the forming-tools drawer
  if (action.startsWith('materials:')) { fire('mt-materials', { command: action.slice(10) }); return; }   // the Materials workspace: browse, import, clear
  if (action.startsWith('learn:')) { fire('mt-learn', { page: action.slice(6) }); return; }   // the Learn panel: tutorials and the GitHub page
  if (action.startsWith('workspace:')) { fire('mt-workspace-change', { space: action.slice(10) }); return; }
  if (action.startsWith('goto:')) { const [space, tab] = action.slice(5).split(':'); fire('mt-choose-workspace', { space, tab }); return; }   // another workspace, on one of its tabs (a ribbon button that opens another workspace's tab)
  if (action === 'render:open') { fire('mt-workspace-change', { space: 'design' }); window.setTimeout(() => fire('mt-view-command', { action: 'view:studio-render' }), 600); return; }   // the Render panel needs the 3D view: from Documents, go to Design first
  if (action.startsWith('agentic:diagrams')) { runAction('docs:' + action.slice(8)); return; }   // moved to Documents (2026-12-08)
  if (action === 'agentic:missions') { runAction('agentic:proposals:tree'); return; }   // the tree view of Proposals (2026-12-13)
  if (action.startsWith('agentic:')) {   // the Agentic workspace's own tabs: remembered first, so a screen that opens now starts on it
    const [tab, command = ''] = action.slice(8).split(':'); try { window.localStorage.setItem('mt-agentic.tab', tab); } catch { /* not remembered */ }
    const at = Date.now();
    window.__mtAgenticPending = { tab, command, at };   // kept for a workspace that is not on screen yet: it takes it when it shows (audit AW-016)
    fire('mt-workspace-change', { space: 'agentic' }); fire('mt-agentic', { tab, command, at }); return;
  }
  if (action === 'feedback' || action.startsWith('feedback:')) { runAction('agentic:' + action); return; }   // Agentic > Feedback (back from Learn 2026-12-17: agents write most reports)
  if (action === 'docs:new' || action.startsWith('docs:new:')) { fire('mt-docs-new', { kind: action.slice(9) }); return; }   // the New document window (documents/NewDocument.jsx)
  if (action.startsWith('docs:add:')) { fire('mt-workspace-change', { space: 'documents' }); fire('mt-docs-add', { what: action.slice(9), at: Date.now() }); return; }   // an Add button: a line written into the open document (documents/addUnit.js)
  if (action.startsWith('docs:')) {   // the Documents workspace's pages: library, read, write, requirements, drawing
    const [page, command = ''] = action.slice(5).split(':'); try { window.localStorage.setItem('mt-docs.page', page); } catch { /* not remembered */ }
    fire('mt-workspace-change', { space: 'documents' }); fire('mt-docs', { page, command, at: Date.now() }); return;
  }
  if (action.startsWith('agent:')) { const [, mode, ...rest] = action.split(':'); fire('mt-chat-command', { mode, text: rest.join(':'), at: Date.now() }); return; }   // the Agentic workspace: open the chat, ask, or draft
  if (action.startsWith('light:')) { const change = lightAction(getValues(), action.slice(6)); if (change) setValues({ ...getValues(), ...change }); return; }   // Review > View > Light (lighting.js)
  if (action.startsWith('run:')) { const [, command, ...rest] = action.split(':'); fire('mt-run-command', { command, params: rest.length ? JSON.parse(rest.join(':')) : {} }); return; }   // an engine command on the open model
  if (action === 'light:aim') { startLightAim(); return; }   // pick a face, the key light aims a highlight at it (lightAim.js)
  if (action.startsWith('module:')) { fire('mt-module-key', { action: action.slice(7) }); return; }   // edit / delete the feature selected in the Browser
  if (action.startsWith('file:')) { fire('mt-file-action', { action: action.slice(5) }); return; }   // reload (rebuild) the open MT file
  if (action.startsWith('browser:')) { fire('mt-browser-section', { section: action.slice(8) }); return; }   // open a Browser section
  if (action.startsWith('setting:')) { const id = action.slice(8); updateSetting(id, !getSetting(id)); return; }
  if (action === 'projection') { updateSetting('graphics.projection', getSetting('graphics.projection') === 'perspective' ? 'orthographic' : 'perspective'); return; }
  if (action === 'dimensions') { const modes = ['none', 'feature', 'all', 'drawing'], next = modes[(modes.indexOf(getSetting('graphics.dimensions')) + 1) % modes.length]; updateSetting('graphics.dimensions', next); return; }      // DM-103
  if (action.startsWith('dimensions:')) { updateSetting('graphics.dimensions', action.slice(11)); return; }
  if (action.startsWith('style:')) { updateSetting('graphics.visualStyle', action.slice(6)); return; }
  fire('mt-action', target ? { action, target } : { action });
}

// The download address of an export; the server answers with the file.
export function exportUrl(path, format, extra = {}) {
  const query = new URLSearchParams({ path, format, ...extra });
  return `/api/library/export?${query}`;
}

// Actions the 3D view handles; they only make sense on the 3D tab.
export const isViewAction = action => action === 'fit' || action.startsWith('view:');
