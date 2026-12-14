// A feature command and a sketch, one after the other (hands-on pass, 2026-12-08):
//   HS-08  Base flange on an empty part needs a profile and offered no way to make one: the user cancelled, sketched, and started again.
//          The empty Profile row now has "Sketch it now": the panel closes, the sketch starts, and when it is finished the panel opens
//          again with the new sketch as its profile (and plane) and what was typed before.
//   HS-09  A ribbon feature command pressed while a sketch was open opened its panel over the sketch. As SolidWorks does, the sketch is
//          finished first and the command opens after it; a sketch that cannot finish yet (no closed profile) stays open and says why.
// Pure functions; Ribbon.jsx holds the one pending command and ModuleForm.jsx draws the button.
// Tool guide batch I (2026-12-09): Sketch it now on a line, path or curve row (Bead's path, a structural member's lines, a web's edge) fills
// that row only, with the sketch output of its type (constructionInputs.sketchBindings), not every empty profile row.
import { sketchBindings } from './constructionInputs.js';

const PROFILE = /^(ClosedProfile|Profile)$/;
export const SKETCH_FOR_FEATURE = 'mt-sketch-for-feature';   // the panel asks the ribbon to sketch first: detail { class, values }
const FINISH_WAIT_MS = 15000;     // HS-09: the command waits this long for the sketch it finished; one finished later was finished for its own sake
const START_WAIT_MS = 120000;     // HS-08: the sketch must be started within this time of pressing Sketch it now

// The required profile row that nothing in the model can fill (no sketch yet), and that is empty: the row to offer "Sketch it now" on.
export function wantsSketch(row, values = {}, suggestions = []) {
  if (!row?.required || !PROFILE.test(row.type || '') || String(values[row.name] ?? '').trim()) return false;
  const takes = row.type === 'Profile' ? ['Profile', 'ClosedProfile'] : ['ClosedProfile'];
  return !suggestions.some(item => takes.includes(item.type) && !item.consumed);
}

// What the command opens with once the sketch is made: what was typed before (non-empty), and the new sketch's profile and, for a class
// whose plane is required, its plane, in every required profile or plane row left empty.
export function bindingsAfterSketch(entry, values = {}, sketch = '', port = '') {
  const kept = Object.fromEntries(Object.entries(values).filter(([, text]) => String(text ?? '').trim()));
  if (!sketch) return kept;
  const row = port && (entry?.inputs || []).find(input => input.name === port);
  if (row && !PROFILE.test(row.type || '')) return { ...kept, ...sketchBindings(entry?.class, row, sketch) };
  const out = { ...kept };
  for (const input of entry?.inputs || []) {
    if (out[input.name] || !input.required) continue;
    if (PROFILE.test(input.type || '')) out[input.name] = `${sketch}.profile`;
    else if (input.type === 'Plane') out[input.name] = `${sketch}.plane`;
  }
  return out;
}

// A command waiting on a sketch: { entry, values, why: 'finish' | 'sketch', at }
export const pendingFor = (entry, values, why, now = Date.now(), row = '') => ({ entry, values: { ...(values || {}) }, why, at: now, ...(row ? { row } : {}) });

// When a sketch starts: a pending Sketch it now whose sketch never started in time is dropped (the plane chooser was left).
export const keepOnStart = (pending, now = Date.now()) => Boolean(pending) && (pending.why !== 'sketch' || now - pending.at <= START_WAIT_MS);

// When the sketch ends: the bindings to open the command with, or null (no command waits, the sketch was cancelled, or a command that only
// asked the sketch to finish waited too long: it was finished later by hand).
export function openAfterSketch(pending, { cancelled = false, sketch = '', now = Date.now() } = {}) {
  if (!pending || cancelled || pending.why === 'make') return null;   // a lead to another tool waits for that tool, not a sketch (openAfterMake)
  if (pending.why === 'finish' && now - pending.at > FINISH_WAIT_MS) return null;
  return bindingsAfterSketch(pending.entry, pending.values, sketch, pending.row);
}

// Tool guide batch I (2026-12-09): a panel's lead to another tool (Add joint origin, Bolt circle first): the panel waits while that tool is
// applied, then opens again with the new module's output in the row. A wait older than this was given up (the other tool was cancelled).
const MAKE_WAIT_MS = 600000;
export const pendingMake = (entry, values, row, make, output, now = Date.now()) => ({ entry, values: { ...(values || {}) }, why: 'make', row, make, output, at: now });
// The bindings to open the waiting command with once `made` (the module just added: { name, class }) is there, or null
export function openAfterMake(pending, made, now = Date.now()) {
  if (!pending || pending.why !== 'make' || !made?.name || now - pending.at > MAKE_WAIT_MS) return null;
  if (String(made.class || '').split('.').pop() !== String(pending.make || '').split('.').pop()) return null;
  const kept = Object.fromEntries(Object.entries(pending.values).filter(([, text]) => String(text ?? '').trim()));
  return { ...kept, [pending.row]: `${made.name}.${pending.output}` };
}

// HS-09: a ribbon command that must not open over an open sketch: one that inserts a feature (it has a class), not a sketch tool or an action.
export const finishesSketchFirst = (command, sketching) => Boolean(sketching && command?.entry && !command.action && !command.sketching && !command.planned);
