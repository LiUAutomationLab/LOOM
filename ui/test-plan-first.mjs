import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09: Plan first (Qwen Code gaps row 15). A checkbox where a design-agent run is started (Proposals) makes the run write its plan and
// stop in "planned" before any edit. The run card shows the plan as editable text with Build it (the same run carries on with the edited plan)
// and Discard. Off by default; the runs show the "Plan ready" state.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const proposals = read('./src/agentic/ProposalsTab.jsx'), words = read('./src/agentic/runLists.js'), css = read('./src/agentic/proposals.css');

test('Proposals has a Plan first checkbox, off by default, sent with the start and one variant only', () => {
  assert.match(proposals, /\[planFirst, setPlanFirst\] = useState\(false\)/);
  assert.match(proposals, /<input type="checkbox" checked=\{planFirst\} onChange=\{event => setPlanFirst\(event\.target\.checked\)\} \/> Plan first<\/label>/);
  assert.match(proposals, /variants: planFirst \? 1 : Number\(variants\), safe, plan_first: planFirst/);
  assert.match(proposals, /<select value=\{planFirst \? '1' : variants\} disabled=\{planFirst\}/);
});

test('the run card shows the plan as editable text with Build it and Discard', () => {
  assert.match(proposals, /RUN_STATUS as STATUS/);   // the words are in runLists.js, checked below
  assert.match(proposals, /function PlanCard\(\{ run, busy, onBuild, onDiscard \}\)/);
  assert.match(proposals, /<textarea [^>]*value=\{text\} onChange=\{event => setText\(event\.target\.value\)\}/);
  assert.match(proposals, /onClick=\{\(\) => onBuild\(text\)\}[^>]*><Play size=\{14\} \/> Build it<\/button>/);
  assert.match(proposals, /onClick=\{onDiscard\}[^>]*><X size=\{14\} \/> Discard<\/button>/);
  assert.match(proposals, /post\('\/api\/harness\/runs\/build-plan', \{ id: selected, plan,/);
  assert.match(proposals, /post\('\/api\/harness\/runs\/discard-plan', \{ id: selected/);
  assert.match(proposals, /run\.plan\?\.steps\?\.length > 0 && <PlanCard /);
  assert.match(css, /\.pr-status\.planned \{/);
});

test('the list and the tree of runs show the Plan ready state', () => {
  assert.match(words, /const RUN_STATUS = \{[^}]*planned: 'Plan ready'/);
  assert.match(words, /const OUTCOME = \{[^}]*planned: 'Plan ready'/);
});
