// Save as command, on a Chat turn: the person's question becomes <project>/harness/commands/<name>.md (docs/agentic/PROMPT_COMMANDS.md).
// Pure, so it is tested without a browser (ui/test-chat-save-command.mjs); the form is SaveCommandForm.jsx, the Studio writes the file
// (/api/chat/commands/save, mtstudio/studio/chat/command_args.py save_command), which checks all of this again.
import { SLASH_HELP } from './slashCommands.js';

export const COMMAND_NAME = /^[a-z][a-z0-9-]{0,39}$/;          // chat/slash.py COMMAND_FILE
export const ARGUMENT_NAME = /^[A-Za-z_][A-Za-z0-9_]{0,30}$/;  // chat/command_args.py ARG_NAME
export const ARGUMENT_TYPES = ['text', 'number', 'length', 'angle', 'mass', 'parameter', 'module'];
// The Studio's own built-in names it refuses (slash.py BUILTIN_NAMES); the window's other commands are passed in as `taken`.
const BUILTIN = ['help', 'check', 'measure', 'param', 'diff', 'brief', 'skills', 'plan', 'mode', 'proposal', 'agent', 'variant', 'undo', 'redo',
  'new', 'room', 'selected', 'inspect', 'methods', 'similar', 'prompt', 'remember', 'forget', 'memory', 'clash', 'mates', 'explain', 'model',
  'status', 'context'];
const STOP = new Set(['a', 'an', 'the', 'of', 'to', 'by', 'is', 'it', 'at', 'with', 'and', 'in', 'on', 'for', 'make', 'be', 'than', 'about', 'under',
  'over', 'from', 'as', 'its', 'my', 'this', 'that', 'please', 'can', 'you', 'me', 'i', 'so', 'all', 'each', 'every', 'least', 'most']);
const UNIT_TYPE = { mm: 'length', cm: 'length', m: 'length', in: 'length', ft: 'length', deg: 'angle', '°': 'angle', kg: 'mass', g: 'mass', lb: 'mass', '%': 'number' };

// What is wrong with a command name, or '' when it can be saved (the Studio refuses a file that is there).
export function commandNameProblem(name, taken = []) {
  const value = String(name || '');
  if (!value) return 'Give the command a name.';
  if (!COMMAND_NAME.test(value)) return 'Lower-case letters, digits and -, up to 40, starting with a letter (such as make-lighter).';
  if (BUILTIN.includes(value) || SLASH_HELP[value]) return `/${value} is a built-in command.`;
  if (taken.includes(value)) return `/${value} is taken; pick another name.`;
  return '';
}

// A first name from the question's words: "Make the bracket 20% lighter" -> "bracket-lighter".
export function suggestName(question) {
  const words = String(question || '').toLowerCase().match(/[a-z]+/g) || [];
  const kept = words.filter(word => !STOP.has(word) && word.length > 1).slice(0, 3);
  const name = kept.join('-').slice(0, 40).replace(/-+$/, '');
  return COMMAND_NAME.test(name) ? name : 'my-command';
}

// The numbers in the question, with their units: [{ text, number, unit, type, name, at }]. `name` is the word before the number when it
// says what the number is ("wall 3 mm" -> wall), else the type; each name once. A number inside a word (M6, x2) is left out.
export function detectValues(question) {
  const text = String(question || ''), found = [], used = new Set();
  const pattern = /(^|[^\w.])(-?\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft|deg|°|kg|g|lb|%)?(?![\w°%])/g;
  for (const match of text.matchAll(pattern)) {
    const unit = match[3] || '', type = UNIT_TYPE[unit] || 'number', at = match.index + match[1].length;
    const before = (/([A-Za-z_]\w*)\s*(?:=|:|of|to|is|by)?\s*$/.exec(text.slice(0, at).replace(/\s+$/, ' ')) || [])[1]?.toLowerCase();
    let name = before && !STOP.has(before) && ARGUMENT_NAME.test(before) ? before : type === 'number' ? 'value' : type;
    for (let n = 2; used.has(name); n += 1) name = `${name.replace(/\d+$/, '')}${n}`;
    used.add(name);
    found.push({ text: text.slice(at, match.index + match[0].length).trim(), number: match[2], unit, type, name, at });
  }
  return found;
}

// The body with one detected value made an argument: its first occurrence replaced by $name.
export function withArgument(body, value, name) {
  const text = String(body || ''), at = text.indexOf(value.text);
  return at < 0 ? text : `${text.slice(0, at)}$${name}${text.slice(at + value.text.length)}`;
}

// What is wrong with the argument rows, or ''.
export function argumentsProblem(rows = [], body = '') {
  const seen = new Set();
  for (const row of rows) {
    if (!ARGUMENT_NAME.test(row.name || '') || row.name === 'ARGUMENTS') return `${row.name || 'An argument'} is not an argument name (letters, digits and _).`;
    if (seen.has(row.name)) return `${row.name} is given twice.`;
    if (!ARGUMENT_TYPES.includes(row.type)) return `${row.name}: pick a type.`;
    if (/["{}[\],]/.test(row.default || '')) return `The default of ${row.name} cannot hold quotes, commas or brackets.`;
    if (!new RegExp(`\\$${row.name}(?!\\w)`).test(body)) return `The message does not use $${row.name}.`;
    seen.add(row.name);
  }
  return rows.length > 9 ? 'At most 9 arguments.' : '';
}

// What the window sends to /api/chat/commands/save.
export function savePayload({ name, description, body, rows = [], sourcePath, project }) {
  return { name: String(name || '').trim(), description: String(description || '').trim(), body: String(body || '').trim(), source_path: sourcePath || '',
    project: project || '', arguments: rows.map(row => ({ name: row.name, type: row.type, ...(String(row.default || '').trim() ? { default: String(row.default).trim() } : {}) })) };
}
