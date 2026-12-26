import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09: helpers (read-only sub-agents, harness/helper_agent.py). The Chat or the design agent asks one; it is kept as a run of kind
// 'helper' under the run that asked. Missions shows it in the tree with a "helper" label and its answer (nothing to open); the Chat shows the
// delegated step as one folded line, "asked a helper: <task>", marked as the helper's. No new pages.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const tree = read('./src/agentic/RunTree.jsx'), pages = read('./src/agentic/AgentsPages.jsx'), chat = read('./src/ChatPanel.jsx'), proposals = read('./src/agentic/ProposalsTab.jsx');

test('the tree of runs labels a helper run under its parent and shows its answer; it cannot be chosen', () => {
  assert.match(tree, /node\.kind === 'helper' \? <div className="pr-run helper"/);   // a div, not a button: a helper changed nothing
  assert.match(tree, /asked: 'Asked a helper'/);
  assert.match(tree, /node\.answer && <small>The helper's answer: \{node\.answer\}/);
});

test('the Agents list shows the helper with the model of the agent that asks, not a model picker', () => {
  assert.match(pages, /agent\.setting === 'caller' \? <>\{agent\.model \? <code>\{agent\.model\}<\/code> : null\} <span className="ag-muted">the model of the agent that asks<\/span>/);
});

test('the Chat shows a delegated step as one folded line with the answer marked as the helper\'s', () => {
  assert.match(chat, /if \(skill === 'ask_helper'\) return <HelperStep result=\{result\} \/>;/);
  assert.match(chat, /<summary>asked a helper: \{result\.task\}<\/summary>/);
  assert.match(chat, /<b>The helper's answer<\/b>/);
  assert.doesNotMatch(chat, /CARD_SKILLS = new Set\(\[[^\]]*'ask_helper'/);   // a step inside the steps, not a card
});

test('Proposals leaves helper runs out: there is nothing in them to apply', () => {
  assert.match(proposals, /filter\(row => row\.kind !== 'helper'\)/);
});
