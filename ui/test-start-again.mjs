import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { STARTERS } from './src/newFileStarters.js';

// The code bar's Template button (the user, 2026-12-11): after Ctrl+A + Delete, put a Part, Assembly or Document starter back under the
// file's own name. startFrom is copied out of ModelSource.jsx (a .jsx the test runner does not load) and must stay the same function.
const source = readFileSync(new URL('./src/ModelSource.jsx', import.meta.url), 'utf8');
const body = source.slice(source.indexOf('export function startFrom'), source.indexOf('\n}', source.indexOf('export function startFrom')) + 2);
const startFrom = new Function(`${body.replace('export function startFrom', 'return function startFrom')}`)();

test('an emptied file gets the starter under the file name', () => {
  for (const starter of STARTERS) {
    const text = startFrom(starter, '', 'User Library/ChatTests/library/Kimi_Problem1_2.mt');
    assert.match(text, /^\s*MT Kimi_Problem1_2 \{/m, starter.id);
    assert.doesNotMatch(text, /^\s*MT NewModel\b/m);
  }
});

test('a file that still names its model keeps that name', () => {
  const text = startFrom(STARTERS[1], 'MT Bracket {\n  oops', 'User Library/X/library/other-name.mt');
  assert.match(text, /^\s*MT Bracket \{/m);
  assert.match(text, /role Assembly/);
});

test('a file name that is not an MT name falls back to NewModel', () => {
  assert.match(startFrom(STARTERS[0], '', 'User Library/X/library/my part.mt'), /^\s*MT NewModel \{/m);
});

test('the button is one of the icons of the code bar and does nothing in a read-only view', () => {
  const bar = source.slice(source.indexOf('<div className="source-breadcrumb"'), source.indexOf('<MoreMenu items'));
  assert.match(bar, /\{!readOnly && templates && <StartAgain/);
  assert.match(bar, /disabled=\{saving\}/, 'not disabled while the code does not build: an emptied file is the case it is for');
});

test('the code view has one bar: no second undo, redo or save, and the rest in the menu', () => {
  assert.doesNotMatch(source, /model-source-toolbar|Live read-only view/);
  assert.doesNotMatch(source.slice(source.indexOf('return <main className="model-source">'), source.indexOf('export function startFrom')), /ModelHistoryButtons/);
  for (const label of ['Format', 'Tidy', 'Expand', 'Copy code', 'Download .mt']) assert.ok(source.includes(`label: '${label}'`), label);
});
