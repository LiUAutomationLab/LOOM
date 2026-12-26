import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09: automations became workflows a person writes (or a plugin brings), and Plugins and MCP / Outside agents got pages in the
// Agentic workspace. The pages reuse the Preferences components (no second copy of their logic), and an automation's commands only propose.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const workspace = read('./src/agentic/AgenticWorkspace.jsx'), page = read('./src/agentic/AutomationsPage.jsx'), commands = read('./src/commandMap.js');
const prefs = read('./src/PreferencesDialog.jsx'), plugins = read('./src/PluginsSettings.jsx'), proposals = read('./src/agentic/ProposalsTab.jsx');

test('the Agentic workspace has Plugins and MCP / Outside agents pages with page text', () => {
  assert.match(workspace, /\{ id: 'plugins', label: 'Plugins', icon: Plug, text: '[^']{20,60}', info: '[^']{40,}' \}/);
  assert.match(workspace, /\{ id: 'mcp', label: 'Outside agents', icon: Cable, text: '[^']{20,60}', info: '[^']{40,}' \}/);
  assert.match(workspace, /const AGENT_PAGES = \[[^\]]*'plugins'[^\]]*'mcp'/);
});

test('the pages reuse the Preferences components, which stay in Preferences', () => {
  assert.match(workspace, /import PluginsSettings from '\.\.\/PluginsSettings\.jsx';/);
  assert.match(workspace, /import OutsideAgentsSettings from '\.\.\/OutsideAgentsSettings\.jsx';/);
  assert.match(workspace, /active\.id === 'plugins' \? <div[^>]*><PluginsSettings onError=\{reportError\} command=\{pageCommand\} \/>/);
  assert.match(workspace, /active\.id === 'mcp' \? <OutsidePage /);   // in three tabs since PG-031
  assert.match(workspace, /<OutsideAgentsSettings onError=\{onError\} part=\{tab\} \/>/);
  assert.doesNotMatch(workspace, /\/api\/plugins|\/api\/mcp\/settings/);   // no copy of their logic here
  assert.match(prefs, /<PluginsSettings onError=\{setError\} \/>/);
  assert.match(prefs, /<OutsideAgentsSettings onError=\{setError\} \/>/);
});

test('the ribbon reaches the new pages', () => {
  assert.match(commands, /action: 'agentic:plugins'/);
  assert.match(commands, /action: 'agentic:mcp'/);
});

test('the Automations page adds, edits, deletes, switches and runs workflows', () => {
  for (const route of ['/api/harness/automations/workflow', '/api/harness/automations/remove', '/api/harness/automations/enable', '/api/harness/automations/run', '/api/harness/automations/save'])
    assert.ok(page.includes(route), route);
  assert.match(page, /New automation/);
  assert.match(page, /Run now/);
  assert.match(page, /window\.confirm\(`Delete the automation/);   // a delete is confirmed
  assert.match(page, /verify_on_save/);   // the built-in check stays
});

test('an automation with commands says it only proposes, and its proposals are labelled', () => {
  assert.match(page, /change a draft, never the file/);
  assert.match(page, /Open the proposal/);
  assert.match(proposals, /run\.kind === 'automation'/);
});

test('a plugin\'s automations are shown before it is switched on', () => {
  assert.match(plugins, /automations: 'automations'/);
  assert.match(plugins, /<b>Automations<\/b>/);
});
