import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';

// 2026-12-09: hooks on Automations workflows (harness/automations.py). before_apply checks a Chat change or a proposal before it goes in:
// a hook set to block refuses it like a guard (a 'fail' row from /api/harness/guard), one that warns lets it in with the warning shown.
const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const page = read('./src/agentic/AutomationsPage.jsx'), chat = read('./src/ChatPanel.jsx');

test('the form offers warn or block for a before-apply hook, and checks only', () => {
  assert.match(page, /export const ON_FAIL = \{ warn: '[^']+', block: '[^']+' \};/);
  assert.match(page, /export const checksOnly = trigger => trigger === 'before_apply';/);
  assert.match(page, /checksOnly\(form\.trigger\) && <label>When a check fails <select/);
  assert.match(page, /\{!checkOnly && <><option value="command">/);   // command and mission steps are not offered to a before_apply hook
  assert.match(page, /before_apply: 'hook before apply', after_save: 'hook after save', after_run: 'hook after a run'/);
});

test('what the form sends: on_fail and checks only for before_apply, the steps as they are otherwise', async () => {
  const source = page.match(/export function hookFields\(form\) \{\r?\n[^\n]+\n\}/)[0].replace('export ', '');
  const hookFields = new Function('checksOnly', `${source}; return hookFields;`)(trigger => trigger === 'before_apply');
  const steps = [{ check: 'model.lint' }, { command: 'parameter.edit', params: {} }];
  assert.deepEqual(hookFields({ trigger: 'before_apply', on_fail: 'block', steps }), { on_fail: 'block', steps: [{ check: 'model.lint' }] });
  assert.deepEqual(hookFields({ trigger: 'before_apply', on_fail: 'shout', steps }), { on_fail: 'warn', steps: [{ check: 'model.lint' }] });
  assert.deepEqual(hookFields({ trigger: 'after_run', steps }), { steps });
});

test('the Chat refuses on a fail row and shows a hook warning when it puts the change in', () => {
  assert.match(chat, /if \(failed\.length\) \{ setError\(`Not put in the draft: \$\{failed\[0\]\.message\}`\); return false; \}/);
  assert.match(chat, /hookWarning = guards\.find\(row => row\.code === 'hook-warn'\)\?\.message \|\| '';/);
  assert.match(chat, /setHint\(hookWarning \? `Put in the draft\. \$\{hookWarning\}` : ''\)/);   // a note, not the error style (audit CU-024)
});
