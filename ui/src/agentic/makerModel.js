// What New skill and New plugin know without a browser (MakerForm.jsx; tested in ui/test-maker.mjs): their words, the model choice, the answers sent
// back, and which Chat message asks for one.
import { getSetting } from '../settings.js';
import { agentName, openCodeLabel, pickedModel } from '../chat/openCodeChoice.js';

export const MAKERS = {
  skill: { title: 'New skill', route: '/api/harness/skills/from-words', save: 'Save skill', main: 'SKILL.md', page: 'agentic:skills', open: 'Open Skills',
    ask: 'What should agents learn, and what must never happen?', about: 'describing a skill',
    info: 'Say the goal, how your team does it, and what must never happen. A goal such as “design a pump housing” works better than one command such as “fillet”. The model asks what is missing, then writes a draft. Nothing is saved until you press Save skill.',
    example: 'How we design cast pump housings: wall 6 mm or more, draft 2 degrees, machined faces get 3 mm extra. Never put a rib on a sealing face.',
    until: 'until then no agent uses it', checked: 'Its tasks pick it, its near misses do not, it takes no task from another skill, and it teaches a method: no formulas, size tables or tools that do not exist.',
    saved: name => `Saved: ${name}`, next: 'Agents use it from now on when a task fits. It is in' },
  plugin: { title: 'New plugin', route: '/api/plugins/from-words', save: 'Save plugin', main: 'plugin.json', page: 'agentic:plugins', open: 'Open Plugins',
    ask: 'What should the plugin add?', about: 'describing a plugin',
    info: 'Say which buttons or commands you want, what each one makes, and which sizes it asks for. It can also hold new part classes, Chat commands and rules for agents. A plugin runs no code, so it cannot read files or call other programs. Nothing is saved until you press Save plugin.',
    example: 'A button that puts four round feet under a plate. Ask for the plate length and width, the foot diameter and its height.',
    until: 'until then it adds nothing', checked: 'Tried on a copy of the library: its classes and check models build, and its commands run on an empty model.',
    saved: name => `Saved: ${name}. It is off.`, next: 'Turn it on in the list when you want its buttons. It is in' },
};

/** What a noted missing tool (feedback kind 'tool') asks a skill to teach. */
export const fromMissingTool = report => [`A skill for a job no single tool does: ${report.title}.`, report.description && `What was needed: ${report.description}`,
  report.expected && `What it should give: ${report.expected}`, report.steps?.length && `How it was done so far: ${report.steps.join('; ')}`,
  'Use only the tools there are, in the right order.'].filter(Boolean).join('\n').slice(0, 4000);

// ---- the model that writes: 'oc:<OpenCode or Claude Agent model>' or 'st:<Ollama model>' ('st:' alone: the agent model Studio picks)
const KEY = 'mt-studio.maker.model';

export function chosenModel(store = globalThis.localStorage) {
  let kept = '';
  try { kept = store?.getItem(KEY) || ''; } catch { /* not remembered */ }
  return kept || (pickedModel(store) ? `oc:${pickedModel(store)}` : `st:${getSetting('assistant.agentModel') || ''}`);
}
export function keepModel(value, store = globalThis.localStorage) {
  try { store?.setItem(KEY, value); } catch { /* not remembered */ }
}
export const modelFields = value => value.startsWith('oc:') ? { opencode: value.slice(3), model: '' } : { opencode: '', model: value.slice(3) };

const goesOnline = name => /[:-]cloud$/i.test(name);   // an Ollama name that ends so is answered on Ollama's servers
const cannotWrite = name => /embed|ocr/i.test(name);

/** The groups of the model list: on this computer first. The model in use is always in it, also when the lists could not be read. OpenCode's Ollama
 *  models are left out: they are the same ones as the Studio's own rows. */
export function modelChoices(outside, local, current) {
  const own = (local?.models || []).map(row => row.name).filter(name => !cannotWrite(name)).map(name => ({ value: `st:${name}`, label: name }));
  const here = [{ value: 'st:', label: 'Studio’s agent model' }, ...own.filter(row => !goesOnline(row.label))];
  const rows = outside && outside.installed !== false && outside.use === 'all' ? (outside.models || []).filter(row => row.online && !row.id.startsWith('ollama/')) : [];
  const online = [...rows.map(row => ({ value: `oc:${row.id}`, label: `${agentName(row.id)}: ${row.label || openCodeLabel(row.id)}` })), ...own.filter(row => goesOnline(row.label))];
  if (![...here, ...online].some(row => row.value === current)) {
    const name = current.slice(3);
    (current.startsWith('oc:') ? online : here).push({ value: current, label: current.startsWith('oc:') ? `${agentName(name)}: ${openCodeLabel(name)}` : name });
  }
  return [{ label: 'On this computer', rows: here }, { label: 'Online: your words leave this computer', rows: online }].filter(group => group.rows.length);
}

/** The questions with what the person answered; one left empty is for the model to decide. */
export const answersOf = (questions, answers) => questions.map(row => ({ question: row.question, answer: String(answers[row.question] || '').trim() }));

// ---- the Chat: "make a skill that ..." opens the form there, as /new-skill does
const POLITE = /^(?:(?:please|hey|hi|ok|now|can you|could you|would you|will you|help me(?: to)?|let'?s)[\s,]+)+/i;
const ASKED = /^(?:(?:i(?:'d| would) like|i want|i need)\s+(?:(?:you\s+)?to\s+(?:make|create|write|draft|build|add|generate)\s+(?:me\s+|us\s+)?)?|(?:make|create|write|draft|build|add|generate)\s+(?:me\s+|us\s+)?)(?:a|an|another|my own)\s+(?:(?:new|small|custom|agent|studio)\s+)*(skill|plug-?in)\b/i;

/** { kind, words } when a message asks for a new skill or plugin, else null; `words` is empty when it does not say what for.
 *  A question about one ("what is a skill?") is for the assistant. */
export function askedToMake(text) {
  const said = String(text || '').trim(), found = ASKED.exec(said.replace(POLITE, ''));
  if (!found) return null;
  const rest = said.replace(POLITE, '').slice(found[0].length).replace(/[\s?.!]+/g, ' ').trim();
  return { kind: /^skill$/i.test(found[1]) ? 'skill' : 'plugin', words: rest.replace(/^please$/i, '') ? said : '' };
}
