import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { breadcrumbTrail, projectOf } from './src/breadcrumbs.js';

const paths = ['User Library/Table/SimpleTable.mt', 'User Library/Table/TableTop.mt', 'User Library/Wing/Wing.mt', 'User Library/Wing/Spar.mt', 'Standard Library/Geometry/Box.mt'];
const modules = [{ name: 'top', class: 'Geometry.Solids.Box' }, { name: 'legs', class: 'User Library.Table.TableTop' }, { name: 'old', class: 'Geometry.Solids.Box', suppressed: true }];
const classes = new Map([['User Library.Table.TableTop', { class: 'User Library.Table.TableTop', name: 'TableTop', source_path: 'User Library/Table/TableTop.mt' }], ['Geometry.Solids.Box', { class: 'Geometry.Solids.Box', name: 'Box', source_path: 'Standard Library/Geometry/Box.mt' }]]);

test('project and file come from the path, with their neighbours in the menus', () => {
  const trail = breadcrumbTrail({ sourcePath: 'User Library/Table/SimpleTable.mt', libraryPaths: paths, modules });
  assert.deepEqual(trail.map(step => step.kind), ['project', 'file']);
  assert.equal(trail[0].label, 'Table');
  assert.deepEqual(trail[0].items.map(item => item.label), ['Table', 'Wing']);
  assert.equal(trail[0].items.find(item => item.label === 'Wing').open, 'User Library/Wing/Wing.mt');
  assert.deepEqual(trail[1].items.map(item => item.label), ['SimpleTable', 'TableTop']);
  assert.equal(trail[1].items.find(item => item.active).label, 'SimpleTable');
});

test('a selected feature adds a step whose menu lists every feature; suppressed ones are dimmed', () => {
  const trail = breadcrumbTrail({ sourcePath: 'User Library/Table/SimpleTable.mt', libraryPaths: paths, modules, selectedFeature: 'top', kindOf: () => 'solid' });
  const feature = trail.find(step => step.kind === 'feature');
  assert.equal(feature.label, 'top'); assert.equal(feature.tag, 'Solid');
  assert.deepEqual(feature.items.map(item => item.select), ['top', 'legs', 'old']);
  assert.equal(feature.items.find(item => item.select === 'old').dim, true);
  assert.equal(trail.some(step => step.kind === 'class'), false, 'a library class from another place is not an assembly part');
});

test('a feature that is a model of the library adds a step that opens that model', () => {
  const trail = breadcrumbTrail({ sourcePath: 'User Library/Table/SimpleTable.mt', libraryPaths: paths, modules, selectedFeature: 'legs', classes });
  const last = trail.at(-1);
  assert.equal(last.kind, 'class'); assert.equal(last.label, 'TableTop'); assert.equal(last.open, 'User Library/Table/TableTop.mt');
});

test('the pick bars take the row of the trail when no trail is shown', () => {
  const css = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
  assert.match(css('viewBars.css'), /\.three-viewport:not\(:has\(> \.model-crumbs\)\), \.app-shell\.zen \.three-viewport \{ --no-trail: 36px; \}/);
  for (const top of ['46px', '80px', '116px']) assert.ok(css('styles.css').includes(`top: calc(${top} - var(--no-trail, 0px))`), top);   // pick modes, what is picked, Quick mates: all move together
});

test('nothing open is an empty trail; a feature that no longer exists adds no step', () => {
  assert.deepEqual(breadcrumbTrail({}), []);
  assert.equal(breadcrumbTrail({ sourcePath: 'User Library/Table/SimpleTable.mt', libraryPaths: paths, modules, selectedFeature: 'gone' }).length, 2);
  assert.equal(projectOf('a/b/c.mt'), 'a/b'); assert.equal(projectOf('c.mt'), '');
});
