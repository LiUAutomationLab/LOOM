import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {modellingProjection,implementationConnections,connectionBindings,connectionIsMuted,bodyGraphDeletion,moduleConnectionEdit} from './src/mtInstanceGraph.js';

test('real fuselage keeps original port endpoints and merges only repeated paths on the same wire',()=>{
  const raw=JSON.parse(readFileSync(new URL('./fixtures/simple-fuselage-connectors.json',import.meta.url)));
  const before=structuredClone(raw),graph=modellingProjection(raw),edges=implementationConnections(graph.edges);
  assert.equal(graph.nodes.length,6);assert.equal(graph.edges.length,48);
  assert.equal(edges.length,42);assert.equal(edges.filter(edge=>edge.scripted).length,40);
  for(const edge of edges)for(const connection of edge.connections) {
    assert.equal(edge.source_port,connection.source_port);assert.equal(edge.target_port,connection.target_port);
  }
  assert.equal(moduleConnectionEdit(graph,{source:'body:@inputs',target:'body:algorithm.noseCap',
    sourceHandle:'script:out:body:algorithm.noseCap',targetHandle:'script:in:body:@inputs'}),null);
  assert.equal(edges.flatMap(edge=>edge.connections).length,48);
  for(const path of graph.edges)assert.equal(edges.flatMap(edge=>edge.connections).filter(candidate=>candidate===path).length,1);
  assert.deepEqual(raw,before);
  const inputsToCap=edges.find(edge=>edge.source==='body:@inputs' && edge.target==='body:algorithm.noseCap' && edge.connections.length>1);
  const detail=connectionBindings(inputsToCap.connections,graph.nodes);
  assert.equal(detail.length,1);assert.equal(detail[0].port,'boundaryCurves');
  assert.equal(detail[0].sources.length,1);assert.ok(detail[0].scripts.length>1);
  assert.equal(detail[0].expression,'[uppers[0], lowers[0]]');
  const skin=connectionBindings(edges.find(edge=>edge.source==='body:@inputs' && edge.target==='body:@outputs' && edge.target_port==='skin').connections,graph.nodes).find(binding=>binding.port==='skin');
  assert.equal(skin.expression,'algorithm.skin');
  const deletion=bodyGraphDeletion(graph,{nodes:[],edges:[{data:{connections:inputsToCap.connections}}]});
  assert.deepEqual(deletion,{node_ids:[],connections:[{target:'body:algorithm.noseCap',target_port:'boundaryCurves'}]});
});

test('only identical port endpoints are grouped; different ports and direct connections stay separate',()=>{
  const rows=[{source:'a',source_port:'solid',target:'b',target_port:'solid'},
    {source:'a',source_port:'count',target:'b',target_port:'size',scripted:true,script_chain:['size']},
    {source:'a',source_port:'count',target:'b',target_port:'size',scripted:true,script_chain:['scale','size']},
    {source:'a',source_port:'plane',target:'b',target_port:'plane'},
    {source:'a',source_port:'span',target:'b',target_port:'size',scripted:true,script_chain:['size']}];
  const before=structuredClone(rows),edges=implementationConnections(rows);
  assert.equal(edges.length,4);assert.equal(edges[0].source_port,'solid');assert.equal(edges[2].target_port,'plane');
  assert.equal(edges[3].source_port,'span');
  assert.deepEqual(edges[1].connections,[rows[1],rows[2]]);assert.deepEqual(rows,before);
  const reordered=implementationConnections([{source:'other',source_port:'x',target:'b',target_port:'x'},...rows]);
  assert.deepEqual(reordered.slice(1).map(edge=>edge.id),edges.map(edge=>edge.id));
});

test('connection details retain target bindings, distinct inputs and every unique script path',()=>{
  const rows=[{source:'a',source_port:'x',target:'b',target_port:'height',scripted:true,script_chain:['offset']},
    {source:'a',source_port:'x',target:'b',target_port:'height',scripted:true,script_chain:['offset']},
    {source:'a',source_port:'y',target:'b',target_port:'height',scripted:true,script_chain:['scale','offset']},
    {source:'a',source_port:'x',target:'b',target_port:'width',scripted:true,script_chain:['width']}];
  const nodes=[{id:'a',label:'Inputs'}, {id:'b',label:'plate',bindings:{height:'inputs.x + inputs.y',width:'inputs.x * 2'}}];
  const detail=connectionBindings(rows,nodes);
  assert.deepEqual(detail.map(row=>row.label),['plate.height','plate.width']);
  assert.equal(detail[0].expression,'inputs.x + inputs.y');
  assert.deepEqual(detail[0].sources,['Inputs.x','Inputs.y']);
  assert.deepEqual(detail[0].scripts,['offset','scale → offset']);
});

test('selection highlights incident wires without changing graph, geometry or layout',()=>{
  const edge={id:'a-b',source:'a',target:'b'},before=structuredClone(edge);
  assert.equal(connectionIsMuted(edge,{nodes:[],edges:[]}),false);
  assert.equal(connectionIsMuted(edge,{nodes:[{id:'a'}],edges:[]}),false);
  assert.equal(connectionIsMuted(edge,{nodes:[{id:'b'}],edges:[]}),false);
  assert.equal(connectionIsMuted(edge,{nodes:[{id:'other'}],edges:[]}),true);
  assert.equal(connectionIsMuted(edge,{nodes:[],edges:[{id:'a-b'}]}),false);
  assert.equal(connectionIsMuted(edge,{nodes:[],edges:[{id:'other'}]}),true);
  assert.deepEqual(edge,before);
});
