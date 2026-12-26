import assert from 'node:assert/strict';
import test from 'node:test';
import { aggregateMtGraph } from './src/mtAggregation.js';
import { layoutLibraryGraph } from './src/libraryForceLayout.js';

const path = 'User Library/Test/Model.mt';
const instances = Array.from({ length: 12 }, (_, index) => ({
  id: `instance:${index}`, kind: 'instance', label: `point${index}`,
  element: { section: 'geometry', kind: 'GeometryObject', mt_type: 'Point',
    symbol_path: `geometry.point${index}` }, size: 32,
}));
const mt = { nodes: [{ id: `file:${path}`, kind: 'file', label: 'Model', size: 92 }, ...instances],
  edges: [
    { id: 'a', kind: 'dependency', source: 'instance:0', target: 'instance:1', bindings: [{ binding_id: 'a' }] },
    { id: 'b', kind: 'dependency', source: 'instance:1', target: 'instance:10', bindings: [{ binding_id: 'b' }] },
  ] };

test('MT graph rolls dependencies up and reveals original instances in bounded batches', () => {
  const top = aggregateMtGraph(mt, path);
  assert.equal(top.nodes.filter(node => node.kind === 'instance').length, 0);
  assert.equal(top.sections[0].nodes.length, 12);
  const section = aggregateMtGraph(mt, path, { section: 'section:geometry' });
  assert.equal(section.nodes.filter(node => node.kind === 'aggregate').length, 1);
  const category = aggregateMtGraph(mt, path, { section: 'section:geometry', category: 'category:geometry:Point' });
  const batches = category.nodes.filter(node => node.id.startsWith('batch:'));
  assert.equal(batches.length, 2);
  const split = { ...mt, edges: [...mt.edges, { id: 'cross', kind: 'dependency',
    source: batches[0].members[0].id, target: batches[1].members[0].id,
    bindings: [{ binding_id: 'cross' }] }] };
  const rolled = aggregateMtGraph(split, path, { section: 'section:geometry', category: 'category:geometry:Point' });
  assert.equal(rolled.edges.find(edge => edge.kind === 'dependency' && edge.source === batches[0].id && edge.target === batches[1].id)?.count, 1);
  const leaf = aggregateMtGraph(split, path, { section: 'section:geometry', category: 'category:geometry:Point', batch: batches[0].id });
  assert.equal(leaf.nodes.filter(node => node.kind === 'instance').length, 9);
  assert.ok(leaf.edges.some(edge => edge.kind === 'dependency' && edge.source === batches[0].members[0].id && edge.target === batches[1].id));
  const original = aggregateMtGraph(split, path, { section: 'section:geometry', category: 'category:geometry:Point',
    batch: batches[0].id, originalOnly: true });
  assert.ok(original.nodes.every(node => node.kind === 'instance'));
  assert.ok(original.edges.every(edge => edge.source.startsWith('instance:') && edge.target.startsWith('instance:')));
});

test('MT sections remain open together and exposed instances retain cross-section links', () => {
  const configuration = { id: 'instance:parameter', kind: 'instance', label: 'span', size: 32,
    element: { section: 'configuration', kind: 'Parameter', symbol_path: 'configuration.span' } };
  const multi = { nodes: [...mt.nodes, configuration], edges: [...mt.edges,
    { id: 'input', kind: 'dependency', source: configuration.id, target: instances[0].id,
      bindings: [{ binding_id: 'input' }] }] };
  const view = aggregateMtGraph(multi, path, { sections: ['section:geometry', 'section:configuration'],
    categories: ['category:geometry:Point', 'category:configuration:Parameter'],
    batches: ['batch:geometry:Point:0'] });
  assert.ok(view.nodes.find(node => node.id === 'section:geometry')?.expanded);
  assert.ok(view.nodes.find(node => node.id === 'section:configuration')?.expanded);
  assert.ok(view.nodes.some(node => node.id === configuration.id));
  assert.ok(view.edges.some(edge => edge.kind === 'dependency' && edge.source === configuration.id &&
    edge.target === instances[0].id));
  const laid = layoutLibraryGraph({ nodes: view.nodes.map(node => ({ ...node,
    kind: node.kind === 'file' || node.kind === 'section' ? 'group'
      : node.kind === 'instance' ? 'class' : 'category' })),
  edges: view.edges.map(edge => ({ ...edge, kind: edge.kind === 'dependency' ? 'use' : 'membership' })) });
  assert.ok(view.nodes.every(node => Number.isFinite(laid[node.id].x) && Number.isFinite(laid[node.id].y)));
});

test('expanded dense branches reserve space and reflow neighboring clusters', () => {
  const file = { id: 'file', kind: 'group', position: { x: 0, y: 0 } };
  const section = { id: 'section', kind: 'category', parentId: 'file', position: { x: 0, y: -200 } };
  const dense = { id: 'dense', kind: 'category', parentId: 'section', position: { x: -200, y: -400 } };
  const neighbor = { id: 'neighbor', kind: 'category', parentId: 'section', position: { x: 200, y: -400 } };
  const leaves = Array.from({ length: 23 }, (_, index) => ({ id: `method:${index}`,
    kind: 'class', parentId: 'dense', position: { x: index * 8, y: -600 } }));
  const others = Array.from({ length: 7 }, (_, index) => ({ id: `other:${index}`,
    kind: 'class', parentId: 'neighbor', position: { x: index * 8, y: -600 } }));
  const first = layoutLibraryGraph({ nodes: [file, section, dense, neighbor, ...leaves], edges: [] });
  const second = layoutLibraryGraph({ nodes: [file, section, dense, neighbor, ...leaves, ...others], edges: [] });
  const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  for (let i = 0; i < leaves.length; i += 1) {
    for (let j = i + 1; j < leaves.length; j += 1) {
      assert.ok(distance(second[leaves[i].id], second[leaves[j].id]) > 95);
    }
  }
  assert.ok(distance(first.neighbor, second.neighbor) > 10);
  assert.ok(leaves.every(node => Number.isFinite(second[node.id].x) && Number.isFinite(second[node.id].y)));
});
