import assert from 'node:assert/strict';
import { test } from 'node:test';
import { highlightedGeometryIds, nextGeometrySelection } from './src/geometryMultiSelection.js';

test('Ctrl-click toggles objects while a plain click replaces selection', () => {
  assert.deepEqual(nextGeometrySelection([], 'a', false), ['a']);
  assert.deepEqual(nextGeometrySelection(['a'], 'b', true), ['a', 'b']);
  assert.deepEqual(nextGeometrySelection(['a', 'b'], 'a', true), ['b']);
  assert.deepEqual(nextGeometrySelection(['b'], null, true), ['b']);
  assert.deepEqual(nextGeometrySelection(['a', 'b'], 'c', false), ['c']);
  assert.deepEqual(nextGeometrySelection(['a', 'b'], null, false), []);
});

test('selected points, lines, and composite members highlight together', () => {
  const segments = [{ id: 'line', source: 'start', target: 'end' }];
  const info = { profile: { hoverObjectIds: ['profile', 'start'] } };
  const result = highlightedGeometryIds(['profile', 'line'], info, segments);
  assert.deepEqual(result.highlighted, segments);
  assert.deepEqual(result.ids, new Set(['profile', 'start', 'line', 'end']));
});
