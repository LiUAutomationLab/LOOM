import assert from 'node:assert/strict';
import test from 'node:test';
import { libraryView, preferredFocus, selectNeighborhood, semanticGraph } from './src/knowledgeGraphModel.js';
import { focusLibraryNetwork, focusLibraryNetworkType, layoutLibraryNetwork, libraryNetwork, networkDragMembers } from './src/libraryNetwork.js';

test('library map aggregates only visible cross-group method uses', () => {
  const entries = [
    { source_path: 's', name: 'PointXYZ', kind: 'Method', library_group: 'Standard Library', category: 'Geometry' },
    { source_path: 'u', name: 'Wing', kind: 'Example', library_group: 'User Library', project: 'aircraft' },
    { source_path: 'v', name: 'House', kind: 'Example', library_group: 'User Library', project: 'house' },
  ];
  const links = [{ source_path: 'u', target_path: 's', count: 4 }, { source_path: 'v', target_path: 's', count: 2 }];
  const overview = libraryView(entries, links, '');
  assert.equal(overview.groups.length, 3);
  assert.equal(overview.links.length, 2);
  const project = libraryView(entries, links, 'User Library/aircraft');
  assert.deepEqual(project.entries.map(entry => entry.name), ['Wing', 'PointXYZ']);
  assert.equal(project.links.length, 1);
  assert.equal(libraryView(entries.slice(0, 2), links, '').links.length, 1);
});

test('class graph lifts field dependencies and expands by relationship hops', () => {
  const nodes = [
    { element_id: 'a', kind: 'Parameter', symbol_path: 'configuration.span', section: 'configuration' },
    { element_id: 'b', kind: 'Module', symbol_path: 'geometry.point', section: 'geometry' },
    { element_id: 'field', kind: 'Field', parent_element_id: 'b', symbol_path: 'geometry.point.x', section: 'geometry' },
    { element_id: 'c', kind: 'GeometryObject', symbol_path: 'geometry.line', section: 'geometry' },
  ];
  const bindings = [
    { binding_id: 'ab', source_element_id: 'a', target_element_id: 'field', kind: 'Dependency' },
    { binding_id: 'bc', source_element_id: 'b', target_element_id: 'c', kind: 'Assignment' },
  ];
  const model = semanticGraph({ nodes, bindings });
  assert.equal(model.bindings.length, 2);
  assert.equal(model.bindings[0].target, 'b');
  assert.equal(preferredFocus(model), 'b');
  assert.deepEqual(selectNeighborhood(model, { focusId: 'a', depth: 1 }).nodes.map(node => node.element_id), ['a', 'b']);
  assert.deepEqual(selectNeighborhood(model, { focusId: 'a', depth: 2 }).nodes.map(node => node.element_id), ['a', 'b', 'c']);
  assert.deepEqual(selectNeighborhood(model, { focusId: 'b', relation: 'Dependency' }).nodes.map(node => node.element_id), ['a', 'b']);
  assert.deepEqual(selectNeighborhood(model, { focusId: 'b', kind: 'geometry' }).nodes.map(node => node.element_id), ['c']);
});

test('network keeps authored uses distinct from library membership and lays out clusters', () => {
  const entries = [
    { source_path: 'p', name: 'PointXYZ', kind: 'Method', library_group: 'Standard Library', category: 'Geometry' },
    { source_path: 'l', name: 'TwoPointLine', kind: 'Method', library_group: 'Standard Library', category: 'Geometry' },
    { source_path: 'a', name: 'Wing', kind: 'Example', library_group: 'User Library', project: 'aircraft' },
    { source_path: 'h', name: 'House', kind: 'Example', library_group: 'User Library', project: 'house' },
  ];
  const network = libraryNetwork(entries, [
    { source_path: 'a', target_path: 'p', count: 4 },
    { source_path: 'h', target_path: 'l', count: 2 },
    { source_path: 'a', target_path: 'missing', count: 1 },
  ]);
  assert.equal(network.groups, 3);
  assert.equal(network.classes, 4);
  assert.equal(network.uses, 2);
  assert.equal(network.edges.filter(edge => edge.kind === 'membership').length, 4);
  assert.deepEqual(network.edges.filter(edge => edge.kind === 'use').map(edge => [edge.source, edge.target, edge.count]),
    [['class:a', 'class:p', 4], ['class:h', 'class:l', 2]]);
  const positions = layoutLibraryNetwork(network);
  assert.deepEqual(positions, layoutLibraryNetwork(network));
  assert.equal(positions.size, 7);
  const hubs = network.nodes.filter(node => node.kind === 'group').map(node => positions.get(node.id));
  assert.ok(new Set(hubs.map(point => point.x)).size > 1);
  assert.ok(new Set(hubs.map(point => point.y)).size > 1);
  const focused = focusLibraryNetwork(network, 'User Library/aircraft');
  assert.deepEqual(focused.nodes.filter(node => node.kind === 'class').map(node => node.label), ['PointXYZ', 'Wing']);
  assert.equal(focused.uses, 1);
  assert.equal(focused.groups, 2);
});

test('network connects method classes through declared output-type hubs', () => {
  const entries = [
    { source_path: 'p1', name: 'PointXYZ', kind: 'Method', library_group: 'Standard Library', category: 'Geometry/Points', method_signature: { output: { type: 'Point' } } },
    { source_path: 'p2', name: 'PointOffset', kind: 'Method', library_group: 'Standard Library', category: 'Geometry/Points', method_signature: { output: { type: 'Point' } } },
    { source_path: 'line', name: 'TwoPointLine', kind: 'Method', library_group: 'Standard Library', category: 'Geometry/Lines', method_signature: { output: { type: 'Line' } } },
    { source_path: 'wing', name: 'Wing', kind: 'Example', library_group: 'User Library', project: 'aircraft' },
  ];
  const network = libraryNetwork(entries, [{ source_path: 'wing', target_path: 'p1', count: 2 }]);
  assert.equal(network.types, 2);
  assert.equal(network.nodes.find(node => node.id === 'type:Point')?.count, 2);
  assert.deepEqual(network.edges.filter(edge => edge.kind === 'output-type').map(edge => [edge.source, edge.target]),
    [['type:Point', 'class:p1'], ['type:Point', 'class:p2'], ['type:Line', 'class:line']]);
  assert.ok(network.edges.some(edge => edge.source === 'group:Standard Library/Geometry/Points' && edge.target === 'type:Point'));
  assert.ok(!network.edges.some(edge => edge.source === 'group:Standard Library/Geometry/Points' && edge.target === 'class:p1'));
  assert.ok(network.edges.some(edge => edge.source === 'group:Standard Library/Geometry/Lines' && edge.target === 'type:Line'));
  const focused = focusLibraryNetwork(network, 'User Library/aircraft');
  assert.ok(focused.nodes.some(node => node.id === 'type:Point'));
  assert.ok(focused.nodes.some(node => node.id === 'class:p2'));
  assert.equal(focused.uses, 1);
  assert.equal(layoutLibraryNetwork(focused).size, focused.nodes.length);
  const points = focusLibraryNetworkType(focused, 'Point');
  assert.deepEqual(points.nodes.filter(node => node.kind === 'type').map(node => node.label), ['Point']);
  assert.deepEqual(points.nodes.filter(node => node.kind === 'class').map(node => node.label), ['PointXYZ', 'PointOffset', 'Wing']);
  assert.equal(points.uses, 1);
});

test('drag clusters follow structural ownership without pulling shared types or references', () => {
  const entries = [
    { source_path: 'a-point', name: 'PointA', kind: 'Method', library_group: 'Standard Library', category: 'Geometry/A', method_signature: { output: { type: 'Point' } } },
    { source_path: 'a-line', name: 'LineA', kind: 'Method', library_group: 'Standard Library', category: 'Geometry/A', method_signature: { output: { type: 'Line' } } },
    { source_path: 'b-point', name: 'PointB', kind: 'Method', library_group: 'Standard Library', category: 'Geometry/B', method_signature: { output: { type: 'Point' } } },
  ];
  const network = libraryNetwork(entries, [{ source_path: 'a-line', target_path: 'b-point', count: 1 }]);
  assert.deepEqual(networkDragMembers(network, entries, 'group:Standard Library/Geometry/A'),
    ['group:Standard Library/Geometry/A', 'type:Line', 'class:a-point', 'class:a-line']);
  assert.deepEqual(networkDragMembers(network, entries, 'type:Point'),
    ['type:Point', 'class:a-point', 'class:b-point']);
  assert.deepEqual(networkDragMembers(network, entries, 'class:a-line'), ['class:a-line']);
  const filtered = libraryNetwork(entries.slice(0, 2), []);
  assert.ok(!networkDragMembers(filtered, entries, 'group:Standard Library/Geometry/A').includes('type:Point'));
});
