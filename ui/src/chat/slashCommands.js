// The Chat's / commands: what each takes and does, how a typed line is read, and what the / menu offers while typing (the commands, then
// the argument hint and names to complete after the command). Pure, so it is tested without a browser (ui/test-chat-slash.mjs).
//
// /check, /measure, /param, /diff, /brief, /skills, the memory commands (/remember, /forget, /memory), the CAD checks (/clash, /mates,
// /explain) and /model, /status and /context are answered by the Studio without a model (mtstudio/studio/chat/slash.py, /api/chat/slash); /help, /undo, /redo, /mode and /brief <words> by the window; /proposal, /agent and /variant start design-agent runs
// (/api/harness/runs/start); /plan and /<skill> <task> are chat turns with a flag (plan_only, skill). The rest start a chat turn or change
// the panel (ChatPanel.jsx), as they did before. A project's own commands (<project>/harness/commands/<name>.md, docs/agentic/
// PROMPT_COMMANDS.md) are filled in by the Studio (command 'prompt'), sent as the Chat message, then their checks run as /check.

export const SLASH_HELP = {
  help: { hint: '', example: '/help', about: 'List the commands, with an example each.' },
  check: { hint: '[brief | evaluator]', example: '/check geometry.mass', about: 'Check the draft against the Brief, or run one evaluator on it (arguments as name=value).', complete: 'evaluators', server: true },
  measure: { hint: '', example: '/measure', about: 'Mass, volume and bounding box; with two picks (crosshair) their distance and angle.', server: true },
  param: { hint: '<name> <value>', example: '/param width 80 mm', about: 'Change a parameter in the draft, the value with its unit; the project rules are checked first.', complete: 'parameters', server: true, needsArgs: true },
  diff: { hint: '', example: '/diff', about: 'What the draft changes against the saved file, in model terms.', server: true },
  brief: { hint: '[requirement in words]', example: '/brief mass under 2 kg', about: 'The Brief with pass/fail; with words, open the Brief\'s Add requirement form holding them (you choose the measure and Save).', server: true, windowWithArgs: true },
  goal: { hint: '<requirement in words>', example: '/goal keep the mass under 2 kg', about: 'Read the sentence as a Brief requirement, measured on the draft; add it with a click, then start a design-agent run that stops when it passes.', needsArgs: true },
  'new-skill': { hint: '[what it should teach]', example: '/new-skill how we design cast pump housings', about: 'Make a skill: say what agents should learn, a model asks what is missing and writes a draft; nothing is used until you save it.' },
  'new-plugin': { hint: '[what it should add]', example: '/new-plugin a button that puts four feet under a plate', about: 'Make a plugin: say which buttons or commands you want, a model writes a draft and it is tried on a copy; it stays off until you turn it on.' },
  skills: { hint: '', example: '/skills', about: 'The skills the Chat can be handed and the words that pick each; /<skill> <task> hands it one.', server: true, noFile: true },
  remember: { hint: '<fact>', example: '/remember the lid is ABS', about: 'Keep a fact for this project; the Chat reads it in every answer (at most 40).', server: true, needsArgs: true, noFile: true },
  forget: { hint: '<fact or words>', example: '/forget the lid is ABS', about: 'Forget the remembered fact the words name; when several match, they are listed and none is forgotten.', server: true, needsArgs: true, noFile: true },
  memory: { hint: '', example: '/memory', about: 'The facts this project remembers, how many of the 40, and the ones that look like duplicates.', server: true, noFile: true },
  clash: { hint: '[clearance=2mm]', example: '/clash', about: 'Solids that overlap in the model or assembly, each pair named (the Interference check).', server: true },
  mates: { hint: '', example: '/mates', about: 'How the assembly is held together: a base part, every other part mated, mates onto frames the parts give.', server: true },
  explain: { hint: '<module>', example: '/explain block', about: 'What a module is: its class, its inputs with their values, what it uses and what uses it (from the text).', complete: 'modules', server: true, needsArgs: true },
  model: { hint: '[model name]', example: '/model', about: 'Which model answers the Chat, works agent runs and answers the helper, and where each choice comes from; with a name, switch the Chat model.', server: true, noFile: true },
  status: { hint: '', example: '/status', about: 'The Ollama models installed and loaded, the GPU queue and the runs working now.', server: true, noFile: true },
  context: { hint: '', example: '/context', about: 'How full this conversation is for the local model.', server: true, noFile: true },
  checkpoint: { hint: '[message]', example: '/checkpoint before the rib change', about: 'Save a named version of the saved file now (Versions); an unsaved draft is offered a save first.', server: true },
  compact: { hint: '[turns to keep | undo]', example: '/compact', about: 'Fold the older turns into a short summary for the local model, keeping the last two word for word; every turn stays here. /compact undo unfolds.', server: true },
  recap: { hint: '', example: '/recap', about: 'A short recap of this conversation: what was asked, what changed in the model, what is still open.', server: true },
  plan: { hint: '<task>', example: '/plan a bracket 80 × 40 mm with two M6 holes', about: 'The steps only (features, sizes, checks), nothing changed; Build it under the plan makes it.', needsArgs: true },
  mode: { hint: 'ask | draft', example: '/mode draft', about: 'How the Chat\'s changes go in: wait for Apply (ask) or put in the draft (draft).', complete: 'modes' },
  live: { hint: '[--plan] <task>', example: '/live a block 40 × 20 × 10 mm with a 6 mm hole through it', about: 'Build or change the open part live: a design agent works in this file’s unsaved draft and the part updates as each feature is added. No proposal; one Undo takes it all back, Stop keeps what is built. With --plan it writes the plan first and builds once you press Build it live.', needsArgs: true },
  proposal: { hint: '<task>', example: '/proposal make it 20% lighter', about: 'Hand the task to a design agent on the open model; it comes back on Agents > Proposals.', needsArgs: true },
  agent: { hint: '<task>', example: '/agent make it 20% lighter', about: 'The same as /proposal.', needsArgs: true },
  variant: { hint: '<2-3> <task>', example: '/variant 3 a lighter bracket', about: 'Two or three design-agent proposals for the task, each from its own angle, to compare on Agents > Proposals.', needsArgs: true },
  undo: { hint: '', example: '/undo', about: 'Take back the last change the Chat put in the draft.' },
  redo: { hint: '', example: '/redo', about: 'Put back the last change /undo (or Go back to here) took back.' },
  new: { hint: '', example: '/new', about: 'Start a new conversation.' },
  room: { hint: '', example: '/room', about: 'A wider chat with the ribbon folded, or back.' },
  selected: { hint: '', example: '/selected', about: 'Ask how the object selected in 3D is connected.' },
  inspect: { hint: '', example: '/inspect', about: 'Inspect the model and its connections (asks the assistant).' },
  methods: { hint: '', example: '/methods', about: 'Find library methods that make the chosen output type.' },
  similar: { hint: '', example: '/similar', about: 'Find where a reusable group can replace similar constructions.' },
  part: { hint: '[description]', example: '/part a bracket with two M6 holes', about: 'Open New MT file on Part, its name and summary from the words; nothing is made until you press Create.' },
  assembly: { hint: '[description]', example: '/assembly a folding table', about: 'Open New MT file on Assembly, its name and summary from the words; nothing is made until you press Create.' },
  document: { hint: '[description]', example: '/document wing spar specification', about: 'Open New document in Documents for the open model\'s project, named from the words; nothing is written until you press Create.' },
  find: { hint: '<words | output type>', example: '/find fillet edges', about: 'The Standard Library classes that fit the words, or that give an output type such as Solid; click one for /class.', server: true, needsArgs: true, noFile: true },
  class: { hint: '<Name>', example: '/class Box', about: 'A Standard Library class: what it does, its inputs (type, default, required), its outputs and an example from the library.', complete: 'classes', server: true, needsArgs: true, noFile: true },
  material: { hint: '[module] [name]', example: '/material Aluminium 6061', about: 'The open model\'s materials and densities; with a name from the material table, a change to it you apply.', complete: 'materials', server: true },
};

// The commands the Studio answers, so the panel knows which go to /api/chat/slash.
export const SERVER_COMMANDS = Object.keys(SLASH_HELP).filter(name => SLASH_HELP[name].server);
export const MAX_VARIANTS = 3;   // harness/variants.py MAX_VARIANTS

// What a command takes: its SLASH_HELP row, or for a skill command (/<skill> <task>) the help its command carries.
export function helpOf(name, commands = []) {
  return SLASH_HELP[name] || commands.find(command => command.name === name)?.help || null;
}

// Whether the Studio answers this line (/api/chat/slash): /brief alone does; /brief with words opens the Brief's form in the window.
export function answeredByStudio(name, args = '') {
  const help = SLASH_HELP[name];
  return Boolean(help?.server) && !(help.windowWithArgs && String(args).trim());
}

// A skill as a command: /sheet-metal-part <task>. Its about is the description's first sentence.
export function skillHelp(row) {
  const about = String(row.description || '').split(/\.\s/)[0].replace(/\.$/, '');
  return { hint: '<task>', example: `/${row.name} ${(row.when || [])[0] || 'the task'}`, about: `Hand the Chat the ${row.name} skill: ${about}.`, needsArgs: true, skill: true };
}

// The skill commands for the menu, leaving out any whose name a built-in command has.
export function skillCommands(rows = []) {
  return rows.filter(row => row?.name && !SLASH_HELP[row.name]).map(row => ({ name: row.name, label: `Skill: ${row.name}`, help: skillHelp(row), skill: row.name }));
}

// A project command (<project>/harness/commands/<name>.md, as the Studio lists it: { name, label, description, hint, skill, checks, arguments }).
// It needs words when its hint is not optional ("<percent>" does, "[percent]" does not); with typed arguments, when one has no default,
// and the menu completes a first argument that is a parameter or module name.
export function projectCommandHelp(row) {
  const help = projectCommandHelpPlain(row), typed = Array.isArray(row.arguments) ? row.arguments : [];
  if (!typed.length) return help;
  const complete = { parameter: 'parameters', module: 'modules' }[typed[0]?.type];
  return { ...help, needsArgs: typed.some(argument => !argument.default), arguments: typed, ...(complete ? { complete } : {}) };
}
function projectCommandHelpPlain(row) {
  const hint = String(row.hint || '').trim();
  const about = String(row.description || row.label || '').trim().replace(/\.$/, '') || `The project command ${row.name}`;
  return { hint, example: `/${row.name}${hint ? ` ${hint.replace(/^\[|\]$/g, '')}` : ''}`,
    about: `${about}.${row.skill ? ` Hands the Chat the ${row.skill} skill.` : ''}${row.checks?.length ? ` Then checks ${row.checks.join(', ')}.` : ''}`,
    needsArgs: Boolean(hint) && !hint.startsWith('['), project: true };
}

// The project commands (and enabled plugins' ones, scope 'plugin') for the menu, leaving out any whose name a built-in command has
// (`taken`: the panel's other command names). The Studio already let a project's own command win over a plugin's.
export function projectCommands(rows = [], taken = []) {
  return rows.filter(row => row?.name && !SLASH_HELP[row.name] && !taken.includes(row.name))
    .map(row => ({ name: row.name, label: `${row.scope === 'plugin' ? 'Plugin' : 'Project'}: ${row.label || row.name}`, help: projectCommandHelp(row), prompt: row.name }));
}

// The checks a project command runs after its answer, as /check arguments (each once, in the file's order).
export function promptChecks(card) {
  return [...new Set((card?.checks || []).map(check => String(check).trim()).filter(check => /^[A-Za-z][\w.]*$/.test(check)))];
}

// /goal: the run that the card's Start a run until this passes asks for: a design-agent run on the model the card was read on, whose goal is
// the requirement `id` on the Brief (the run stops when it passes; mtstudio/harness/design_agent.py), with its task from the card.
export function goalRunBody(card, { id, sourcePath, model = '', planFirst = false } = {}) {
  return { project: card.project, source_path: sourcePath || card.source_path, task: card.task, model, goal: id, plan_first: Boolean(planFirst) };
}

// /mode ask|draft: the Changes choice ('ask' or 'draft'), '' for none given, null for a word it does not know.
export function parseMode(args = '') {
  const word = String(args).trim().toLowerCase();
  if (!word) return '';
  if (['ask', 'ask-before-applying', 'wait'].includes(word)) return 'ask';
  if (['draft', 'apply', 'apply-to-draft', 'auto'].includes(word)) return 'draft';
  return null;
}

// /variant N <task>: { count, task, capped } with N kept to 2..MAX_VARIANTS, or { error } saying what to type.
export function parseVariant(args = '') {
  const found = /^(\d+)\s+([\s\S]+)$/.exec(String(args).trim());
  if (!found) return { error: `Write /variant, how many (2 or ${MAX_VARIANTS}) and the task, such as /variant 3 a lighter bracket.` };
  const asked = Number(found[1]), count = Math.max(2, Math.min(asked, MAX_VARIANTS));
  return { count, task: found[2].trim(), capped: count !== asked };
}

// A typed line read as a command: "/param width 80 mm" -> { name: 'param', args: 'width 80 mm', words: ['width', '80', 'mm'] }; null when the
// line is not a command (it does not start with "/", or "/" is followed by a space, a digit or another "/", as in "/ 2" or a path "//x").
export function parseSlash(text) {
  const found = /^\/([A-Za-z][\w-]*)(?:\s+([\s\S]*))?$/.exec(String(text || '').trim());
  if (!found) return null;
  const args = (found[2] || '').trim();
  return { name: found[1].toLowerCase(), args, words: args ? args.split(/\s+/) : [] };
}

// The modules of a model as the menu offers them (/explain): [{ name, detail }], detail being the class's short name.
export function moduleRows(source) {
  const rows = [];
  for (const match of String(source || '').matchAll(/^[ \t]*module\s+([\w.<>, ]+?)\s+(\w+)\s*[;{]/gm))
    if (!rows.some(row => row.name === match[2])) rows.push({ name: match[2], detail: `module ${match[1].split('.').pop()}` });
  return rows;
}

// The turns of a conversation as /context counts them: the questions and answers the model sees, not the / command cards (kept in this
// window only), newest last.
export function contextTurns(turns = []) {
  return turns.filter(turn => turn && !turn.slash && (turn.question || turn.reply)).map(turn => ({ question: String(turn.question || ''), reply: String(turn.reply || '') }));
}

// The window's own / command cards for /recap (the server never stored them): { command, title, ok, applied }, oldest first.
export function recapCards(turns = []) {
  return turns.filter(turn => turn?.slash && !turn.slash.pending).map(turn => ({ command: turn.slash.command || '', title: String(turn.slash.title || '').slice(0, 200),
    ok: turn.slash.ok !== false, applied: Boolean(turn.applied) }));
}

// After Save, then checkpoint: whether to ask again (the save may still be on its way), at most `tries` times.
export function checkpointRetry(card, tried, tries = 12) {
  return Boolean(card?.unsaved) && tried < tries;
}

// The parameters of a model as the menu offers them: [{ name, detail }], detail being the default as written ("default 100 mm").
export function parameterRows(source) {
  const rows = [];
  for (const match of String(source || '').matchAll(/^[ \t]*parameter\s+[\w.<>]+\s+(\w+)([^;\n]*)/gm)) {
    const value = /\bdefault\s+([^;]+)/.exec(match[2]);
    if (!rows.some(row => row.name === match[1])) rows.push({ name: match[1], detail: value ? `now ${value[1].trim()}` : '' });
  }
  return rows;
}

// The names to complete after a command: parameters for /param, 'brief' and the evaluators for /check, the modules for /explain;
// `names` holds the lists the Studio sends by kind (classes for /class, materials for /material: [{ name, detail }]);
// `help`: a project command whose first typed argument is a name.
export function argumentNames(name, { source = '', evaluators = [], names = {}, help = null } = {}) {
  const complete = SLASH_HELP[name]?.complete || help?.complete;
  if (names[complete]) return names[complete];
  if (complete === 'parameters') return parameterRows(source);
  if (SLASH_HELP[name]?.complete === 'evaluators') return [{ name: 'brief', detail: 'every requirement of the project Brief' },
    ...evaluators.map(row => ({ name: row.id, detail: row.label || '' }))];
  if (complete === 'modules') return moduleRows(source);
  if (SLASH_HELP[name]?.complete === 'modes') return [{ name: 'ask', detail: 'Ask before applying' }, { name: 'draft', detail: 'Apply to draft' }];
  return [];
}

// What the menu shows for the text in the box:
//   null                      the text is not a command being typed
//   { mode: 'commands', items }   "/" and part of a name: the commands that match (`commands`: [{ name, label }])
//   { mode: 'args', command, hint, about, items, partial }   a known command and a space: its argument hint, and the names that complete the
//                             first argument while it is being typed (none once it is followed by a space)
export function slashMenu(text, { commands = [], source = '', evaluators = [], names = {} } = {}) {
  const value = String(text || '');
  const typing = /^\/(\S*)$/.exec(value);
  if (typing) {
    const query = typing[1].toLowerCase();
    return { mode: 'commands', items: commands.filter(command => command.name.startsWith(query) || String(command.label || '').toLowerCase().includes(query)) };
  }
  const found = /^\/([A-Za-z][\w-]*)\s([\s\S]*)$/.exec(value);
  if (!found) return null;
  const name = found[1].toLowerCase(), help = helpOf(name, commands);
  if (!help || !commands.some(command => command.name === name)) return null;
  const rest = found[2].replace(/^\s+/, '');
  const first = /^\S*$/.test(rest);   // still typing the first argument
  const partial = first ? rest : null;
  const items = first ? argumentNames(name, { source, evaluators, names, help }).filter(row => row.name.toLowerCase().startsWith(rest.toLowerCase())).slice(0, 8) : [];
  return { mode: 'args', command: name, hint: help.hint, about: help.about, items, partial };
}

// The box after picking a name from the menu: "/param wi" + width -> "/param width ".
export function completeWith(text, name) {
  const found = /^(\/[A-Za-z][\w-]*\s+)\S*$/.exec(String(text || ''));
  return found ? `${found[1]}${name} ` : String(text || '');
}

// Enter in the argument menu: complete the highlighted name while the typed part is not yet a whole name; otherwise run the line.
export function enterCompletes(menu, index = 0) {
  if (!menu || menu.mode !== 'args' || !menu.items.length || menu.partial === null) return false;
  return !menu.items.some(row => row.name === menu.partial) && Boolean(menu.items[index]);
}

// /help: every command with its hint and an example, as Markdown (it is also what Share copies).
// The skill commands are one row (/skills lists them); the project's own commands follow under a heading row (one cell).
export function helpCard(commands = []) {
  const kind = command => helpOf(command.name, commands) || {};
  const plain = commands.filter(command => !kind(command).skill && !kind(command).project), skills = commands.filter(command => kind(command).skill);
  const project = commands.filter(command => kind(command).project);
  const rows = plain.map(command => { const help = helpOf(command.name, commands);
    return [`/${command.name}${help?.hint ? ` ${help.hint}` : ''}`, help?.about || command.label || '', help?.example || `/${command.name}`]; });
  if (skills.length) rows.push(['/<skill> <task>', `Hand the Chat one skill by name (${skills.length}: ${skills.slice(0, 4).map(command => command.name).join(', ')}${skills.length > 4 ? ', …' : ''}). /skills lists them.`,
    helpOf(skills[0].name, commands).example]);
  if (project.length) rows.push(['Project commands'], ...project.map(command => { const help = kind(command);
    return [`/${command.name}${help.hint ? ` ${help.hint}` : ''}`, help.about, help.example]; }));
  return { command: 'help', title: 'Commands', ok: true, rows,
    lines: ['Type / to see them; after a command, the menu shows what it takes and completes the names. /check, /measure, /param, /diff, /brief, /clash, /mates and /explain need no model and use the draft on screen; /remember, /forget and /memory keep the project\'s facts; /model, /status and /context say which models answer and how busy and full things are; /proposal and /variant start design-agent runs (they use the GPUs).',
      project.length ? 'Project commands are files in the project\'s harness/commands folder; a built-in command of the same name wins.' : ''].filter(Boolean) };
}

// A card as Markdown, for the turn's text (Share, Copy) and for a screen reader.
export function cardText(card) {
  if (!card) return '';
  const rows = (card.rows || []).map(row => `- ${row.filter(Boolean).join(' · ')}`);
  return [`**${card.title}**`, ...rows, ...(card.lines || []), ...(card.example ? ['```', card.example, '```'] : [])].join('\n');
}

// The Chat's own changes to the draft, newest last, so /undo can take the last one back: { before, after, proposed, label }. `after` is the
// draft as the editor took it (it may rename the class), filled in when the source next changes; `proposed` is the text the card put in
// (how a card finds its change for Go back to here, and what /redo puts back before `after` is known). At most `limit` are kept.
export function pushChange(stack = [], change, limit = 20) {
  return [...stack, { before: change.before, after: change.after ?? null, proposed: change.proposed ?? null, label: change.label || 'the change', ...(change.run ? { run: change.run } : {}) }].slice(-limit);
}

const sameText = (a, b) => String(a || '').replace(/\r\n/g, '\n').trim() === String(b || '').replace(/\r\n/g, '\n').trim();

// What /undo does with the stack and the draft as it is now: { action: 'undo', change, stack } puts change.before back; 'nothing' and
// 'changed' (the draft was edited after the change, so undoing would lose that edit) explain themselves. A change already taken back
// (by its card's Undo button: the draft is its `before` again) is dropped and the one before it is looked at.
export function undoStep(stack = [], source = '') {
  let rest = [...stack];
  while (rest.length && sameText(source, rest.at(-1).before)) rest = rest.slice(0, -1);
  if (!rest.length) return { action: 'nothing', stack: rest };
  const change = rest.at(-1);
  if (change.after != null && !sameText(source, change.after)) return { action: 'changed', change, stack: rest };
  return { action: 'undo', change, stack: rest.slice(0, -1) };
}

// What /redo does with the changes /undo took back (newest last): { action: 'redo', change, redo } puts the change's text back (`after`,
// else `proposed`); 'nothing'; 'changed' when the draft was edited after the undo, so redoing would lose that edit.
export function redoStep(redo = [], source = '') {
  if (!redo.length) return { action: 'nothing', redo };
  const change = redo.at(-1);
  if (!sameText(source, change.before)) return { action: 'changed', change, redo };
  return { action: 'redo', change, redo: redo.slice(0, -1) };
}

// Go back to here, on a Chat change card: undo every change from the newest back to the one that put `proposed` in, as long as the draft
// was not edited after the newest. { action: 'rewind', change (the card's), undone (oldest first), stack } puts change.before back;
// 'nothing' when the card's change is not in the stack (taken back already, or the file was opened again); 'changed' as for /undo.
export function rewindTo(stack = [], source = '', proposed = '') {
  let rest = [...stack];
  while (rest.length && sameText(source, rest.at(-1).before)) rest = rest.slice(0, -1);
  const index = rest.map(change => sameText(change.proposed, proposed) && change.proposed != null).lastIndexOf(true);
  if (index < 0) return { action: 'nothing', stack: rest };
  const top = rest.at(-1);
  if (top.after != null && !sameText(source, top.after)) return { action: 'changed', change: rest[index], stack: rest };
  return { action: 'rewind', change: rest[index], undone: rest.slice(index), stack: rest.slice(0, index) };
}

// The redo list after an undo or a rewind: the undone changes go on it so /redo puts them back oldest first.
export function addRedo(redo = [], undone = [], limit = 20) {
  return [...redo, ...[...undone].reverse()].slice(-limit);
}

// The / menu in groups (LD-003): Build, Check, Conversation, Project, Library, then the project's own commands and the skills. With nothing
// typed after "/", the skills fold into the /skills row ("Skills (38)"), and /agent, the same command as /proposal, is not listed twice.
export const MENU_GROUPS = ['Build', 'Check', 'Conversation', 'Project', 'Library', 'Project commands', 'Skills'];
const GROUP_OF = {
  live: 'Build', plan: 'Build', proposal: 'Build', agent: 'Build', variant: 'Build', param: 'Build', mode: 'Build', undo: 'Build', redo: 'Build',
  part: 'Build', assembly: 'Build', document: 'Build',
  check: 'Check', measure: 'Check', diff: 'Check', brief: 'Check', goal: 'Check', clash: 'Check', mates: 'Check', explain: 'Check',
  new: 'Conversation', room: 'Conversation', context: 'Conversation', compact: 'Conversation', recap: 'Conversation', help: 'Conversation',
  model: 'Conversation', status: 'Conversation',
  remember: 'Project', forget: 'Project', memory: 'Project', checkpoint: 'Project', skills: 'Project', 'new-skill': 'Project', 'new-plugin': 'Project',
  find: 'Library', class: 'Library', material: 'Library', selected: 'Library', inspect: 'Library', methods: 'Library', similar: 'Library',
};

export function menuGroup(command) {
  if (command.skill) return 'Skills';
  if (command.prompt) return 'Project commands';
  return GROUP_OF[command.name] || 'Conversation';
}

// The matching commands in group order (stable within a group), each with its group; `query` is what follows "/".
export function groupedMenu(items = [], query = '') {
  const typed = String(query || '').length > 0;
  const skills = items.filter(command => command.skill).length;
  return items
    .filter(command => typed || (!command.skill && command.name !== 'agent'))
    .map((command, index) => ({ command: command.name === 'skills' && !typed && skills ? { ...command, label: `Skills (${skills})` } : command, group: menuGroup(command), index }))
    .sort((a, b) => MENU_GROUPS.indexOf(a.group) - MENU_GROUPS.indexOf(b.group) || a.index - b.index)
    .map(({ command, group }) => ({ ...command, group }));
}
