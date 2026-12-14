import assert from 'node:assert/strict';
import { projectOfFile, startProject } from './src/newModelDialog.js';

// hand build item 29: the New MT file dialog opens on the open file's project, not the destination left from an earlier new file
const projects = ['NewModel', 'PracticeProblems'];
assert.equal(projectOfFile('User Library/PracticeProblems/Hand_PP1_05.mt', projects), 'PracticeProblems');
assert.equal(projectOfFile('Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt', projects), '');
assert.equal(startProject('User Library/PracticeProblems/Hand_PP1_05.mt', projects, 'NewModel'), 'PracticeProblems', 'the open file wins');
assert.equal(startProject('', projects, 'NewModel'), 'NewModel', 'no file open: the last destination');
assert.equal(startProject('', projects), '');
console.log('new model dialog: ok');
