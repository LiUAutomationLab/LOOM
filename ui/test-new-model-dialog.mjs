import assert from 'node:assert/strict';
import { DRAFTS, projectOfFile, startProject } from './src/newModelDialog.js';

// hand build item 29: the New MT file dialog opens on the open file's project, not the destination left from an earlier new file
const projects = ['NewModel', 'Practice'];
assert.equal(projectOfFile('User Library/Practice/Hand_PP1_05.mt', projects), 'Practice');
assert.equal(projectOfFile('Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt', projects), '');
assert.equal(startProject('User Library/Practice/Hand_PP1_05.mt', projects, 'NewModel'), 'Practice', 'the open file wins');
assert.equal(startProject('', projects, 'NewModel'), 'NewModel', 'no file open: the project just made');
assert.equal(startProject('', projects), DRAFTS, 'nothing open: a draft');
assert.equal(startProject('User Library/NewModel7/NewModel7.mt', projects), DRAFTS, 'a draft open: the next file is a draft of its own');
console.log('new model dialog: ok');
