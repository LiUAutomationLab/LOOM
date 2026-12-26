import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09: Skills page > "Make a skill from runs". The person picks 2 to 5 applied runs, the server drafts the skill folder (no model),
// and only Save writes it: the draft is text on the page until then. Its evals run from the skill card's existing Run evals button.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const page = read('./src/agentic/AgentsPages.jsx'), server = read('../mtstudio/studio/studio_server.py');

test('the Skills page offers Make a skill from runs, with 2 to 5 applied runs', () => {
  assert.match(page, /const MIN_RUNS = 2, MAX_RUNS = 5;/);
  assert.match(page, /<SkillFromRuns project=\{project\} onSaved=\{load\} setNotice=\{setNotice\} \/>/);
  assert.match(page, />Make a skill from runs</);
  assert.match(page, /api\(`\/api\/harness\/skills\/from-runs\?project=\$\{q\(project\)\}`\)/);
  assert.match(page, /disabled=\{busy \|\| picked\.length < MIN_RUNS \|\| picked\.length > MAX_RUNS\}/);
});

test('the draft is only written when the person saves it', () => {
  const draftCall = page.indexOf("'/api/harness/skills/from-runs/draft'"), saveCall = page.indexOf("'/api/harness/skills/from-runs/save'");
  assert.ok(draftCall > 0 && saveCall > draftCall);
  assert.match(page.slice(saveCall - 400, saveCall), /const save = \(\) =>/);   // the save call sits only in the Save handler
  assert.match(page, /onClick=\{save\}>\{busy \? 'Saving…' : 'Save skill'\}/);
  assert.doesNotMatch(page.slice(draftCall, saveCall), /onSaved/);   // drafting does not reload the skills as if one were added
});

test('the server routes are the Studio window only and call skill_from_runs', () => {
  assert.match(server, /route\.path == '\/api\/harness\/skills\/from-runs'/);
  assert.match(server, /if route in \('\/api\/harness\/skills\/from-runs\/draft', '\/api\/harness\/skills\/from-runs\/save'\):[^\n]*\r?\n\s+try:\r?\n\s+if self\.headers\.get\('X-MT-Transport'\) != 'shared-workspace-v1':/);
  assert.match(server, /skill_from_runs\.draft\(self\.library_root/);
  assert.match(server, /skill_from_runs\.save\(self\.library_root/);
});

// 2026-12-12: the bug report card, and a skill for a noted missing tool (the New skill form itself: test-maker.mjs).
const card = read('./src/chat/BugReportCard.jsx'), form = read('./src/help/ReportForm.jsx'), maker = read('./src/agentic/MakerForm.jsx');

test('a noted missing tool can start a skill, and saving that skill closes the note', () => {
  assert.match(page, /kind=tool&status=open/);
  assert.match(page, /missingTool=\{making\.report\} words=\{making\.report \? fromMissingTool\(making\.report\) : ''\}/);
  assert.match(maker, /if \(missingTool\) await api\('\/api\/feedback\/update'/);
  assert.match(card, /kind=\{tool \? 'tool' : 'bug'\}/);
});

test('a drafted bug report is kept on this computer and leaves the model out unless ticked', () => {
  assert.match(form, /keep_here: true/);
  assert.match(form, /useState\(!draft\)/);
  assert.doesNotMatch(card, /feedback\/share|feedback\/create/);
});
