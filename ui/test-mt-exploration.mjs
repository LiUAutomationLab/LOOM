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

test('zoom reveals the nearest section progressively without clicking its hub', () => {
  const center = { x: 0, y: 175 };
  const collapsed = mtExploration(model, path, { zoom: 0.7, center });
  assert.equal(collapsed.nodes.filter(node => node.kind === 'instance').length, 0);
  const expanded = mtExploration(model, path, { zoom: 0.9, center });
  assert.equal(expanded.automaticSection, 'geometry');
  assert.deepEqual(new Set(expanded.nodes.filter(node => node.kind === 'instance').map(node => node.label)), new Set(['point1', 'point2']));
  const configuration = mtExploration(model, path, { zoom: 0.9, center: { x: 0, y: -175 } });
  assert.deepEqual(configuration.nodes.filter(node => node.kind === 'instance').map(node => node.label), ['length']);
  assert.equal(mtExploration(model, path, { zoom: 0.7, center }).nodes.filter(node => node.kind === 'instance').length, 0);
});

test('close zoom includes less-connected rail methods, not only the first page', () => {
  const extraNodes = Array.from({ length: 30 }, (_, index) => ({ element_id: `extra${index}`, kind: 'Module',
    section: 'geometry', parent_element_id: 'root', display_name: `extra${index}`, symbol_path: `geometry.extra${index}` }));
  const rail = { element_id: 'rail', kind: 'Module', section: 'geometry', parent_element_id: 'root',
    display_name: 'rail1_baseRight', symbol_path: 'geometry.rail1_baseRight', construction_name: 'Geometry.Curves.TwoPointLine' };
  const large = currentMtGraph(entries, path, path, { ...graph, nodes: [...graph.nodes, ...extraNodes, rail] }, { limit: 100 });
  const close = mtExploration(large, path, { zoom: 1.35, center: { x: 0, y: 175 } });
  assert.ok(close.nodes.some(node => node.label === 'rail1_baseRight'));
  assert.equal(close.nodes.filter(node => node.kind === 'instance').length, 33);
});
