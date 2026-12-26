// Suggested facts (harness/fact_proposals.py, 2026-12-09): the Project memory page lists what runs and Chat changes suggested, with Accept and
// Dismiss; the Chat card links to them after an applied change. Nothing here writes a fact without a person's click.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';
const page = readSource(new URL('./src/agentic/ProjectPage.jsx', import.meta.url), 'utf8');
const section = readSource(new URL('./src/agentic/SuggestedFacts.jsx', import.meta.url), 'utf8');
const link = readSource(new URL('./src/chat/FactSuggestions.jsx', import.meta.url), 'utf8');
const chat = readSource(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
test('the Project page shows Suggested facts after the remembered facts, and an accepted one refreshes them', () => {
  assert.match(page, /<ProjectNotes project=\{project\} version=\{notesVersion\}[\s\S]*<SuggestedFacts project=\{project\} onAccepted=\{\(\) => setNotesVersion/);
  assert.match(section, /<h3>Suggested facts/);
  assert.match(section, /api\('\/api\/harness\/facts', \{ method: 'POST', body: JSON\.stringify\(\{ project \}\) \}\)/);
});
test('Accept and Dismiss post only the project and the suggestion id, each on a click', () => {
  assert.match(section, /api\(`\/api\/harness\/facts\/\$\{accept \? 'accept' : 'dismiss'\}`, \{ method: 'POST', body: JSON\.stringify\(\{ project, id: row\.id \}\) \}\)/);
  assert.match(section, /onClick=\{\(\) => decide\(row, true\)\}>Accept</);
  assert.match(section, /onClick=\{\(\) => decide\(row, false\)\}>Dismiss</);
  assert.doesNotMatch(section, /useEffect\([^)]*decide/);
});
test('an applied Chat change shows "N facts to remember? Review", opening Project memory', () => {
  assert.match(chat, /\/api\/harness\/runs\/chat-applied'[^\n]*\.then\(value => noteFactsProposed\(run, value\)\)/);
  assert.match(chat, /\{applied && <FactsToRemember run=\{result\.run\} \/>\}/);
  assert.match(link, /fact\{count === 1 \? '' : 's'\} to remember\?/);
  assert.match(link, /runAction\('agentic:project'\)\}>Review</);
});
