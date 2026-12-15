// The Models page is one table (agentic/modelTable.js), and every Agentic page has the one header (agentic/PageHead.jsx).
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';
import { modelRows, placeOfModel, scoreOf } from './src/agentic/modelTable.js';

const endpoint = 'http://127.0.0.1:11434';
const installed = [{ name: 'big:27b', tools: true, completion: true, size_gb: 17 }, { name: 'mid:9b', tools: true, completion: true }, { name: 'embed', tools: true, completion: false, embedding_only: true }];
const agents = [{ id: 'chat', model: 'big:27b', provider: 'ollama', endpoint: `${endpoint}/v1`, source: 'preferences' }, { id: 'design', model: 'big:27b', provider: 'ollama', endpoint, source: 'largest installed', chosen: '' },
  { id: 'reader', model: 'gone:1b', provider: 'ollama', endpoint, chosen: 'gone:1b' }, { id: 'helper', model: 'mid:9b', provider: 'ollama', endpoint, chosen: '' }, { id: 'subagent', model: 'big:27b', provider: 'ollama' }];
const data = { benchmarks: { a: { label: 'Design' }, b: { label: 'Real tasks' } }, ladder: [], skill_evals: { x: { model: 'only:evals', with: { passed: 3, of: 4 }, without: { passed: 1, of: 4 }, date: '2026-12-10' } },
  scores: [{ model: 'big:27b', bench: 'a', passed: 5, of: 5, date: '2026-12-01' }, { model: 'big:27b', bench: 'b', passed: 4, of: 7, date: '2026-12-01' }, { model: 'old:1b', bench: 'a', passed: 1, of: 5, date: '2026-01-01', old: true }] };

test('one row for each model, the used ones first', () => {
  const rows = modelRows({ agents, installed, endpoint, data, status: { loaded: true } });
  assert.deepEqual(rows.map(row => row.name), ['big:27b', 'gone:1b', 'mid:9b', 'only:evals', 'old:1b']);
  assert.deepEqual(rows[0].used.map(used => [used.job, used.auto]), [['Chat', false], ['Agent runs', true]]);
  assert.equal(rows[0].state, 'In memory');
  assert.deepEqual([rows[1].state, rows[1].stateKind, rows[1].can], ['Not installed', 'bad', false]);      // chosen, but not there
  assert.equal(rows[2].state, 'Installed');
  assert.equal(rows[4].place, 'Not here');
});

test('a score adds up the agent tasks, and says what each was', () => {
  const score = scoreOf('big:27b', data);
  assert.deepEqual([score.passed, score.of, score.kind, score.old], [9, 12, 'agent tasks', false]);
  assert.match(score.lines[1].text, /^Real tasks: 4 of 7/);
  assert.equal(scoreOf('old:1b', data).old, true);
  assert.equal(scoreOf('only:evals', data).kind, 'skill tasks');
  assert.equal(scoreOf('mid:9b', data), null);
});

test('where a model runs is said plainly', () => {
  assert.equal(placeOfModel({ endpoint }), 'This PC');
  assert.equal(placeOfModel({ endpoint: 'http://10.0.0.5:11434' }), '10.0.0.5:11434');
  assert.equal(placeOfModel({ endpoint, name: 'gpt-oss:120b-cloud' }), 'Ollama cloud, online');
  assert.equal(placeOfModel({ provider: 'anthropic' }), 'Anthropic, online');
  assert.equal(placeOfModel({ provider: 'compatible', endpoint: 'https://api.example.com/v1', outside: 'api.example.com' }), 'api.example.com, online');
});

test('a model picked in the Chat menu answers there, and the Studio one waits', () => {
  const rows = modelRows({ agents, installed, endpoint, data, picked: { name: 'opencode/x', label: 'OpenCode: x', online: true } });
  assert.deepEqual(rows.find(row => row.name === 'opencode/x').used[0].job, 'Chat');
  assert.match(rows.find(row => row.name === 'big:27b').used[0].off, /when no other is picked/);
});

test('every Agentic page puts its project and buttons in the shared header', () => {
  const folder = new URL('./src/agentic/', import.meta.url), read = name => readFileSync(new URL(name, folder), 'utf8');
  assert.match(read('AgenticWorkspace.jsx'), /<PageHead key=\{active\.id\}/);
  for (const name of readdirSync(folder).filter(file => file.endsWith('.jsx') && !['PageHead.jsx', 'FeedbackTab.jsx'].includes(file))) {
    const text = read(name);
    assert.doesNotMatch(text, /<header className="ag-bar">/, `${name} draws a header of its own`);
    for (const found of text.matchAll(/<(?:Project)?Picker projects=/g)) assert.match(text.slice(0, found.index), /<PageActions>\s*$/, `${name}: the project picker is outside the shared header`);
  }
});
