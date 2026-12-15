// Large assemblies in the window: open only some parts (AS-151), and a light stand-in for a part (AS-150).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { componentRowItems } from './src/sceneContext.js';
import { sectionMenu } from './src/browserRowMenus.js';

const read = file => readFileSync(new URL(`./src/${file}`, import.meta.url), 'utf8');
const items = marks => Object.fromEntries(componentRowItems({ name: 'wheel' }, { marks, names: ['wheel', 'frame'] }).filter(item => item.id).map(item => [item.id, item]));

test('the menu of a part shows it simplified, or leaves it out, with every part selected', () => {
  const plain = items({});
  assert.deepEqual(plain.simplify.children.map(child => child.label), ['Box', 'Outline', 'Outer faces', 'Full ✓']);
  assert.deepEqual(plain.simplify.children[0].run, { type: 'command', command: 'component.simplify', params: { names: ['wheel', 'frame'], as: 'box' } });
  assert.deepEqual([plain['open-part'].label, plain['open-part'].run.params.open], ['Do not open', false]);
  const light = items({ notOpen: ['wheel'], simplified: { wheel: 'outline' } });
  assert.equal(light.simplify.children[1].label, 'Outline ✓');
  assert.deepEqual([light['open-part'].label, light['open-part'].run.params.open], ['Open in this assembly', true]);
});

test('the Components list and the Library lead to the list of open parts', () => {
  assert.ok(sectionMenu('components', { hasModel: true, parts: ['a'] }).some(item => item.do === 'openParts'));
  assert.match(read('LibraryPanel.jsx'), /'manage:open-parts', 'Open with chosen parts…'/);
  assert.match(read('commandMap.js'), /action: 'manage:open-parts'/);
  assert.match(read('p6/P6Dialogs.jsx'), /'manage:open-parts': OpenPartsDialog/);
});

test('a stand-in is drawn solid, covers what is behind it, and is not a body to pick faces on', () => {
  assert.match(read('sceneGeometry.js'), /isNativeSolid=row\.closed===true;mesh\.userData\.standIn=row\.stand_in\|\|null/);
  assert.match(read('sceneGeometry.js'), /const full=row\.closed\|\|Boolean\(row\.stand_in\)/);
  assert.match(read('ThreeWireframe.jsx'), /isNativeSolid \|\| hit\.object\.userData\.standIn/);
});
