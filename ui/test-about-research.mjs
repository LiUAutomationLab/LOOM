import assert from 'node:assert/strict';
import test from 'node:test';
import { existsSync } from 'node:fs';
import { DEVELOPED_AT, GROUP, NEXT, PRODUCT_REALISATION, RESEARCH, whereIs } from './src/aboutContent.js';
import { COMMAND_TABS } from './src/commandMap.js';

test('about: says which division, department and university make the app', () => {
  assert.match(DEVELOPED_AT, /Product Realisation \(PRO\)/);
  assert.match(DEVELOPED_AT, /Management and Engineering \(IEI\)/);
  assert.match(DEVELOPED_AT, /Linköping University/);
  assert.equal(Object.values(GROUP).length, 3);
  assert.ok(PRODUCT_REALISATION.length >= 2 && PRODUCT_REALISATION.every(text => text.length > 60));
  assert.match(NEXT, /Planned/);
});

test('research: every study names its source, what it found, what the app does with it, and where to try it', () => {
  assert.ok(RESEARCH.length >= 2);
  assert.equal(new Set(RESEARCH.map(item => item.id)).size, RESEARCH.length);
  for (const item of RESEARCH) {
    for (const key of ['title', 'source', 'study', 'inApp']) assert.ok(item[key] && item[key].length > 20, `${item.id} needs ${key}`);
    assert.ok(COMMAND_TABS.some(tab => tab.id === item.tab), `${item.id}: ${item.tab} is not a ribbon tab`);
    assert.match(whereIs(item.tab), /^\w[\w ]* > \w[\w ]*$/, `${item.id}: where it lives is read from the ribbon`);
    if (item.model) assert.ok(existsSync(new URL(`../model_library/${item.model}`, import.meta.url)), `${item.id}: ${item.model} is not in the library`);
  }
});

test('research: the where-line follows the ribbon, and the two papers the code cites are both here', () => {
  assert.equal(whereIs('sim_forming'), 'Simulation > Forming');
  assert.equal(whereIs('prod_packaging'), 'Production > Packaging');
  assert.equal(whereIs('nonsense'), '');
  const sources = RESEARCH.map(item => item.source).join(' ');
  assert.match(sources, /Kheirandish, Jonsson and Tarkian/);
  assert.match(sources, /Jimenez Romanillos/);
});
