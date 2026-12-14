import assert from 'node:assert/strict';
import test from 'node:test';
import { dependentsOf, readsFrom, relatedTo } from './src/featureLinks.js';
test('what a feature feeds: the features that name it in a binding', () => {
  const modules = [{ name: 'sk', bindings: {} }, { name: 'ex', bindings: { profile: 'sk.profile', plane: 'sk.plane' } }, { name: 'fil', bindings: { solid: 'ex.solid', radius: '2 mm' } }, { name: 'hole', bindings: { solid: 'fil.solid', at: 'sk.plane' } }];
  assert.deepEqual(dependentsOf('sk', modules), ['ex', 'hole']);
  assert.deepEqual(dependentsOf('ex', modules), ['fil']);
  assert.deepEqual(dependentsOf('hole', modules), []);
  assert.deepEqual(dependentsOf('nothing', modules), []);
  assert.deepEqual(readsFrom({ a: 'sk.profile' }, new Set(['sk'])), ['sk']);
});

test('the whole chain: what a change reaches, and what a feature is built from', () => {
  const modules = [{ name: 'sk', bindings: {} }, { name: 'ex', bindings: { profile: 'sk.profile' } }, { name: 'fil', bindings: { solid: 'ex.solid' } }, { name: 'other', bindings: {} }, { name: 'loop', bindings: { a: 'loop.x' } }];
  assert.deepEqual(relatedTo('sk', 'feeds', modules), ['ex', 'fil']);
  assert.deepEqual(relatedTo('fil', 'reads', modules), ['sk', 'ex']);
  assert.deepEqual(relatedTo('other', 'feeds', modules), []);
  assert.deepEqual(relatedTo('loop', 'reads', modules), [], 'a feature never relates to itself');
});
