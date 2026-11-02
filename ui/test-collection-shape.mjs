import test from 'node:test';
import assert from 'node:assert/strict';
import {collectionShape,collectionSummary,shortType,sourceItemSummary} from './src/collectionShape.js';
import {moduleConnectionEdit,bodyProducerForGeometry} from './src/mtInstanceGraph.js';

test('grid badges expose shape and counts without flattening or changing values',()=>{
  assert.equal(sourceItemSummary([1,1]),'[1,1]');
  assert.equal(sourceItemSummary([{coordinates:[0,0,0]},{coordinates:[1,1,0]}]),'2 ordered items');
  const grid=Array.from({length:5},()=>Array.from({length:17},()=>({coordinates:[0,0,0]})));
  assert.deepEqual(collectionShape(grid),{dimensions:[5,17],ragged:false,items:85});
  assert.equal(collectionSummary(grid),'5 × 17 · 85 items');
  assert.equal(collectionSummary([[1],[2,3]]),'2 rows · ragged · 3 items');
  assert.equal(collectionSummary([]),'0 ordered items');
  assert.equal(shortType('List<List<Point>>'),'Point[][]');
  assert.equal(grid.length,5);assert.equal(grid[0].length,17);
});

test('nested grid ports connect by exact type without implicit flattening',()=>{
  const graph={basis:'MT source control flow',execution_mode:'Unified',edges:[],nodes:[
    {id:'grid',kind:'Module',outputs:[{name:'points',type:'List<List<Point>>',expression:'components.grid.points'}]},
    {id:'target',kind:'Module',scope:'components',instance_symbol:'target',source_node_id:'target',bindings:{},inputs:[{name:'rows',type:'List<List<Point>>'}]}
  ]};
  const wire={source:'grid',sourceHandle:'out:points',target:'target',targetHandle:'in:rows'};
  assert.equal(moduleConnectionEdit(graph,wire).bindings.rows,'components.grid.points');
  graph.nodes[1].inputs[0].type='List<Point>';
  assert.equal(moduleConnectionEdit(graph,wire),null);
});

test('selected native geometry identifies its real producing MT stage',()=>{
  const graph={nodes:[{id:'sample',kind:'Module',runtime_calls:[{instance_path:'make_output.samples'}]},
    {id:'weave',kind:'Module',runtime_calls:[{instance_path:'make_output.weave'}]}]};
  assert.equal(bodyProducerForGeometry(graph,{provenance:{geometry_id:'make_output.weave.each_row[2].first.point'}}),'weave');
  assert.equal(bodyProducerForGeometry(graph,{provenance:{geometry_id:'make_output.samples.each_row[2].sample.point'}}),'sample');
  assert.equal(bodyProducerForGeometry(graph,{provenance:{geometry_id:'unrelated'}}),null);
});
