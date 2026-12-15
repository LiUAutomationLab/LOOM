// The Chat's / commands (src/chat/slashCommands.js): reading a typed line, the menu's argument hints and completion, /help and the stack /undo reads.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addRedo, answeredByStudio, argumentNames, cardText, completeWith, contextTurns, enterCompletes, helpCard, helpOf, moduleRows, parameterRows, parseMode, parseSlash, parseVariant, projectCommands, promptChecks, pushChange, redoStep, rewindTo, SERVER_COMMANDS, skillCommands, SLASH_HELP, slashMenu, undoStep } from './src/chat/slashCommands.js';

const SOURCE = `MT Block {
  parameters {
    parameter Length width domain [10 mm, 500 mm] default 80 mm;
    parameter Length wall default 3 mm;
    parameter Angle tilt default 10 deg;
  }
}`;
const COMMANDS = ['new', 'room', 'help', 'check', 'measure', 'param', 'diff', 'undo', 'inspect', 'methods', 'similar'].map(name => ({ name, label: name }));
const EVALUATORS = [{ id: 'geometry.mass', label: 'Mass and size' }, { id: 'geometry.interference', label: 'Interference' }, { id: 'model.builds', label: 'Model builds' }];

test('a typed line is a command with its arguments, or not a command', () => {
  assert.deepEqual(parseSlash('/param width 80 mm'), { name: 'param', args: 'width 80 mm', words: ['width', '80', 'mm'] });
  assert.deepEqual(parseSlash('  /CHECK  '), { name: 'check', args: '', words: [] });
  assert.deepEqual(parseSlash('/check geometry.interference clearance=2mm'), { name: 'check', args: 'geometry.interference clearance=2mm', words: ['geometry.interference', 'clearance=2mm'] });
  assert.equal(parseSlash('How heavy is it?'), null);
  assert.equal(parseSlash('/'), null);
  assert.equal(parseSlash('/ 2'), null);
  assert.equal(parseSlash('//server/share'), null);
  assert.equal(parseSlash('/2 mm'), null);
  assert.equal(parseSlash('/frob it').name, 'frob');   // unknown, but a command: the panel answers that it does not exist
});

test('every command has a one-line example that starts with the command, and the server ones are named', () => {
  for (const [name, row] of Object.entries(SLASH_HELP)) {
    assert.ok(row.example.startsWith(`/${name}`), name);
    assert.ok(row.about.length > 10, name);
  }
  assert.deepEqual(SERVER_COMMANDS.sort(), ['brief', 'check', 'checkpoint', 'clash', 'class', 'compact', 'context', 'diff', 'explain', 'find', 'forget', 'material', 'mates', 'measure', 'memory', 'model', 'param', 'recap', 'remember', 'skills', 'status']);
});

test('typing / lists the matching commands', () => {
  assert.equal(slashMenu('/', { commands: COMMANDS }).items.length, COMMANDS.length);
  assert.deepEqual(slashMenu('/pa', { commands: COMMANDS }).items.map(row => row.name), ['param']);
  assert.deepEqual(slashMenu('/zzz', { commands: COMMANDS }).items, []);
  assert.equal(slashMenu('hello', { commands: COMMANDS }), null);
});

test('after a command and a space the menu shows its argument hint and completes parameter names', () => {
  const menu = slashMenu('/param ', { commands: COMMANDS, source: SOURCE });
  assert.equal(menu.mode, 'args');
  assert.equal(menu.hint, SLASH_HELP.param.hint);
  assert.deepEqual(menu.items.map(row => row.name), ['width', 'wall', 'tilt']);
  assert.equal(menu.items[0].detail, 'now 80 mm');
  assert.deepEqual(slashMenu('/param w', { commands: COMMANDS, source: SOURCE }).items.map(row => row.name), ['width', 'wall']);
  assert.deepEqual(slashMenu('/param WA', { commands: COMMANDS, source: SOURCE }).items.map(row => row.name), ['wall']);
  const value = slashMenu('/param width ', { commands: COMMANDS, source: SOURCE });
  assert.deepEqual([value.items, value.partial], [[], null]);   // the value: only the hint
});

test('/check completes brief and the evaluators', () => {
  const menu = slashMenu('/check ', { commands: COMMANDS, evaluators: EVALUATORS });
  assert.deepEqual(menu.items.map(row => row.name), ['brief', 'geometry.mass', 'geometry.interference', 'model.builds']);
  assert.deepEqual(slashMenu('/check geometry.i', { commands: COMMANDS, evaluators: EVALUATORS }).items.map(row => row.name), ['geometry.interference']);
  assert.equal(slashMenu('/measure ', { commands: COMMANDS }).items.length, 0);
  assert.equal(slashMenu('/frob ', { commands: COMMANDS }), null);   // not a command: no menu
  assert.equal(slashMenu('/param ', { commands: COMMANDS.filter(row => row.name !== 'param') }), null);   // not offered here
});

test('completing replaces the part typed; Enter completes a part and runs a whole name', () => {
  assert.equal(completeWith('/param wi', 'width'), '/param width ');
  assert.equal(completeWith('/param ', 'width'), '/param width ');
  assert.equal(completeWith('/check  geo', 'geometry.mass'), '/check  geometry.mass ');
  const partial = slashMenu('/param wi', { commands: COMMANDS, source: SOURCE });
  assert.equal(enterCompletes(partial, 0), true);
  assert.equal(enterCompletes(slashMenu('/param width', { commands: COMMANDS, source: SOURCE }), 0), false);
  assert.equal(enterCompletes(slashMenu('/param width 80 mm', { commands: COMMANDS, source: SOURCE }), 0), false);
  assert.equal(enterCompletes(slashMenu('/check ', { commands: COMMANDS, evaluators: EVALUATORS }), 0), true);   // the highlighted 'brief'
  assert.equal(enterCompletes(null), false);
});

test('parameter rows and argument names', () => {
  assert.deepEqual(parameterRows(SOURCE).map(row => row.name), ['width', 'wall', 'tilt']);
  assert.deepEqual(parameterRows(''), []);
  assert.deepEqual(argumentNames('diff', { source: SOURCE }), []);
});

test('/help lists every command with its hint and example', () => {
  const card = helpCard(COMMANDS);
  assert.equal(card.rows.length, COMMANDS.length);
  const param = card.rows.find(row => row[0].startsWith('/param'));
  assert.deepEqual(param, ['/param <name> <value>', SLASH_HELP.param.about, '/param width 80 mm']);
  assert.match(cardText(card), /\*\*Commands\*\*\n- \/new/);
});

test('/undo takes back the last Chat change, skips one already taken back, and refuses when the draft was edited after', () => {
  let stack = pushChange([], { before: 'A', label: 'first' });
  stack[0].after = 'B';
  stack = pushChange(stack, { before: 'B', label: 'second' });
  stack[1].after = 'C';
  let step = undoStep(stack, 'C');
  assert.equal(step.action, 'undo');
  assert.equal(step.change.before, 'B');
  step = undoStep(step.stack, 'B');
  assert.deepEqual([step.action, step.change.before, step.stack.length], ['undo', 'A', 0]);
  assert.equal(undoStep([], 'A').action, 'nothing');
  assert.equal(undoStep(stack, 'C edited').action, 'changed');
  const taken = undoStep(stack, 'B');   // the second was taken back by its card's Undo: the first is next
  assert.deepEqual([taken.action, taken.change.label], ['undo', 'first']);
  assert.equal(undoStep(pushChange([], { before: 'A' }), 'B').action, 'undo');   // the editor has not taken it yet: still undoable
  assert.equal(pushChange(Array.from({ length: 25 }, (_, i) => ({ before: `${i}` })), { before: 'x' }).length, 20);
});

const SKILLS = [{ name: 'sheet-metal-part', description: 'Model a part folded from sheet. Use when ...', when: ['sheet metal', 'bend'] },
  { name: 'help', description: 'A skill named like a command.', when: ['x'] }];

test('skills become /<skill> <task> commands with their own help, in the menu and in /help', () => {
  const rows = skillCommands(SKILLS);
  assert.deepEqual(rows.map(row => row.name), ['sheet-metal-part']);   // a built-in name wins
  const commands = [...COMMANDS, ...rows];
  assert.deepEqual(helpOf('sheet-metal-part', commands), { hint: '<task>', example: '/sheet-metal-part sheet metal', about: 'Hand the Chat the sheet-metal-part skill: Model a part folded from sheet.', needsArgs: true, skill: true });
  assert.equal(helpOf('param', commands), SLASH_HELP.param);
  const menu = slashMenu('/sheet-metal-part ', { commands });
  assert.deepEqual([menu.mode, menu.hint], ['args', '<task>']);
  assert.deepEqual(slashMenu('/she', { commands }).items.map(row => row.name), ['sheet-metal-part']);
  const card = helpCard(commands);
  assert.equal(card.rows.length, COMMANDS.length + 1);   // the skills are one row
  assert.match(card.rows.at(-1)[1], /sheet-metal-part.*\/skills/);
});

test('/brief alone is the Studio\'s, with words it is the window\'s; /mode and /variant read their arguments', () => {
  assert.equal(answeredByStudio('brief', ''), true);
  assert.equal(answeredByStudio('brief', 'mass under 2 kg'), false);
  assert.equal(answeredByStudio('check', 'brief'), true);
  assert.equal(answeredByStudio('plan', 'a bracket'), false);
  assert.deepEqual(['ask', 'DRAFT', 'apply', '', 'sometimes'].map(parseMode), ['ask', 'draft', 'draft', '', null]);
  assert.deepEqual(argumentNames('mode').map(row => row.name), ['ask', 'draft']);
  assert.deepEqual(parseVariant('3 a lighter bracket'), { count: 3, task: 'a lighter bracket', capped: false });
  assert.deepEqual(parseVariant('9 lighter'), { count: 3, task: 'lighter', capped: true });
  assert.deepEqual(parseVariant('1 lighter'), { count: 2, task: 'lighter', capped: true });
  assert.ok(parseVariant('lighter please').error.startsWith('Write /variant'));
  for (const name of ['plan', 'proposal', 'agent', 'variant', 'mode', 'brief', 'skills', 'redo']) assert.ok(helpCard(COMMANDS.concat({ name })).rows.some(row => row[0].startsWith(`/${name}`)), name);
});

test('/redo puts back what /undo took back, unless the draft was edited since', () => {
  let stack = pushChange([], { before: 'A', proposed: 'B', label: 'first' });
  stack[0].after = 'B';
  const undone = undoStep(stack, 'B');
  let redo = addRedo([], [undone.change]);
  let step = redoStep(redo, 'A');
  assert.deepEqual([step.action, step.change.after, step.redo.length], ['redo', 'B', 0]);
  assert.equal(redoStep(redo, 'A edited').action, 'changed');
  assert.equal(redoStep([], 'A').action, 'nothing');
  redo = addRedo([], [{ before: 'A', after: null, proposed: 'B' }]);
  assert.equal(redoStep(redo, 'A').change.proposed, 'B');   // the editor never reported it: the card's text is put back
});

test('Go back to here takes back every change from the newest to the card\'s, oldest first on the redo list', () => {
  let stack = pushChange([], { before: 'A', proposed: 'B', label: 'first' }); stack[0].after = 'B';
  stack = pushChange(stack, { before: 'B', proposed: 'C', label: 'second' }); stack[1].after = 'C';
  stack = pushChange(stack, { before: 'C', proposed: 'D', label: 'third' }); stack[2].after = 'D';
  const step = rewindTo(stack, 'D', 'C');
  assert.deepEqual([step.action, step.change.label, step.change.before, step.undone.map(row => row.label), step.stack.length], ['rewind', 'second', 'B', ['second', 'third'], 1]);
  const redo = addRedo([], step.undone);
  assert.equal(redoStep(redo, 'B').change.label, 'second');   // /redo puts them back in order
  assert.equal(rewindTo(stack, 'D edited', 'C').action, 'changed');
  assert.equal(rewindTo(stack, 'D', 'Z').action, 'nothing');
  assert.equal(rewindTo(stack, 'C', 'D').action, 'nothing');   // the third was taken back by its card's Undo already
  assert.equal(rewindTo(stack, 'C', 'B').undone.length, 2);    // then going back to the first takes back the first two
});

test('project commands join the menu and /help under their own heading, and a built-in name wins', () => {
  const rows = [
    { name: 'lighter', label: 'Make it lighter', description: 'Take weight out.', hint: '<percent>', skill: 'sheet-metal-part', checks: ['geometry.mass', 'brief'] },
    { name: 'tidy', label: 'Tidy', description: '', hint: '[what]', skill: '', checks: [] },
    { name: 'check', label: 'Mine', description: 'A clash with /check.', hint: '', checks: [] },
    { name: 'room', label: 'Mine too', description: 'A clash with the panel\'s /room.', hint: '', checks: [] },
  ];
  const project = projectCommands(rows, COMMANDS.map(row => row.name));
  assert.deepEqual(project.map(row => row.name), ['lighter', 'tidy']);
  assert.equal(project[0].label, 'Project: Make it lighter');
  assert.equal(projectCommands([{ name: 'tidy', label: 'Tidy', scope: 'plugin' }])[0].label, 'Plugin: Tidy');
  assert.equal(project[0].help.needsArgs, true);   // <percent> is needed
  assert.equal(project[1].help.needsArgs, false);   // [what] is optional
  assert.equal(project[0].help.example, '/lighter <percent>');
  assert.match(project[0].help.about, /sheet-metal-part skill.*geometry\.mass, brief/);
  const commands = [...COMMANDS, ...project];
  assert.deepEqual(slashMenu('/li', { commands }).items.map(row => row.name), ['lighter']);
  const args = slashMenu('/lighter 2', { commands });
  assert.equal(args.mode, 'args');
  assert.equal(args.hint, '<percent>');
  const help = helpCard(commands);
  const heading = help.rows.findIndex(row => row.length === 1 && row[0] === 'Project commands');
  assert.ok(heading > 0);
  assert.deepEqual(help.rows.slice(heading + 1).map(row => row[0]), ['/lighter <percent>', '/tidy [what]']);
  assert.ok(help.lines.some(line => line.includes('harness/commands')));
  assert.ok(!helpCard(COMMANDS).rows.some(row => row[0] === 'Project commands'));
  assert.match(cardText(help), /Project commands/);
});

test('a project command\'s checks run as /check arguments, each once, odd ones dropped', () => {
  assert.deepEqual(promptChecks({ checks: ['geometry.mass', 'brief', 'geometry.mass', 'rm -rf', ''] }), ['geometry.mass', 'brief']);
  assert.deepEqual(promptChecks({}), []);
  assert.deepEqual(promptChecks(null), []);
});

const MODULES = `MT Block {
  steps {
    module Geometry.Points.PointXYZ p0;
    module Geometry.Solids.Box block;
    module Geometry.Solids.Box block;
  }
}`;

test('the memory, CAD check and status commands: their hints, what needs words and what needs no open model', () => {
  for (const name of ['remember', 'forget', 'memory', 'clash', 'mates', 'explain', 'model', 'status', 'context']) {
    assert.ok(SLASH_HELP[name]?.server, name);
    assert.equal(answeredByStudio(name, 'some words'), true, name);
  }
  assert.deepEqual(['remember', 'forget', 'explain'].filter(name => SLASH_HELP[name].needsArgs), ['remember', 'forget', 'explain']);
  assert.ok(!SLASH_HELP.memory.needsArgs && !SLASH_HELP.model.needsArgs && !SLASH_HELP.clash.needsArgs);
  // a fact, the model list and the context need a project or nothing, not an open model; the CAD checks read the model on screen
  assert.deepEqual(Object.keys(SLASH_HELP).filter(name => SLASH_HELP[name].noFile).sort(), ['class', 'context', 'find', 'forget', 'memory', 'model', 'remember', 'skills', 'status']);
  assert.equal(helpOf('remember').hint, '<fact>');
  assert.equal(helpOf('clash').hint, '[clearance=2mm]');
});

test('/explain completes the modules of the model, each once', () => {
  assert.deepEqual(moduleRows(MODULES), [{ name: 'p0', detail: 'module PointXYZ' }, { name: 'block', detail: 'module Box' }]);
  assert.deepEqual(moduleRows(''), []);
  const commands = [...COMMANDS, { name: 'explain', label: 'Explain a module' }];
  assert.deepEqual(slashMenu('/explain ', { commands, source: MODULES }).items.map(row => row.name), ['p0', 'block']);
  assert.deepEqual(slashMenu('/explain bl', { commands, source: MODULES }).items.map(row => row.name), ['block']);
  assert.equal(enterCompletes(slashMenu('/explain bl', { commands, source: MODULES }), 0), true);
  assert.equal(completeWith('/explain bl', 'block'), '/explain block ');
  assert.deepEqual(argumentNames('memory', { source: MODULES }), []);
});

test('/context sends the questions and answers, not the command cards', () => {
  const turns = [{ question: 'How heavy is it?', reply: '1.2 kg', skill: 'x' }, { question: '/measure', slash: { command: 'measure' }, reply: '**Measure**' },
    { question: '', reply: '' }, { question: 'Make it lighter', reply: '' }];
  assert.deepEqual(contextTurns(turns), [{ question: 'How heavy is it?', reply: '1.2 kg' }, { question: 'Make it lighter', reply: '' }]);
  assert.deepEqual(contextTurns(), []);
});

test('/help lists the new commands with their examples', () => {
  const card = helpCard(['remember', 'forget', 'memory', 'clash', 'mates', 'explain', 'model', 'status', 'context'].map(name => ({ name, label: name })));
  assert.deepEqual(card.rows.map(row => row[0]), ['/remember <fact>', '/forget <fact or words>', '/memory', '/clash [clearance=2mm]', '/mates', '/explain <module>', '/model [model name]', '/status', '/context']);
  assert.ok(card.rows.every(row => row[2].startsWith(row[0].split(' ')[0])));
  assert.ok(card.lines[0].includes('/remember, /forget and /memory'));
});

test('every name the Chat panel uses from slashCommands.js is imported (SLASH_HELP was used in the / menu but not imported)', () => {
  const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
  const exported = readFileSync(new URL('./src/chat/slashCommands.js', import.meta.url), 'utf8');
  const imported = new Set((panel.match(/import \{([^}]*)\} from '\.\/chat\/slashCommands\.js'/) || ['', ''])[1].split(',').map(name => name.trim()).filter(Boolean));
  const names = [...exported.matchAll(/export (?:const|function) ([A-Za-z_]\w*)/g)].map(match => match[1]);
  for (const name of names) if (new RegExp(`\b${name}\b`).test(panel.replace(/import \{[^}]*\} from '\.\/chat\/slashCommands\.js';/, ''))) assert.ok(imported.has(name), `${name} is used in ChatPanel.jsx but not imported`);
});
