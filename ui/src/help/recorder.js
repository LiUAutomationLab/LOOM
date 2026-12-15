// What the help bot knows about the last few minutes, so a bug report can say how you got there.
//
// - The trail of recent steps stays in this page's memory only (the last 60: actions, workspace changes, errors) and leaves
//   it only inside a report you choose to save, where you see it first.
// - Signals are counts of errors and friction (the same error twice, an undo right after a command). They are sent to this
//   computer's feedback folder only when "Record errors to improve LOOM" is on in Preferences, Assistant.
// - Never recorded: what you type in the Chat or the code, model text, file contents, chat questions. The names of files, bodies and features you
//   open or pick are (a report that says "opened the part" without which body was picked and which file came up has to be reproduced by guessing:
//   report 20261213-b7e1ffe6, 2026-12-13).
import { getSetting } from '../settings.js';

const MAX = 60;
const trail = [];
const errors = [];
let pending = [];
let lastAction = null;
const listeners = new Set();
const frictionListeners = new Set();   // the helper's opt-in "you seem stuck" (HelpBot.jsx): told on this page only, never sent
const clock = () => new Date().toTimeString().slice(0, 8);

function changed() { listeners.forEach(listener => listener()); }

/** Note a step. `what` must be an id or a short label, never free text the person typed. */
export function record(kind, what) {
  const row = { t: clock(), kind, what: String(what || '').slice(0, 160) };
  trail.push(row);
  if (trail.length > MAX) trail.shift();
  if (kind === 'action') lastAction = { what: row.what, at: Date.now() };
  changed();
}

/** Strip anything after the command id: `agent:ask:<question>` keeps only `agent:ask`. */
export function actionId(action) {
  const text = String(action || '');
  return /^(agent:(ask|draft)):/.test(text) ? text.replace(/^(agent:(ask|draft)):.*$/, '$1') : text.slice(0, 80);
}

function signal(kind, message, where) {
  if (!getSetting('assistant.recording')) return;
  pending.push({ kind, message: String(message).slice(0, 240), where: where || currentWorkspace() });
}

function currentWorkspace() { return document.querySelector('.ribbon[data-space]')?.dataset.space || ''; }

/** An error was shown to the person (a notice, a failed request, an uncaught exception). */
export function recordError(message, source = 'notice') {
  const text = String(message || '').split('\n')[0].slice(0, 300);
  if (!text) return;
  const now = Date.now();
  const repeat = errors.find(row => row.text === text && now - row.at < 120_000);
  errors.push({ text, at: now, source });
  if (errors.length > 20) errors.shift();
  record('error', text);
  signal('error', text);
  if (repeat) { signal('friction', `Same error twice: ${text}`); frictionListeners.forEach(listener => listener({ kind: 'error', error: text })); }
  changed();
}

/** Undo within three seconds of a command is a sign the command did not do what was expected. */
export function recordUndo() {
  if (lastAction && Date.now() - lastAction.at < 3000) { signal('friction', `Undo right after ${lastAction.what}`); const what = lastAction.what; frictionListeners.forEach(listener => listener({ kind: 'undo', what })); }
  record('action', 'undo');
}

let picked = null;
/** What is picked in the 3D view now ({label, made}, or null): `made` is the features its body went through, newest first. Noted once per pick. */
export function notePick(next) {
  const label = next?.label || '';
  if (label === (picked?.label || '')) { picked = next; return; }
  picked = next;
  if (label) record('pick', label);
}
export const currentPick = () => picked;

export const recentTrail = () => trail.slice();
export const recentErrors = () => errors.slice().reverse().map(row => row.text);
export const lastError = () => errors[errors.length - 1]?.text || '';
export function subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); }
/** Hear about friction (the same error twice, an undo right after a command) on this page; returns the unsubscribe. */
export function onFriction(listener) { frictionListeners.add(listener); return () => frictionListeners.delete(listener); }

let started = false;
/** Hook the page once: uncaught errors, workspace changes, and the batch that sends signals every half minute. */
export function startRecorder(send) {
  if (started) return;
  started = true;
  window.addEventListener('error', event => recordError(event.message || 'Script error', 'script'));
  window.addEventListener('unhandledrejection', event => recordError(event.reason?.message || String(event.reason || 'Unhandled promise rejection'), 'promise'));
  let workspace = '';
  window.addEventListener('mt-workspace-change', event => { const next = event.detail?.space; if (next && next !== workspace) { workspace = next; record('workspace', next); } });   // only real changes: Agentic commands re-announce their workspace
  window.addEventListener('mt-open-model', event => { if (event.detail?.path) record('open', event.detail.path); });
  window.addEventListener('click', event => {   // a command of a right-click menu in the 3D view: it goes to its handler, past runAction
    const item = event.target?.closest?.('.scene-context-menu [role="menuitem"]');
    if (item) record('menu', item.textContent.trim().slice(0, 60));
  }, true);
  window.addEventListener('keydown', event => { if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z' && !event.shiftKey) recordUndo(); }, true);
  window.setInterval(() => {
    if (!pending.length) return;
    const batch = pending; pending = [];
    send(batch).catch(() => {});
  }, 30_000);
}
