import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09 (Qwen Code gaps 3, 12, 18): an Automations step "mission tonight" queues a headless agent run (harness/run_cli.py) in the GPU
// queue's night window, and the Arena lets a variant group give each variant its own model. Both are a person's choice; the defaults are unchanged.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const page = read('./src/agentic/AutomationsPage.jsx'), proposals = read('./src/agentic/ProposalsTab.jsx'), tree = read('./src/agentic/RunTree.jsx');

test('a mission tonight is a step kind a person adds in the automation form, and its queue state shows in the log', () => {
  assert.match(page, /<option value="mission">Mission tonight \(queues an agent run\)<\/option>/);
  assert.match(page, /const MISSION_STEP = \{ mission: 'tonight', task: '', model: '', steps: 12, minutes: 10 \}/);
  assert.match(page, /step\.mission !== undefined \? \{ mission: 'tonight', task: step\.task \|\| '', model: step\.model \|\| ''/);   // saved in the shape the server checks
  assert.match(page, /function QueueState\(\{ queue(, onCancel, busy)? \}\)/);   // onCancel: a waiting mission can be taken out of the queue (audit AW-015)
  assert.match(page, /GPU queue \{queue\.id \?/);
  assert.doesNotMatch(page, /gpu_queue\.py/);   // the page never builds the queue line: the server does
});

test('the Arena: a model per variant, sent only when one is chosen, from the installed list', () => {
  assert.match(proposals, /\/api\/chat\/model\/models\?base_url=/);   // the same list the Agents page offers
  assert.match(proposals, /\.\.\.\(arena\.some\(Boolean\) \? \{ variant_models: arena \} : \{\}\)/);   // the request is as before when no model is picked
  assert.match(proposals, /aria-label=\{`Proposal \$\{index \+ 1\} model`\}/);
  assert.match(proposals, /<option value="">\{agent\?\.model \? `Agent model/);
  assert.match(proposals, /const arena = !planFirst && Number\(variants\) > 1/);
});

test('the tree of runs and the variant table show the model of each variant', () => {
  assert.match(tree, /<code>\{node\.model \|\| 'no model'\}<\/code>/);
  assert.match(tree, />Arena<\/span>/);
  assert.match(proposals, /<td>Model <small className="ag-muted">the Arena<\/small><\/td>/);
});
