import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gainedTab } from './src/commandMap.js';

// Opening a sheet-metal part (or starting the app with one open) threw the person out of Exchange into Design > Sheet: every load of the
// module list counted as the model "gaining" sheet metal. Only a feature added to the model already open counts, and only inside the workspace.
const part = 'User Library/CadTools/Bracket.mt';
assert.equal(gainedTab(null, { path: part, tabs: ['sheetmetal'] }, 'design'), null);                                    // the app starting
assert.equal(gainedTab({ path: 'User Library/A/A.mt', tabs: [] }, { path: part, tabs: ['sheetmetal'] }, 'design'), null);   // another model opened
assert.equal(gainedTab({ path: null, tabs: [] }, { path: part, tabs: ['sheetmetal'] }, 'design'), null);                   // the first list after a load
assert.equal(gainedTab({ path: part, tabs: [] }, { path: part, tabs: ['sheetmetal'] }, 'design'), 'sheetmetal');            // a base flange just added
assert.equal(gainedTab({ path: part, tabs: [] }, { path: part, tabs: ['sheetmetal'] }, 'review'), null);                    // never into another workspace
assert.equal(gainedTab({ path: part, tabs: ['sheetmetal'] }, { path: part, tabs: ['sheetmetal'] }, 'design'), null);        // nothing new
assert.equal(gainedTab({ path: part, tabs: ['sheetmetal'] }, { path: part, tabs: ['sheetmetal', 'weldments'] }, 'design'), 'weldments');

// Every change of workspace in the ribbon goes through one place that remembers it and tells the app (enterSpace), or follows the app's
// own change (the mt-workspace-change listener). A bare setSpace left the ribbon in one workspace and the screen in another.
const ribbon = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
const bare = ribbon.split('\n').filter(line => /\bsetSpace\(/.test(line) && !/spaceNow\.current = /.test(line));
assert.deepEqual(bare, []);
assert.match(ribbon, /addEventListener\('mt-workspace-change', follow\)/);
console.log('ribbon workspace: ok');
