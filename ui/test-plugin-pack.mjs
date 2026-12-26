import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09: plugins bring agents, Chat commands, agent notes and suggested MCP servers; agents may narrow their tools; Agentic > MCP lists a
// project's MCP servers, changed only by a person, with plugins' suggestions shown beside an Add button (never added on their own).
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const workspace = read('./src/agentic/AgenticWorkspace.jsx'), card = read('./src/agentic/McpServersCard.jsx'), plugins = read('./src/PluginsSettings.jsx'), agents = read('./src/agentic/AgentsPages.jsx');

test('the MCP page shows the servers card for the chosen project', () => {
  assert.match(workspace, /import McpServersCard from '\.\/McpServersCard\.jsx';/);
  assert.match(workspace, /tab === 'tools' \? <McpServersCard \{\.\.\.shared\} Picker=\{Picker\}/);
});

test('servers are changed through the one person-only route, and a suggestion is only added on a click', () => {
  assert.match(card, /const ROUTE = '\/api\/harness\/mcp-servers';/);
  for (const action of ['add', 'remove', 'enable', 'disable']) assert.ok(card.includes(`'${action}'`) || card.includes(`? 'disable' : 'enable'`), action);
  assert.match(card, /change\(\{ action: 'add', id: row\.id, plugin: row\.plugin \}\)/);   // Add sends the plugin's id: the server takes the entry from the plugin
  assert.match(card, /row\.added \? 'Added' : 'Add'/);
  assert.match(card, /window\.confirm\(`Remove the MCP server/);
  assert.doesNotMatch(card, /useEffect\([^)]*action: 'add'/);   // nothing is added when the page loads
});

test('the plugin page says what the new parts add', () => {
  for (const words of ['<b>Agents</b>', '<b>Chat commands</b>', '<b>Agent notes</b>', '<b>Suggested MCP servers</b>']) assert.ok(plugins.includes(words), words);
  assert.match(plugins, /'mcp\.suggest': 'MCP suggestions'/);
});

test('plugin agents are read only and agents can list their tools', () => {
  assert.match(agents, /agent\.plugin \? <small>From the plugin/);
  assert.match(agents, /tools: '', instructions: ''/);
  assert.match(agents, /<dt>Tools<\/dt><dd>only /);
});
