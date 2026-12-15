// /find, /class and /material (src/chat/slashCommands.js, answered by mtstudio/studio/chat/slash.py): in the / menu and /help, the
// Studio's class and material names completed after /class and /material, the card's links and example, and the panel's wiring.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { answeredByStudio, argumentNames, cardText, completeWith, enterCompletes, helpCard, SERVER_COMMANDS, SLASH_HELP, slashMenu } from './src/chat/slashCommands.js';

const NAMES = ['find', 'class', 'material'];
const COMMANDS = ['help', 'param', 'explain', ...NAMES].map(name => ({ name, label: name }));
const LOOKUP = {
  classes: [{ name: 'Box', detail: 'Native axis-aligned box' }, { name: 'BooleanUnion', detail: 'Joins bodies' }, { name: 'FilletEdges', detail: 'Rounds edges' }],
  materials: [{ name: 'Aluminium 6061', detail: '2700 kg/m³ · metal' }, { name: 'Aluminium 7075', detail: '2810 kg/m³ · metal' }, { name: 'Steel', detail: '7850 kg/m³ · metal' }],
};

test('the three are Studio commands with a hint and an example, /find and /class with no model open', () => {
  for (const name of NAMES) {
    assert.ok(SERVER_COMMANDS.includes(name), name);
    assert.ok(SLASH_HELP[name].example.startsWith(`/${name} `), name);
    assert.ok(answeredByStudio(name, 'x'), name);
  }
  assert.ok(SLASH_HELP.find.noFile && SLASH_HELP.class.noFile && !SLASH_HELP.material.noFile);
  assert.ok(SLASH_HELP.find.needsArgs && SLASH_HELP.class.needsArgs && !SLASH_HELP.material.needsArgs);   // /material alone lists the model's
  assert.deepEqual(slashMenu('/fi', { commands: COMMANDS }).items.map(row => row.name), ['find']);
  const rows = helpCard(COMMANDS).rows.map(row => row[0]);
  assert.ok(rows.includes('/find <words | output type>') && rows.includes('/class <Name>') && rows.includes('/material [module] [name]'), rows.join(', '));
});

test('/class completes the class names and /material the material table the Studio sends', () => {
  assert.deepEqual(argumentNames('class', { names: LOOKUP }).map(row => row.name), ['Box', 'BooleanUnion', 'FilletEdges']);
  assert.deepEqual(slashMenu('/class Bo', { commands: COMMANDS, names: LOOKUP }).items.map(row => row.name), ['Box', 'BooleanUnion']);
  assert.deepEqual(slashMenu('/class ', { commands: COMMANDS }).items, []);   // not read yet: the hint only
  const menu = slashMenu('/material alu', { commands: COMMANDS, names: LOOKUP });
  assert.deepEqual(menu.items.map(row => row.name), ['Aluminium 6061', 'Aluminium 7075']);
  assert.ok(enterCompletes(menu, 0));
  assert.equal(completeWith('/material alu', 'Aluminium 6061'), '/material Aluminium 6061 ');
  assert.equal(slashMenu('/material Aluminium 6061 ', { commands: COMMANDS, names: LOOKUP }).items.length, 0);   // the name is whole: Enter runs it
  assert.deepEqual(argumentNames('find', { names: LOOKUP }), []);   // /find takes words, nothing to complete
});

test('a /class card copies with its example as code', () => {
  const text = cardText({ command: 'class', title: 'Box (Geometry.Solids.Box)', rows: [['Inputs'], ['corner', 'Point · required', '']], lines: ['A box.'], example: 'module Geometry.Solids.Box arm;' });
  assert.match(text, /```\nmodule Geometry\.Solids\.Box arm;\n```/);
  assert.equal(cardText({ command: 'find', title: 'T', rows: [], lines: [] }), '**T**');
});

test('the panel lists the commands, reads the names once and runs a clicked row; the card draws links and the example', () => {
  const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
  for (const name of NAMES) assert.match(panel, new RegExp(`\\{ name: '${name}', label: '[^']+', icon: \\w+, local: true, server: true \\}`), name);
  assert.match(panel, /import \{[^}]*\bSLASH_HELP\b[^}]*\} from '\.\/chat\/slashCommands\.js'/);   // the menu reads it
  assert.match(panel, /slashMenu\(text, \{[^}]*names: lookupNames/);
  assert.match(panel, /JSON\.stringify\(\{ command: argMenu\.command, complete: kind \}\)/);
  assert.match(panel, /onCommand=\{typed => runSlash\(typed\)\}/);
  const card = readFileSync(new URL('./src/chat/SlashCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /card\.row_commands\?\.\[i\] && onCommand/);
  assert.match(card, /card\.example && <pre/);
  assert.match(card, /Boolean\(card\.plain\)/);
});
