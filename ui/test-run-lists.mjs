// Proposals since 2026-12-13: the runs first, as a list or as a tree (the old Missions page), and the ask form behind a button.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { agenticPages } from './src/commandMap.js';
import { firstRun, missionMatches, modelRollup, optionsSet, runMatches } from './src/agentic/runLists.js';

const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const node = (id, status, more = {}) => ({ id, status, model: 'a:4b', kind: 'agent', usage: { seconds: 60 }, children: [], ...more });
const handedOver = { id: 'm', task: 'Make the plate lighter', source_path: 'User Library/Rig/Plate.mt', models: ['a:4b', 'b:27b'], outcome: 'proposed',
  tree: [node('1', 'failed', { children: [node('2', 'proposed', { model: 'b:27b' }), node('3', 'answered', { kind: 'helper' })] })] };

test('a run is found by its task, file, model or agent, and by what came of it', () => {
  const row = { id: '1', task: 'Make the plate lighter', source_path: 'User Library/Rig/Plate.mt', model: 'a:4b', agent: 'welder', status: 'checking' };
  assert.ok(runMatches(row, { text: 'LIGHTER ' })); assert.ok(runMatches(row, { text: 'plate.mt' })); assert.ok(runMatches(row, { text: 'welder' }));
  assert.ok(!runMatches(row, { text: 'bracket' }));
  assert.ok(runMatches(row, { state: 'working' })); assert.ok(!runMatches(row, { state: 'proposed' }));
});

test('an ask stays in the tree when any of its runs is in the state asked for', () => {
  assert.ok(missionMatches(handedOver, { state: 'proposed' }));
  assert.ok(missionMatches(handedOver, { state: 'failed' }));   // the run it was handed over from: the list shows it, so the tree does too
  assert.ok(!missionMatches(handedOver, { state: 'merged' })); assert.ok(!missionMatches(handedOver, { state: 'answered' }));   // only its helper answered
  assert.ok(missionMatches(handedOver, { text: 'b:27b' }));
});

test('the page opens on what waits for a decision, else on the newest run', () => {
  assert.equal(firstRun([{ id: 'new', status: 'merged' }, { id: 'old', status: 'proposed' }]), 'old');
  assert.equal(firstRun([{ id: 'new', status: 'merged' }, { id: 'old', status: 'failed' }]), 'new');
  assert.equal(firstRun([]), '');
});

test('the table by model counts agent and Chat runs, not helpers', () => {
  const rows = modelRollup([handedOver]);
  assert.deepEqual(rows.map(row => [row.model, row.runs, row.proposed, row.failed]), [['a:4b', 1, 0, 1], ['b:27b', 1, 1, 0]]);
});

test('what is set under Options is said beside the word', () => {
  const plain = { steps: '', minutes: '', variants: 1, planFirst: false, safe: false, escalate: true, showThinking: false };
  assert.equal(optionsSet(plain), '');
  assert.equal(optionsSet({ ...plain, steps: '12', variants: '3', safe: true, escalate: false }), '12 edit steps, 3 variants, safe moves only, no hand-over');
  assert.equal(optionsSet({ ...plain, variants: '3', planFirst: true }), 'plan first');   // plan first makes one variant
});

test('Missions is gone as a page, and its old address opens the tree', () => {
  assert.match(read('actions.js'), /action === 'agentic:missions'\) \{ runAction\('agentic:proposals:tree'\)/);
  assert.match(read('agentic/ProposalsTab.jsx'), /command\?\.name === 'tree'\) show\('tree'\)/);
  assert.doesNotMatch(read('agentic/AgenticWorkspace.jsx'), /id: 'missions'/);
  assert.match(read('agentic/AgenticWorkspace.jsx'), /kept !== 'missions'/);   // a screen last left on Missions opens on Proposals
  assert.doesNotMatch(read('commandMap.js'), /agentic:missions/);
});

test('the search (Ctrl+K) finds the Agentic pages, the tree under its old name, and the ask form', () => {
  const rows = agenticPages(), labels = rows.map(row => row.label);
  for (const name of ['Proposals', 'Agents', 'Skills', 'Models', 'Automations', 'Plugins', 'Ask an agent']) assert.ok(labels.includes(`Agentic: ${name}`), name);
  assert.equal(rows.find(row => /Missions/.test(row.label)).action, 'agentic:proposals:tree');
  assert.equal(new Set(rows.map(row => row.action)).size, rows.length);
});
