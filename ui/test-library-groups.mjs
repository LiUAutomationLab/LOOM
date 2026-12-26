import assert from 'node:assert/strict';
import test from 'node:test';
import { groupIndex, groupKey, groupMatches, inSection, projectOf, renamedKey } from './src/libraryGroups.js';

const index = groupIndex([{ name: 'YouTube showcase', projects: ['Gear', 'Bicycle'] }, { name: 'Empty', projects: [] }]);

test('a project in a folder is listed there only, whatever its kind', () => {
  const sections = ['projects', 'samples', 'drafts', groupKey('YouTube showcase'), groupKey('Empty')];
  const listed = (project, own) => sections.filter(section => inSection(project, own, section, index));
  assert.deepEqual(listed('Gear', 'projects'), ['folder:YouTube showcase']);
  assert.deepEqual(listed('Bicycle', 'samples'), ['folder:YouTube showcase']);
  assert.deepEqual(listed('Table', 'projects'), ['projects']);
  assert.deepEqual(listed('Bench', 'samples'), ['samples']);
  assert.deepEqual(listed('Gear', 'drafts'), ['drafts']);
});

test('a search finds a project by the folder it is in', () => {
  assert.equal(projectOf('User Library/Gear/library/Piston.mt'), 'Gear');
  assert.equal(projectOf('Standard Library/Geometry/Box.mt'), '');
  assert.equal(groupMatches('User Library/Gear/Gear.mt', 'youtube', index), true);
  assert.equal(groupMatches('User Library/Table/Table.mt', 'youtube', index), false);
  assert.equal(groupMatches('User Library/Gear/Gear.mt', '', index), false);
});

test('a renamed folder stays open', () => {
  assert.deepEqual([...renamedKey(new Set(['User Library', 'folder:A']), 'A', 'B')], ['User Library', 'folder:B']);
});
