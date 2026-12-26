import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { answersOf, askedToMake, chosenModel, fromMissingTool, keepModel, MAKERS, modelChoices, modelFields } from './src/agentic/makerModel.js';
import { helpOf, parseSlash, SLASH_HELP } from './src/chat/slashCommands.js';
import { readSource } from './testSource.mjs';

// 2026-12-14: New skill and New plugin: one form on the Skills page, the Plugins page and in the Chat. A model drafts, only the person saves.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const form = read('./src/agentic/MakerForm.jsx'), skills = read('./src/agentic/AgentsPages.jsx'), plugins = read('./src/PluginsSettings.jsx'), chat = read('./src/ChatPanel.jsx');

test('a message that asks for a skill or plugin is recognised, and nothing else is', () => {
  for (const [said, kind] of [['Make a skill for cast housings', 'skill'], ['can you create a new plugin that adds feet', 'plugin'], ["Please, I'd like a skill that checks welds", 'skill'],
    ['I want you to write a small plug-in with a button', 'plugin'], ["let's make another skill for gears", 'skill']]) assert.deepEqual(askedToMake(said), { kind, words: said }, said);
  for (const said of ['what is a skill?', 'how do I make a skill', 'make a plug for the tube', 'use the weldment skill', 'make a bracket', 'Is there a plugin for gears?', 'create a skillet', 'turn off the plugin', ''])
    assert.equal(askedToMake(said), null, said);
  assert.deepEqual(askedToMake('Can you make a skill, please?'), { kind: 'skill', words: 'Can you make a skill, please?' });
  assert.deepEqual(askedToMake('make a plugin'), { kind: 'plugin', words: '' });   // does not say what for: the form opens empty
});

test('the model list says what leaves this computer', () => {
  const [here, online] = modelChoices({ installed: true, use: 'all', models: [{ id: 'opencode/muse', label: 'muse', online: true }, { id: 'ollama/qwen', label: 'qwen', online: false }, { id: 'ollama/kimi:cloud', label: 'kimi', online: true }] },
    { models: [{ name: 'qwen' }, { name: 'kimi:cloud' }, { name: 'nomic-embed-text:latest' }] }, 'oc:opencode/muse');
  assert.deepEqual(here.rows.map(row => row.value), ['st:', 'st:qwen']);
  assert.deepEqual(online.rows.map(row => row.value), ['oc:opencode/muse', 'st:kimi:cloud']);
  assert.match(online.label, /leave this computer/);
  assert.equal(modelChoices({ installed: true, use: 'local', models: [{ id: 'opencode/muse', online: true }] }, null, 'st:').length, 1);   // online models switched off in Preferences
  assert.ok(modelChoices(null, null, 'oc:opencode/muse').some(group => group.rows.some(row => row.value === 'oc:opencode/muse')));   // the one in use is always listed
});

test('the model picked is remembered, and goes to the server as the Chat sends its own', () => {
  const kept = new Map(), store = { getItem: key => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, value) };
  keepModel('oc:opencode/muse', store);
  assert.equal(chosenModel(store), 'oc:opencode/muse');
  assert.deepEqual(modelFields('oc:opencode/muse'), { opencode: 'opencode/muse', model: '' });
  assert.deepEqual(modelFields('st:qwen3.8:27b'), { opencode: '', model: 'qwen3.8:27b' });
});

test('a question left open is sent as open', () => {
  assert.deepEqual(answersOf([{ question: 'Which iron?' }, { question: 'How big?' }], { 'Which iron?': ' Grey ' }), [{ question: 'Which iron?', answer: 'Grey' }, { question: 'How big?', answer: '' }]);
  assert.match(fromMissingTool({ title: 'Thread a hole', steps: ['a', 'b'] }), /a; b/);
});

test('the button is at the top of both pages, and the Chat has both commands', () => {
  assert.match(skills, /<PageActions>[\s\S]{0,400}New skill<\/button><\/PageActions>/);
  assert.match(plugins, /<PageActions>[\s\S]{0,400}New plugin<\/button><\/PageActions>/);
  for (const kind of ['skill', 'plugin']) {
    assert.ok(SLASH_HELP[`new-${kind}`].example.startsWith(`/new-${kind} `));
    assert.ok(!SLASH_HELP[`new-${kind}`].needsArgs && helpOf(`new-${kind}`));
    assert.equal(parseSlash(`/new-${kind} for gears`).name, `new-${kind}`);
    assert.ok(chat.includes(`name: 'new-${kind}'`));
    assert.ok(MAKERS[kind].page.startsWith('agentic:'));
  }
  assert.match(chat, /Ask the assistant instead/);   // a message taken for one by mistake still reaches the assistant
});

test('only Save writes anything, what is wrong is said first, and a name in use is never saved over', () => {
  assert.equal(form.split("'/api/harness/skills/from-runs/save'").length, 2);
  assert.equal(form.split("'/api/plugins/from-words/save'").length, 2);
  const save = form.slice(form.indexOf('const save = '), form.indexOf('const discard = '));
  assert.ok(save.includes('from-runs/save') && save.includes('from-words/save'));
  assert.ok(save.indexOf('await check()') > 0 && save.indexOf('await check()') < save.indexOf('from-runs/save'));
  assert.match(form, /disabled=\{Boolean\(busy\) \|\| Boolean\(job\) \|\| !name \|\| taken\}/);
});
