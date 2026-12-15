// /goal <sentence> in the Chat (request item 30): the / menu and /help offer it, the panel sends it to the Studio (/api/chat/slash, command
// 'goal'), and the card's buttons add the requirement to the Brief and start a run whose goal is that requirement. No browser.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { goalRunBody, helpCard, helpOf, parseSlash, SERVER_COMMANDS, SLASH_HELP, slashMenu } from './src/chat/slashCommands.js';

const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
const actions = readFileSync(new URL('./src/chat/GoalActions.jsx', import.meta.url), 'utf8');
const COMMANDS = ['help', 'brief', 'goal', 'proposal'].map(name => ({ name, label: name }));

test('/goal is in the / menu with its argument hint, and in /help', () => {
  assert.equal(SLASH_HELP.goal.hint, '<requirement in words>');
  assert.ok(SLASH_HELP.goal.example.startsWith('/goal '));
  assert.equal(SLASH_HELP.goal.needsArgs, true);
  assert.ok(!SERVER_COMMANDS.includes('goal'));   // the panel sends it itself, so the card can carry its buttons
  assert.deepEqual(slashMenu('/go', { commands: COMMANDS }).items.map(row => row.name), ['goal']);
  const menu = slashMenu('/goal ', { commands: COMMANDS });
  assert.equal(menu.mode, 'args');
  assert.equal(menu.hint, '<requirement in words>');
  const row = helpCard(COMMANDS).rows.find(item => item[0].startsWith('/goal'));
  assert.deepEqual(row, ['/goal <requirement in words>', SLASH_HELP.goal.about, '/goal keep the mass under 2 kg']);
  assert.deepEqual(parseSlash('/goal keep the mass under 2 kg'), { name: 'goal', args: 'keep the mass under 2 kg', words: ['keep', 'the', 'mass', 'under', '2', 'kg'] });
  assert.equal(helpOf('goal'), SLASH_HELP.goal);
});

test('the run request names the requirement as its goal and the card\'s task', () => {
  const card = { project: 'Bracket', task: 'Meet the requirement: keep the mass under 2 kg', source_path: 'User Library/Bracket/Bracket.mt' };
  assert.deepEqual(goalRunBody(card, { id: 'R3', model: 'qwen3.8', planFirst: true }),
    { project: 'Bracket', source_path: 'User Library/Bracket/Bracket.mt', task: 'Meet the requirement: keep the mass under 2 kg', model: 'qwen3.8', goal: 'R3', plan_first: true });
  assert.equal(goalRunBody(card, { id: 'R1', sourcePath: 'User Library/Bracket/Other.mt' }).source_path, 'User Library/Bracket/Other.mt');
  assert.equal(goalRunBody(card, { id: 'R1' }).plan_first, false);
});

test('the panel wires /goal to the Studio and the card to the Brief and the run', () => {
  assert.match(panel, /\{ name: 'goal', label: [^}]*run: \(args, typed\) => startGoal\(args, typed\) \}/);
  assert.match(panel, /const startGoal = async/);
  assert.match(panel, /JSON\.stringify\(\{ command: 'goal', args, source_path: sourcePath, source \}\)/);
  assert.match(panel, /if \(card\.unparsed\) openBriefWith\(/);   // not read: the Brief's Add requirement form with the words
  assert.match(panel, /command: 'add', text, at:/);
  assert.match(panel, /turn\.slash\.command === 'goal' && turn\.slash\.requirement && <GoalActions/);
  assert.match(actions, /'\/api\/harness\/requirement'/);   // the person adds it: the Chat never writes the Brief on its own
  assert.match(actions, /onClick=\{add\}[^>]*>.*Add to the Brief/);
  assert.match(actions, /'\/api\/harness\/runs\/start'.*goalRunBody\(card, \{ id: onBrief/);
  assert.match(actions, /Start a run until this passes/);
  assert.match(actions, /agentic:proposals:run=\$\{state\.run\}/);   // the link to the run (ProposalsTab reads run=<id>)
  assert.match(actions, /Plan first/);
});
