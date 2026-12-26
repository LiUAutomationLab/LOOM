import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { agentLine, leads, pageOf, pieceOf, standing, whenLine } from './src/agentic/documentsTrial.js';

const file = (key, id, more = {}) => ({ key, name: `${id}.x`, result: { id, names: [], parts: [], gaps: [], sorted: { kind: 'Standard' }, ...more } });

test('a name leads to the dropped file with that number, or to the parts list that has the part', () => {
  const report = file('a', 'TR-208', { names: [{ name: 'CS 014' }, { name: 'P-118' }, { name: 'W-07' }] });
  const files = [report, file('b', 'CS-014'), file('c', 'PL-CP20', { parts: ['P-118'] }), { key: 'd', name: 'waiting.pdf' }];
  assert.deepEqual(leads(report.result, files).map(row => row.to && [row.to.file, row.to.as, !!row.to.own]), [['b', 'document', false], ['c', 'part', false], null]);
});

test('a part of the list itself is its own, not a link to another file', () => {
  const list = file('c', 'PL-CP20', { parts: ['P-118'], names: [{ name: 'P-118' }] });
  assert.equal(leads(list.result, [list])[0].to.own, true);
});

test('a piece and the statement that says it find each other, in tables too', () => {
  const pages = [{ pieces: [{ id: 'o0', unit: 'paragraph-1' }] }, { pieces: [{ kind: 'table', rows: [[{ id: 'o1' }, { id: 'o2', unit: 'T-1' }]] }] }];
  assert.equal(pageOf(pages, 'o2'), 1);
  assert.equal(pageOf(pages, 'o9'), -1);
  assert.equal(pieceOf(pages, 'T-1'), 'o2');
});

test('the list of files says how each one stands', () => {
  assert.equal(standing(file('a', 'A', { gaps: [{}] })), 'Standard · 1 gap');
  assert.deepEqual([standing({ reading: true }), standing({}), standing({ error: 'x' })], ['reading', 'waiting', 'could not be read']);
});

test('the tab is in the Agentic workspace and opens its page', () => {
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8'), screen = readFileSync(new URL('./src/agentic/AgenticWorkspace.jsx', import.meta.url), 'utf8');
  assert.match(map, /tabs: \['ag_assist', 'ag_agents', 'ag_trial', 'ag_brief', 'ag_versions', 'ag_feedback'\]/);
  assert.match(screen, /ag_trial: 'trial'/);
});

test('a statement says when it holds, and the agent says what it found and what it cost', () => {
  assert.equal(whenLine({ kind: 'requirement', when: ['if the joint has a gasket'], about: ['P-118'], limit: '<= 7 g' }), ' · when: if the joint has a gasket · about P-118 · limit <= 7 g');
  assert.deepEqual([whenLine({ kind: 'requirement' }), whenLine({ kind: 'procedure_step', when: [] }), whenLine({ kind: 'table' })], [' · when: not stated', '', '']);
  const agent = { label: 'Claude Opus 5.5', parts: 1, found: 14, refused: 1, dollars: 0.031 };
  assert.match(agentLine(agent), /found 14 statements, and 1 more was refused\..* About \$0\.03\./);
  assert.match(agentLine({ ...agent, parts: 0 }), /Nothing was sent/);
});

test('nothing is sent to Claude except from its button', () => {
  const page = readFileSync(new URL('./src/agentic/DocumentsTrial.jsx', import.meta.url), 'utf8');
  assert.equal(page.match(/run\(file\.key, undefined, model\)/g).length, 1);
  assert.match(page, /sends the words of this file to Anthropic/);
});
