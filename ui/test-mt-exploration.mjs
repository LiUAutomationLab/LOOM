import assert from 'node:assert/strict';
import test from 'node:test';
import { currentMtGraph } from './src/currentMtGraph.js';
import { mtExploration, mtNeighbors, mtSections } from './src/mtExploration.js';

const path = 'User Library/demo/Model.mt';
const entries = [{ source_path: path, name: 'Model', project: 'demo', library_group: 'User Library' }];
const graph = { class: { source_path: path }, nodes: [
  { element_id: 'root', kind: 'ClassRoot', symbol_path: '@class' },
  { element_id: 'length', kind: 'Parameter', section: 'configuration', parent_element_id: 'root', display_name: 'length', symbol_path: 'configuration.length' },
  { element_id: 'point1', kind: 'GeometryObject', section: 'geometry', parent_element_id: 'root', display_name: 'point1', symbol_path: 'geometry.point1', construction_name: 'Geometry.Points.PointXYZ' },
  { element_id: 'point2', kind: 'GeometryObject', section: 'geometry', parent_element_id: 'root', display_name: 'point2', symbol_path: 'geometry.point2', construction_name: 'Geometry.Points.PointOffset' },
], bindings: [
  { binding_id: 'a', source_element_id: 'length', target_element_id: 'point2', target_slot: 'dx' },
  { binding_id: 'b', source_element_id: 'point1', target_element_id: 'point2', target_slot: 'referencePoint' },
] };
const model = currentMtGraph(entries, path, path, graph, { limit: graph.nodes.length });

test('file exploration starts with sections, not a hairball of instances', () => {
  assert.deepEqual(mtSections(model).map(section => section.name), ['configuration', 'geometry']);
  const view = mtExploration(model, path);
  assert.equal(view.nodes.filter(node => node.kind === 'instance').length, 0);
  assert.equal(view.nodes.filter(node => node.kind === 'section').length, 2);
  assert.equal(view.edges.filter(edge => edge.kind === 'dependency').length, 0);
});

test('section and neighbor expansion exposes actual authored dependencies', () => {
  const first = mtExploration(model, path, { pages: { geometry: 6 } });
  assert.equal(first.nodes.filter(node => node.kind === 'instance').length, 2);
  assert.equal(first.edges.filter(edge => edge.kind === 'dependency').length, 0);
  assert.deepEqual(mtNeighbors(model, 'instance:point2', 'inputs').map(node => node.label), ['length', 'point1']);
  assert.deepEqual(mtNeighbors(model, 'instance:point2', 'consumers'), []);
  const next = mtExploration(model, path, { pages: { geometry: 6 }, expanded: { 'instance:point2': 8 } });
  assert.equal(next.nodes.filter(node => node.kind === 'instance').length, 3);
  assert.equal(next.edges.filter(edge => edge.kind === 'dependency').length, 2);
  assert.ok(next.edges.every(edge => next.nodes.some(node => node.id === edge.source) && next.nodes.some(node => node.id === edge.target)));
});

test('focus shows one hop and hiding removes an instance and its links', () => {
  const focused = mtExploration(model, path, { selected: 'instance:point2', focusOnly: true });
  assert.deepEqual(new Set(focused.nodes.map(node => node.id)), new Set(['instance:point2', 'instance:length', 'instance:point1']));
  assert.equal(focused.edges.length, 2);
  const hidden = mtExploration(model, path, { pages: { geometry: 6 }, expanded: { 'instance:point2': 8 }, hidden: ['instance:length'] });
  assert.ok(!hidden.nodes.some(node => node.id === 'instance:length'));
  assert.ok(!hidden.edges.some(edge => edge.source === 'instance:length'));
});
