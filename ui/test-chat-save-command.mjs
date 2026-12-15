// Save as command and typed arguments in the window (src/chat/saveCommand.js, slashCommands.js projectCommandHelp, the form and its
// place in ChatPanel.jsx). The Studio checks again (tests/test_chat_command_args.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { argumentsProblem, commandNameProblem, detectValues, savePayload, suggestName, withArgument } from './src/chat/saveCommand.js';
import { projectCommandHelp, projectCommands, slashMenu } from './src/chat/slashCommands.js';

const SOURCE = `MT Block {
  parameters {
    parameter Length width default 80 mm;
    parameter Length wall default 3 mm;
  }
  steps {
    module Geometry.Solids.Box block;
  }
}`;

test('a command name is checked as the Studio checks a file name', () => {
  assert.equal(commandNameProblem('make-lighter'), '');
  for (const bad of ['', 'Make', '../x', 'a/b', 'x.md', '-x', 'a'.repeat(41), '1x']) assert.ok(commandNameProblem(bad), bad);
  assert.match(commandNameProblem('check'), /built-in/);
  assert.match(commandNameProblem('lighter', ['lighter']), /taken/);
  assert.equal(suggestName('Make the bracket 20% lighter, please'), 'bracket-lighter');
  assert.equal(suggestName('2 + 2?'), 'my-command');
});

test('numbers with units are offered as typed arguments, named by the word before them', () => {
  const found = detectValues('Make the wall 3 mm, tilt 15 deg, mass under 2 kg, an M6 hole and 4 holes, 20% lighter');
  assert.deepEqual(found.map(value => [value.text, value.type, value.name]),
    [['3 mm', 'length', 'wall'], ['15 deg', 'angle', 'tilt'], ['2 kg', 'mass', 'mass'], ['4', 'number', 'value'], ['20%', 'number', 'value2']]);
  const body = withArgument('Make the wall 3 mm thick and 3 mm wide', found[0], 'wall');
  assert.equal(body, 'Make the wall $wall thick and 3 mm wide');
  assert.equal(argumentsProblem([{ name: 'wall', type: 'length', default: '3 mm' }], body), '');
  assert.match(argumentsProblem([{ name: 'wall', type: 'length' }], 'no placeholder'), /does not use \$wall/);
  assert.match(argumentsProblem([{ name: 'w', type: 'volume' }], '$w'), /type/);
  assert.match(argumentsProblem([{ name: 'w', type: 'mass', default: '2 "kg"' }], '$w'), /quotes/);
  assert.match(argumentsProblem([{ name: 'w', type: 'mass' }, { name: 'w', type: 'mass' }], '$w'), /twice/);
  assert.deepEqual(savePayload({ name: ' wall ', description: 'd', body: 'b $wall', rows: [{ name: 'wall', type: 'length', default: '' }], sourcePath: 'User Library/P/A.mt', project: 'P' }),
    { name: 'wall', description: 'd', body: 'b $wall', source_path: 'User Library/P/A.mt', project: 'P', arguments: [{ name: 'wall', type: 'length' }] });
});

test('typed arguments make the hint, say whether words are needed and complete a first name argument', () => {
  const row = { name: 'thicker', label: 'Thicker', description: 'Thicken a wall.', hint: '<which: parameter> [by: length = 1 mm]',
    arguments: [{ name: 'which', type: 'parameter', default: '' }, { name: 'by', type: 'length', default: '1 mm' }] };
  const help = projectCommandHelp(row);
  assert.equal(help.needsArgs, true);
  assert.equal(help.complete, 'parameters');
  assert.equal(projectCommandHelp({ ...row, arguments: [{ name: 'by', type: 'length', default: '1 mm' }], hint: '[by: length = 1 mm]' }).needsArgs, false);
  assert.equal(projectCommandHelp({ name: 'plain', hint: '<percent>' }).needsArgs, true);   // no typed arguments: as before
  const commands = projectCommands([row]);
  const menu = slashMenu('/thicker wa', { commands, source: SOURCE });
  assert.equal(menu.hint, row.hint);
  assert.deepEqual(menu.items.map(item => item.name), ['wall']);
  const modules = slashMenu('/part-of b', { commands: projectCommands([{ name: 'part-of', hint: '<m: module>', arguments: [{ name: 'm', type: 'module', default: '' }] }]), source: SOURCE });
  assert.deepEqual(modules.items.map(item => item.name), ['block']);
});

test('the panel offers Save as command on a turn, sends the draft with a project command, and the route is window-only', () => {
  const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /<SaveAsCommand question=\{turn\.question\}[^\n]*project=\{fileProject\}[^\n]*onSaved=\{\(\) => setSkillRows\(null\)\}/);
  assert.match(panel, /command: 'prompt', name, args, source_path: sourcePath, source \}/);
  const form = readFileSync(new URL('./src/chat/SaveCommandForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /api\('\/api\/chat\/commands\/save'/);
  const server = readFileSync(new URL('../mtstudio/studio/studio_server.py', import.meta.url), 'utf8');
  assert.match(server, /route == '\/api\/chat\/commands\/save'[\s\S]{0,400}from_window=self\.headers\.get\('X-MT-Transport'\) == 'shared-workspace-v1'/);
});
