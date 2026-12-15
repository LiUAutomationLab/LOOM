// The Agentic workspace's first tab is Orchestrate; Agents stays the button in its Assistants group (2026-12-09)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('the Agentic first tab is called Orchestrate, not Agents', () => {
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  assert.match(map, /\{ id: 'ag_agents', label: 'Orchestrate', panels: \[/);
  assert.match(map, /label: 'Assistants', commands: \[\s*\{ label: 'Agents', icon: 'Bot', action: 'agentic:agents'/);
});
