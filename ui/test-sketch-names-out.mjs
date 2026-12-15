// The names of a sketch's points, lines and driven sizes in a panel's list (gap audit SK-127, SK-128), and a pick that carries its name (SK-125).
import test from 'node:test';
import assert from 'node:assert/strict';
import { moveDirectedPick, parseDirectedPicks, pickedValue, suggestionsFor } from './src/moduleCommands.js';

const CATALOG = [{ class: 'Geometry.Sketches.Sketch', outputs: [{ name: 'profile', type: 'ClosedProfile' }, { name: 'points', type: 'List<Point>' }] }];
const SKETCH = { name: 'layout', class: 'Geometry.Sketches.Sketch', bindings: { entities: '["point a 0 0", "point pivot 1 1", "line top a pivot", "ref distance a pivot name:reach", "ref angle top H name:lean", "ref radius c"]' } };

test('a panel offers them by name', () => {
  const rows = suggestionsFor([SKETCH], CATALOG).filter(row => row.type.startsWith('named:'));
  assert.deepEqual(rows.map(row => [row.text, row.type]), [['layout.points.a', 'named:Point'], ['layout.points.pivot', 'named:Point'], ['layout.lines.top', 'named:Line'],
    ['layout.sizes.reach', 'named:Length'], ['layout.sizes.lean', 'named:Angle']]);
});

test('a 3D sketch offers its driven sizes', () => {
  const route = { name: 'route', class: 'Geometry.Sketches.Sketch3D', bindings: { entities: '["point a 0 0 0", "line l a b", "ref pathlength l name:pipe", "ref dx a b"]' } };
  assert.deepEqual(suggestionsFor([route], CATALOG).filter(row => row.type.startsWith('named:')).map(row => [row.text, row.type]), [['route.sizes.pipe', 'named:Length']]);
});

test('nothing fills a field with one by itself', () => {
  assert.equal(pickedValue('layout', 'Point', suggestionsFor([SKETCH], CATALOG)), null);
});

test('a pick with a name is read and kept, and a moved one loses it', () => {
  const text = '[Pick(1 mm, 2 mm, 3 mm, 0, 0, 1, "pad#l2+pad:top"), Pick(4 mm, 5 mm, 6 mm, 1, 0, 0)]';
  assert.deepEqual(parseDirectedPicks(text).map(pick => pick.name), ['pad#l2+pad:top', undefined]);
  assert.match(moveDirectedPick(text, 1, 0, 0.01), /"pad#l2\+pad:top"\), Pick\(0\.01/);
  assert.doesNotMatch(moveDirectedPick(text, 0, 0, 0.01), /"/);
});
