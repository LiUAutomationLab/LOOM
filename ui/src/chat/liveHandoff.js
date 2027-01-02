// A new part the Chat hands to the live build while the open file already holds a model (chat/agent.py _hand_to_builder `new_file`): it is
// built in a new file beside that one, so the open model is never built over. The file is made here and opened; the Chat panel of the new
// file takes the waiting task (takeHandoff) and starts the build there, with the conversation it came from.
import { STARTERS } from '../newFileStarters.js';
import { camelName } from './newFlows.js';
import { modelPath } from './livePart.js';
import { isBlankFile, openBlankFile } from '../blankFile.js';

const WAIT_MS = 120_000;   // a task left behind (the new file was not opened) is dropped, never started later by surprise
let waiting = null;

// told to a Chat that is on screen already (an Untitled draft used again); a Chat that opens takes it as it starts
export const leaveHandoff = (task, now = Date.now(), target = globalThis.window) => { waiting = { ...task, at: now }; target?.dispatchEvent?.(new Event('mt-chat-handoff')); };
// The task waiting for `path`, once; null for any other file.
export function takeHandoff(path, now = Date.now()) {
  if (!waiting || waiting.path !== path) return null;
  const task = waiting; waiting = null;
  return now - task.at < WAIT_MS ? task : null;
}

// A build that starts something new begins in the blank draft (blankFile.js): `task` goes to that file's Chat. `project`: where the file goes in the end.
export async function buildInBlank(api, task, { project = '', holds = [] } = {}, target = globalThis.window) {
  const { source_path: path } = await openBlankFile(api, { project, holds: holds.filter(Boolean) }, target);
  leaveHandoff({ ...task, path }, Date.now(), target);
  target.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path, created: true, view: 'split' } }));
  return path;
}
// The build in a blank draft is over and the agent said what it made: the window files it (App.jsx), under the agent's name or one from the request.
export function fileWhenBuilt(live, state, target = globalThis.window) {
  if (!state?.filed || !isBlankFile(live.path)) return false;
  target.dispatchEvent(new CustomEvent('mt-blank-file', { detail: { path: live.path, kind: state.filed.kind, name: state.filed.name || camelName(live.called || '') || camelName(live.task || '') || 'NewModel' } }));
  return true;
}

const handled = new Set();
// A finished run that goes on in a new file does so once, however often its card is drawn again (a tab change, a reload).
export function firstTime(runId, store = globalThis.sessionStorage) {
  const key = `mt-live-onward:${runId}`;
  if (handled.has(runId) || store?.getItem(key)) return false;
  handled.add(runId);
  try { store?.setItem(key, '1'); } catch { /* full or blocked: the set still holds it */ }
  return true;
}

// what the agent is told in the new file, after the person's request (harness/file_kind.py file_start_new opened it)
export const onwardTask = (task, path, kind) => `${String(task || '').slice(0, 1700)}\n\n(LOOM opened ${path.split('/').pop()} for this: a new, empty ${kind} file. Build it here.)`;

export const partSource = (name, kind = 'part') => (STARTERS.find(row => row.id === kind) || STARTERS.find(row => row.id === 'part')).source.replace(/^(\s*MT\s+)[A-Za-z_]\w*/, `$1${name}`);

// Make the new part's (or assembly's) file in `project`, named after the part ("wall hook" is WallHook.mt), or with the next free name when the words give
// none or that name is taken. `fresh`: the project is made with it. Returns its path.
export async function createPartFile(api, project, words = '', kind = 'part', fresh = false) {
  const make = async name => {
    const path = modelPath(project, name);
    const created = await api('/api/library/create', { method: 'POST', body: JSON.stringify({ source_path: path, source: partSource(name, kind), ...(fresh ? { create_project: true } : {}) }) });
    return created.entry?.source_path || path;
  };
  const named = camelName(String(words).split(/,|\b(?:with|for|that|having|which)\b/i)[0]);   // what it is, not its features: WallHookPlate
  if (named) {
    try { return await make(named); }
    catch (failure) { if (!/exist|taken|already/i.test(failure.message || '')) throw failure; }
    if (fresh) return createPartFile(api, project, words, kind);   // the project was made meanwhile: the file goes in it
  }
  const free = await api(`/api/library/new-model?project=${encodeURIComponent(project)}`);
  return make(free.name);
}
