// Forgetting and merging remembered facts (chat/memory.py, 2026-12-09): the Project memory page shows "N facts look like duplicates: Merge"
// and, at the cap, the oldest unused facts with Forget. Each removal is a person's click on a Studio-window route; nothing is removed on load.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';
const page = readSource(new URL('./src/agentic/ProjectPage.jsx', import.meta.url), 'utf8');
const section = readSource(new URL('./src/agentic/SuggestedFacts.jsx', import.meta.url), 'utf8');
const upkeep = section.slice(section.indexOf('export function FactUpkeep'));
test('the Project page shows the upkeep under the remembered facts and a change reads the notes again', () => {
  assert.match(page, /import SuggestedFacts, \{ FactUpkeep \} from '\.\/SuggestedFacts\.jsx'/);
  assert.match(page, /<ProjectNotes project=\{project\} version=\{notesVersion\}[^\n]*\n\s*<FactUpkeep project=\{project\} version=\{notesVersion\} onChanged=\{\(\) => setNotesVersion/);
});
test('loading only reads; Merge and Forget post on a click', () => {
  assert.ok(upkeep.length > 100);
  const load = upkeep.slice(upkeep.indexOf('useEffect('), upkeep.indexOf('const act'));
  assert.match(load, /api\('\/api\/harness\/facts\/upkeep'/);
  assert.doesNotMatch(load, /merge|forget'/);
  assert.match(upkeep, /\{doubled\} facts look like duplicates <button[^>]*onClick=\{\(\) => act\('merge', \{\}, 'all'\)\}>Merge</);
  assert.match(upkeep, /onClick=\{\(\) => act\('merge', \{ key: group\.key \}, group\.key\)\}>Merge these</);
  assert.match(upkeep, /onClick=\{\(\) => act\('forget', \{ id: item\.id \}, item\.id\)\}>Forget</);
  assert.match(upkeep, /Memory is full: \{data\.count\} of \{data\.cap\} facts/);
});
test('the trash icon on a saved fact forgets it through the logged forget route', () => {
  const notes = readSource(new URL('./src/chat/ProjectNotes.jsx', import.meta.url), 'utf8');
  assert.match(notes, /onClick=\{\(\) => forget\(index\)\}><Trash2/);
  assert.match(notes, /if \(!fact\?\.id\) \{ save\(/);
  assert.match(notes, /api\('\/api\/harness\/facts\/forget', \{ method: 'POST', body: JSON\.stringify\(\{ project, id: fact\.id \}\) \}\)/);
});
