// A parameter field stays open while an edit is applied: no lock, no red bar, a newer value replaces one still waiting.
// (The behaviour itself was checked in the browser on 2026-11-14; this keeps the three places that make it so from being undone.)
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const typed = read('TypedConfiguration.jsx'), library = read('LibraryWorkspace.jsx'), three = read('ThreeWireframe.jsx');

// 1. the field is not disabled by its own busy state, and applies are counted so overlapping ones do not end the busy state early
assert.ok(!/const disabled=locked \|\| busy/.test(typed), 'the parameter field must not lock while an edit is applied');
assert.ok(/inflight\.current\+\+/.test(typed) && /if\(!inflight\.current\)setBusy\(false\)/.test(typed));
assert.ok(!/if\(busy\)return;/.test(typed), 'a second edit must not be dropped silently');
// the box keeps what was typed while edits are still running
assert.ok(/if\(holding\)return;setDraft/.test(typed));

// 2. a second edit waits (the newest replaces an older waiting one) instead of throwing
assert.ok(/pendingEdit\.current=\{control,change,resolve,reject\}/.test(library));
assert.ok(/if\(parameterBusy \|\| !pendingEdit\.current\) return;/.test(library));
assert.ok(!/throw new Error\('Wait for the current MT edit to finish\.'\)[^]{0,40}\n\s*parameterRequest\.current=true;setParameterBusy\(true\);\n\s*const basis=\{sourcePath,source:editing\.source\}/.test(library));

// 3. the 3D view's parameter fields ignore a running parameter edit, and the note about it is not the code's
assert.ok(/locked=\{saving\|\|lockedByEdit\}/.test(three));
assert.ok(/parameterBusy && !lockedByEdit && <div className="three-edit-status"/.test(three));
assert.ok(!/editingLocked=\{[^}]*parameterBusy/.test(library), 'parameterBusy must not be folded into editingLocked');
console.log('live parameter field: ok');
