import assert from 'node:assert/strict';
import test from 'node:test';
import { fileNeighbourhood, neighbourhoodLayout } from './src/fileNeighbourhood.js';

const entry = (source_path, extra = {}) => ({ source_path, name: source_path.split('/').pop().replace('.mt', ''), kind: 'Method', library_group: 'User Library', project: 'Bike', ...extra });
const entries = [entry('Bike/Bike.mt'), entry('Bike/library/Frame.mt'), entry('Bike/library/Wheel.mt'), entry('Bike/library/Tube.mt'),
  entry('Std/Point.mt', { library_group: 'Standard Library', category: 'Geometry' }), entry('Garage/Garage.mt', { project: 'Garage' })];
const links = [
  { source_path: 'Bike/Bike.mt', target_path: 'Bike/library/Frame.mt', count: 1 },
  { source_path: 'Bike/Bike.mt', target_path: 'Bike/library/Wheel.mt', count: 2 },
  { source_path: 'Bike/library/Frame.mt', target_path: 'Bike/library/Tube.mt', count: 9 },
  { source_path: 'Bike/library/Tube.mt', target_path: 'Std/Point.mt', count: 2 },
  { source_path: 'Bike/library/Wheel.mt', target_path: 'Std/Point.mt', count: 1 },
  { source_path: 'Garage/Garage.mt', target_path: 'Bike/Bike.mt', count: 1 },
];

test('a file shows what it uses, what uses it, and the top models it ends up in', () => {
  const n = fileNeighbourhood(entries, links, 'Bike/library/Tube.mt');
  assert.deepEqual(n.uses.rows.map(r => [r.entry.name, r.count]), [['Point', 2]]);
  assert.deepEqual(n.usedBy.rows.map(r => [r.entry.name, r.count]), [['Frame', 9]]);
  assert.deepEqual(n.endsIn.rows.map(r => [r.entry.name, r.steps, r.via]), [['Garage', 3, 'Bike/library/Frame.mt']], 'Bike is used by Garage, so only Garage is a top model');
  const point = fileNeighbourhood(entries, links, 'Std/Point.mt');
  assert.deepEqual(point.usedBy.rows.map(r => r.entry.name), ['Tube', 'Wheel'], 'more uses first');
  assert.deepEqual(point.endsIn.rows.map(r => r.entry.name), ['Garage'], 'reached by two paths, listed once');
  assert.equal(fileNeighbourhood(entries, links, 'Garage/Garage.mt').endsIn.total, 0);
  assert.equal(fileNeighbourhood(entries, links, 'nope.mt'), null);
});

test('long columns are cut with a count, and the drawing reads left to right', () => {
  const many = Array.from({ length: 30 }, (_, i) => entry(`P/User${i}.mt`));
  const n = fileNeighbourhood([...entries, ...many], many.map(e => ({ source_path: e.source_path, target_path: 'Std/Point.mt', count: 1 })), 'Std/Point.mt', { limit: 10 });
  assert.equal(n.usedBy.rows.length, 10); assert.equal(n.usedBy.more, 20); assert.equal(n.usedBy.all.length, 30);
  const { nodes, edges } = neighbourhoodLayout(fileNeighbourhood(entries, links, 'Bike/library/Tube.mt'));
  const x = id => nodes.find(node => node.id === id).x;
  assert.ok(x('uses:Std/Point.mt') < x('center') && x('center') < x('usedBy:Bike/library/Frame.mt') && x('usedBy:Bike/library/Frame.mt') < x('endsIn:Garage/Garage.mt'));
  assert.ok(edges.some(e => e.source === 'usedBy:Bike/library/Frame.mt' && e.target === 'endsIn:Garage/Garage.mt' && e.kind === 'reach'));
  assert.ok(fileNeighbourhood([entry('Lone.mt')], [], 'Lone.mt').standalone);
});
