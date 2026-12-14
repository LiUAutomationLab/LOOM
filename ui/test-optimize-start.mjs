import assert from 'node:assert/strict';
import test from 'node:test';
import { projectGroups, recentModels, studyNote, timeAgo } from './src/optimize/optimizeStart.js';

const models = [
  { path: 'User Library/CokeBottle/CokeBottle.mt', name: 'CokeBottle', project: 'CokeBottle', part: false, parameters: ['wall'] },
  { path: 'User Library/Table/SimpleTable.mt', name: 'Table', project: 'Table', part: false, parameters: ['legHeight'] },
  { path: 'User Library/ToolBox/ToolBox.mt', name: 'ToolBox', project: 'ToolBox', part: false, parameters: ['openFraction'] },
  { path: 'User Library/ToolBox/library/ClawHammer.mt', name: 'ClawHammer', project: 'ToolBox', part: true, parameters: ['length'] },
  { path: 'User Library/Bicycle/Bicycle.mt', name: 'Bicycle', project: 'Bicycle', part: false, parameters: ['wheelbase'] },
];

test('three recent models with parameters, never the open one and never a part; others fill the rest', () => {
  const recent = [{ path: 'User Library/ToolBox/library/ClawHammer.mt' }, { path: 'User Library/CokeBottle/CokeBottle.mt' }, { path: 'User Library/Gone/Gone.mt' }, { path: 'User Library/Table/SimpleTable.mt' }];
  const rows = recentModels({ models, recent, openPath: 'User Library/CokeBottle/CokeBottle.mt' });
  assert.deepEqual(rows.map(row => row.name), ['Table', 'ToolBox', 'Bicycle']);
  assert.equal(recentModels({ models, recent: [], openPath: '' }).length, 3);
});

test('models fold by project, parts apart; search keeps only what matches', () => {
  const groups = projectGroups(models);
  const toolbox = groups.find(group => group.project === 'ToolBox');
  assert.deepEqual(toolbox.models.map(row => row.name), ['ToolBox']);
  assert.deepEqual(toolbox.parts.map(row => row.name), ['ClawHammer']);
  assert.deepEqual(groups.map(group => group.project), ['Bicycle', 'CokeBottle', 'Table', 'ToolBox']);
  assert.deepEqual(projectGroups(models, 'hammer').map(group => [group.project, group.models.length, group.parts.length]), [['ToolBox', 0, 1]]);
});

test('a study says how far it got and when', () => {
  const now = Date.parse('2026-11-25T12:00:00Z');
  assert.equal(studyNote({ runs: 0 }, now), 'set up, not run yet');
  assert.equal(studyNote({ runs: 2, designs: 120, state: 'done', when: (now - 3 * 86400000) / 1000 }, now), '120 designs · 3 days ago');
  assert.equal(timeAgo(now / 1000, now), 'just now');
  assert.equal(timeAgo((now - 90 * 60000) / 1000, now), '2 hours ago');
});
