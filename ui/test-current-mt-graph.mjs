import assert from 'node:assert/strict';
import test from 'node:test';
import { currentMtGraph } from './src/currentMtGraph.js';
import { mtSections } from './src/mtExploration.js';
import { semanticGraph } from './src/knowledgeGraphModel.js';

const files = [
  { source_path: 'User Library/demo/Model.mt', name: 'Model', kind: 'Model', project: 'demo', library_group: 'User Library' },
  { source_path: 'User Library/demo/Components/Part.mt', name: 'Part', kind: 'Component', project: 'demo', library_group: 'User Library' },
  { source_path: 'Standard Library/Geometry/PointXYZ.mt', name: 'PointXYZ', kind: 'Method', library_group: 'Standard Library' },
];
const graph = { class: { source_path: files[0].source_path }, nodes: [
  { element_id: 'root', kind: 'ClassRoot', symbol_path: '@class' },
  { element_id: 'length', kind: 'Parameter', parent_element_id: 'root', display_name: 'length', symbol_path: 'configuration.length' },
  { element_id: 'point1', kind: 'GeometryObject', parent_element_id: 'root', display_name: 'point1', symbol_path: 'geometry.point1', construction_name: 'Geometry.Points.PointXYZ' },
  { element_id: 'point2', kind: 'GeometryObject', parent_element_id: 'root', display_name: 'point2', symbol_path: 'geometry.point2', construction_name: 'Geometry.Points.PointXYZ' },
  { element_id: 'x', kind: 'Field', parent_element_id: 'point2', symbol_path: 'geometry.point2.x' },
], bindings: [
  { binding_id: 'a', source_element_id: 'length', target_element_id: 'point2', kind: 'Dependency', target_slot: 'x' },
  { binding_id: 'b', source_element_id: 'point1', target_element_id: 'point2', kind: 'Assignment', target_slot: 'referencePoint' },
] };

test('algorithm bodies and scripted statements survive both knowledge projections',()=>{
  const nodes=[...graph.nodes,
    {element_id:'body',kind:'Computation',section:'algorithm',parent_element_id:'root',symbol_path:'algorithm.body'},
    {element_id:'loop',kind:'Loop',section:'algorithm',parent_element_id:'root',symbol_path:'algorithm.each_item'},
    {element_id:'list',kind:'ComputedValue',section:'algorithm',parent_element_id:'root',symbol_path:'algorithm.results'}];
  const model=currentMtGraph(files,files[0].source_path,files[0].source_path,{...graph,nodes});
  assert.equal(mtSections(model).find(s=>s.name==='algorithm').label,'Algorithm');
  assert.equal(mtSections(model).find(s=>s.name==='algorithm').nodes.length,3);
  assert(semanticGraph({...graph,nodes}).nodes.some(n=>n.element_id==='body'));
});

test('Current MT centers project and retains individual authored instances and actual dependencies', () => {
  const model = currentMtGraph(files, files[0].source_path, files[0].source_path, graph);
  assert.equal(model.nodes[0].id, 'project');
  assert.equal(model.nodes[0].label, 'demo');
  assert.equal(model.nodes.filter(node => node.kind === 'file').length, 2);
  assert.equal(model.nodes.filter(node => node.kind === 'instance').length, 3);
  assert.equal(model.nodes.filter(node => node.element?.construction_name === 'Geometry.Points.PointXYZ').length, 2);
  assert.ok(model.edges.some(edge => edge.kind === 'dependency' && edge.source === 'instance:point1' && edge.target === 'instance:point2'));
  assert.ok(model.edges.some(edge => edge.kind === 'dependency' && edge.source === 'instance:length' && edge.target === 'instance:point2'));
  assert.ok(!model.nodes.some(node => node.kind === 'type'), 'library output-type hubs do not belong in the instance view');
});

test('filtering and progressive reveal keep honest totals', () => {
  const filtered = currentMtGraph(files, files[0].source_path, files[0].source_path, graph,
    { kind: 'GeometryObject', search: 'point', limit: 1 });
  assert.equal(filtered.total, 2);
  assert.equal(filtered.shown, 1);
  assert.equal(filtered.nodes.filter(node => node.kind === 'instance').length, 1);
  assert.ok(filtered.edges.every(edge => filtered.nodes.some(node => node.id === edge.source)));
});
