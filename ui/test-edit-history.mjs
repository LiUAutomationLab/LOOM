import assert from 'node:assert/strict';
import { revertSteps } from './src/editHistory.js';

// hand build item 36: a panel taking back its preview may undo only its own unconfirmed preview, never an OK'd feature or another edit
const G = 'preview-cut';
assert.deepEqual(revertSteps({ top: { group: G, final: false } }, G), ['undo'], 'the preview recorded: undo it');
assert.deepEqual(revertSteps({ pending: { group: G, final: false }, top: { group: G, final: false } }, G), ['cancel', 'undo'], 'a newer preview still building, and an older one recorded: both go');
assert.deepEqual(revertSteps({ pending: { group: G, final: false }, top: { group: null } }, G), ['cancel']);
assert.deepEqual(revertSteps({ top: { group: G, final: true } }, G), [], 'OK went in: the cut stays');
assert.deepEqual(revertSteps({ pending: { group: G, final: true }, top: { group: G, final: false } }, G), [], 'OK being built: left alone');
assert.deepEqual(revertSteps({ top: { group: 'preview-offset', final: false } }, G), [], 'another panel\'s preview');
assert.deepEqual(revertSteps({ pending: { group: null, final: false }, top: { group: G, final: false } }, G), [], 'a typed edit being built is not this panel\'s');
assert.deepEqual(revertSteps({ top: { group: G } }, null), [], 'no group: nothing');
console.log('edit history: ok');
