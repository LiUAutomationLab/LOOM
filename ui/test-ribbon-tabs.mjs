// Ribbon + menu: hidden tabs are remembered and a workspace never loses its last tab. Run: node test-ribbon-tabs.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readHiddenTabs, saveHiddenTabs, visibleTabs } from './src/ribbonTabs.js';

const memory = () => { const data = new Map(); return { getItem: key => data.get(key) ?? null, setItem: (key, value) => data.set(key, value), removeItem: key => data.delete(key) }; };

test('hidden tabs round-trip through storage and an empty list clears it', () => {
  const store = memory();
  saveHiddenTabs(store, ['surface', 'insert']);
  assert.deepEqual(readHiddenTabs(store), ['surface', 'insert']);
  saveHiddenTabs(store, []);
  assert.deepEqual(readHiddenTabs(store), []);
  store.setItem('mt-ribbon-hidden-tabs', 'not json');
  assert.deepEqual(readHiddenTabs(store), []);
});

test('the shown tabs skip the hidden ones but keep one when all are hidden', () => {
  const tabs = [{ id: 'model' }, { id: 'surface' }];
  assert.deepEqual(visibleTabs(tabs, ['surface']).map(tab => tab.id), ['model']);
  assert.deepEqual(visibleTabs(tabs, ['model', 'surface']).map(tab => tab.id), ['model']);
});

