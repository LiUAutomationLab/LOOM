// Agentic audit round 5 (docs/audits/AGENTIC_WORKSPACE_AUDIT_2026-12-18.md): what the pages send
import assert from 'node:assert/strict';
import test from 'node:test';
import { serverRow } from './src/agentic/mcpCommand.js';

test('a url server carries header names, a program env names, never values (PG-027)', () => {
  assert.deepEqual(serverRow({ id: 'plm', where: 'http://127.0.0.1:9/mcp', allow: 'find', secrets: 'Authorization' }),
    { label: 'plm', allow: ['find'], url: 'http://127.0.0.1:9/mcp', headers: ['Authorization'] });
  assert.deepEqual(serverRow({ id: 'plm', where: 'npx server', allow: '', secrets: 'PLM_TOKEN, PLM_URL' }),
    { label: 'plm', allow: [], command: ['npx', 'server'], env: ['PLM_TOKEN', 'PLM_URL'] });
  assert.equal('env' in serverRow({ id: 'x', where: 'npx server', allow: '' }), false);
});

// ---- batch D: the Chat
import { groupedMenu } from './src/chat/slashCommands.js';
import { diffHunks, withHunks } from './src/chat/diffHunks.js';
import { mentionRows } from './src/chat/mentions.js';
import { liveBuildOf, liveBuildsElsewhere, setLiveBuild } from './src/chat/liveBuilds.js';

test('the / menu comes in groups, skills folded until a letter is typed (LD-003)', () => {
  const items = [{ name: 'new' }, { name: 'live' }, { name: 'check' }, { name: 'skills', label: 'The skills' }, { name: 'agent' }, { name: 'proposal' },
    { name: 'gearbox', skill: 'gearbox' }, { name: 'lighten', prompt: 'lighten' }];
  const none = groupedMenu(items, '');
  assert.deepEqual(none.map(row => row.name), ['live', 'proposal', 'check', 'new', 'skills', 'lighten']);
  assert.equal(none.find(row => row.name === 'skills').label, 'Skills (1)');
  assert.deepEqual(groupedMenu(items, 'g').map(row => [row.name, row.group]).at(-1), ['gearbox', 'Skills']);
});

test('a change in parts: only the ticked parts go in (CH-012)', () => {
  const before = 'a\nb\nc\nd\ne\nf\ng\nh', after = 'a\nB\nc\nd\ne\nf\ng\nH';
  assert.equal(diffHunks(before, after, 1).count, 2);
  assert.equal(withHunks(before, after, new Set([0])), 'a\nB\nc\nd\ne\nf\ng\nh');
  assert.equal(withHunks(before, after, new Set([1])), 'a\nb\nc\nd\ne\nf\ng\nH');
  assert.equal(withHunks(before, after, new Set([0, 1])), after);
});

test('@ offers requirements, runs, documents and classes (CH-024)', () => {
  const rows = mentionRows({ models: [{ id: 'User Library/A/Documents/Spec.mt', kind: 'document' }],
    more: { requirements: [{ id: 'R1', title: 'Light' }], runs: [{ id: '20261219-120000-ab12', task: 'lighter', status: 'merged' }], classes: [{ name: 'Box' }] } });
  assert.deepEqual(rows.map(row => [row.kind, row.label]), [['document', 'Spec'], ['requirement', 'R1'], ['run', 'run-120000-ab12'], ['class', 'Box']]);
});

test('one live build per file, several files at once (CH-017)', () => {
  globalThis.window = globalThis.window || {};
  setLiveBuild('A.mt', true, 'r1'); setLiveBuild('B.mt', true, 'r2', false);
  assert.equal(liveBuildOf('A.mt').run, 'r1');
  assert.deepEqual(liveBuildsElsewhere('A.mt').map(row => [row.path, row.local]), [['B.mt', false]]);
  setLiveBuild('A.mt', false);
  assert.equal(liveBuildOf('A.mt'), null);
});

// ---- batch E: the Agentic pages
import { runMatches, inWhen } from './src/agentic/runLists.js';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';
const source = path => readSource(new URL(path, import.meta.url), 'utf8');

test('runs filter by model and by when (PG-022)', () => {
  const now = Date.parse('2026-12-19T12:00:00Z');
  assert.equal(inWhen('2026-12-18T12:00:00Z', 'week', now), true);
  assert.equal(inWhen('2026-11-01T12:00:00Z', 'week', now), false);
  assert.equal(inWhen('', 'week', now), false);
  assert.equal(inWhen('', '', now), true);
  const row = { status: 'proposed', model: 'qwen3.8:27b', task: 'lighter', created: new Date().toISOString() };
  assert.equal(runMatches(row, { model: 'qwen3.8:27b' }), true);
  assert.equal(runMatches(row, { model: 'other' }), false);
  assert.equal(runMatches(row, { when: 'today' }), true);
});

test('the pages carry the batch E parts', () => {
  const proposals = source('./src/agentic/ProposalsTab.jsx'), agents = source('./src/agentic/AgentsPages.jsx'), automations = source('./src/agentic/AutomationsPage.jsx');
  const workspace = source('./src/agentic/AgenticWorkspace.jsx'), brief = source('./src/agentic/BriefTab.jsx'), outside = source('./src/OutsideAgentsSettings.jsx');
  assert.match(proposals, /<InboxPanel /);                                 // LD-006
  assert.match(proposals, /function runStateLine[\s\S]*?Lost at a Studio restart/);   // HB-033
  assert.doesNotMatch(proposals, /run\.status === 'waiting' \|\| \(LIVE/);  // waiting means a question for the person, not the GPU
  assert.match(proposals, /\/api\/harness\/runs\/archive/);                 // PG-023
  assert.match(agents, /export function pickerMode/);                      // PG-028
  assert.match(agents, /function spendLine/);                              // PG-025
  assert.match(automations, /\/api\/harness\/automations\/pause/);         // PG-026
  assert.match(workspace, /branch-merge/);                                 // PG-020
  assert.match(workspace, /Older versions/);                               // PG-021
  assert.match(workspace, /OUTSIDE_TABS/);                                 // PG-031
  assert.match(brief, /\/api\/harness\/sources\/save/);                    // PG-019
  assert.match(brief, /\/api\/harness\/evidence\/assert/);
  assert.match(outside, /Made by outside agents/);                         // TL-027
});

// ---- UI audit 2026-12-19 (docs/audits/AGENTIC_UI_AUDIT_2026-12-19.md)
test('the UI audit fixes stay in', () => {
  const css = ['./src/agentic/agentic.css', './src/agentic/agents.css', './src/agentic/proposals.css'].map(source).join('\n');
  assert.doesNotMatch(css, /var\(--k-/);                                      // UI-01: --k-* is the Chat's own, not the Agentic pages'
  assert.match(source('./src/agentic/BriefTab.jsx'), /aria-label=\{`Add to \$\{heading\}`\} title=/);   // UI-02
  const agents = source('./src/agentic/AgentsPages.jsx');
  assert.match(agents, /className="ag-access" aria-label=/);                 // UI-03
  assert.match(agents, /row\.tools !== false && !row\.embedding_only/);      // UI-04
  assert.doesNotMatch(agents, /local models cost nothing/);                  // UI-06
  const workspace = source('./src/agentic/AgenticWorkspace.jsx');
  assert.match(workspace, /there is nothing to merge/);                     // UI-07
  assert.match(workspace, /event\.key === 'Escape'\) setBranchMenu\(false\)/);   // UI-08
  assert.match(source('./src/agentic/AutomationsPage.jsx'), /required=\{form\.trigger === 'schedule'\}/);   // UI-09
  assert.match(source('./src/chat/chatPanel.css'), /\.mtc-menu \.mtc-row > span \{ white-space: normal/);   // UI-10
  assert.doesNotMatch(source('./src/ChatPanel.jsx'), /Design-agent variants/);   // UI-11
});
