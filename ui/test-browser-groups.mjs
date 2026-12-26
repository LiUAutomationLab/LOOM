import assert from 'node:assert/strict';
import test from 'node:test';
import { groupModules, stemOf } from './src/browserGroups.js';

const hole = name => ({ name, class: 'Geometry.Operations.HoleSolid' });
const screw = name => ({ name, class: 'Geometry.Hardware.IsoScrew' });
const box = name => ({ name, class: 'Geometry.Solids.Box' });

test('a trailing number is not part of the family name', () => {
  assert.equal(stemOf('deckHole12'), 'deckHole');
  assert.equal(stemOf('rib_3'), 'rib');
  assert.equal(stemOf('base'), 'base');
  assert.equal(stemOf('7'), '7');
});

test('eight numbered holes fold into one family row at the place of the first', () => {
  const modules = [box('deck'), ...Array.from({ length: 8 }, (_, i) => hole(`deckHole${i}`)), box('lid')];
  const items = groupModules(modules);
  assert.deepEqual(items.map(item => item.type), ['module', 'group', 'module']);
  assert.equal(items[1].label, 'deckHole');
  assert.equal(items[1].modules.length, 8);
  assert.deepEqual(items.flatMap(item => item.type === 'group' ? item.modules : [item.module]).map(m => m.name), modules.map(m => m.name));
});

test('two alike modules are not enough for a family', () => {
  assert.deepEqual(groupModules([hole('a1'), hole('a2')]).map(item => item.type), ['module', 'module']);
});

test('names alike but classes different stay apart', () => {
  const items = groupModules([hole('x1'), hole('x2'), box('x3')]);
  assert.equal(items.every(item => item.type === 'module'), true);
});

test('four hole or fastener modules with different names fold into a category', () => {
  const holes = groupModules([hole('a'), hole('b'), hole('c'), hole('d'), box('plate')]);
  assert.deepEqual(holes.map(item => item.type), ['group', 'module']);
  assert.equal(holes[0].label, 'Holes');
  const screws = groupModules(['one', 'two', 'three', 'four', 'five'].map(screw));
  assert.equal(screws[0].label, 'Fasteners');
  assert.equal(screws[0].modules.length, 5);
});

test('three hole modules stay as they are', () => {
  assert.equal(groupModules([hole('a'), hole('b'), hole('c')]).every(item => item.type === 'module'), true);
});

test('a module is in one group only: numbered holes make a family, not part of Holes too', () => {
  const modules = [...Array.from({ length: 3 }, (_, i) => hole(`pin${i}`)), hole('a'), hole('b'), hole('c')];
  const items = groupModules(modules);
  assert.deepEqual(items.map(item => item.type + ':' + (item.label || item.module.name)), ['group:pin', 'module:a', 'module:b', 'module:c']);
});

test('turned off, every module is its own row', () => {
  assert.equal(groupModules(Array.from({ length: 9 }, (_, i) => hole(`h${i}`)), { enabled: false }).length, 9);
});

test('four or more of one class in a row fold into one row named by the class, as the Code view folds them', async () => {
  const strut = name => ({ name, class: 'Bicycle.Parts.Made.Strut' });
  const items = groupModules([strut('top'), strut('down'), strut('seat'), strut('chain'), { name: 'fork', class: 'Geometry.Solids.Box' }]);
  assert.deepEqual(items.map(item => item.type + ':' + (item.label || item.module.name)), ['group:Strut', 'module:fork']);
  assert.equal(items[0].kind, 'run');
});
