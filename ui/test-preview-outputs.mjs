import assert from 'node:assert/strict';
import {test} from 'node:test';
import {previewOutputGroups,filterPreviewOutputs,sourcePreviewPayload,projectSourcePayload} from './src/previewOutputs.js';

const provenance=port=>({producer_method_instance_id:'truss',output_port:port});
test('temporary isolation preserves source visibility and gives outputs distinct display colours',()=>{
  const wire={meshes:[{id:'a',visibility:true,provenance:provenance('stringers')},{id:'b',visibility:true,provenance:provenance('longerons')}]};
  const before=JSON.stringify(wire),groups=previewOutputGroups(wire);
  assert.notEqual(groups[0].color,groups[1].color);
  const data={points:new Map(),segments:[],meshes:wire.meshes};
  assert.deepEqual(filterPreviewOutputs(data,wire,new Set(),'truss:stringers').meshes.map(x=>x.id),['a']);
  assert.equal(filterPreviewOutputs(data,wire).meshes.length,2);assert.equal(JSON.stringify(wire),before);
});
test('beam and joint visibility is independent and does not mutate evaluated results',()=>{
  const wire={points:[{id:'p',provenance:provenance('jointCenters')}],
    curves:[{id:'beam',provenance:provenance('beams')}],meshes:[{id:'joint',provenance:provenance('joints')}]};
  const data={points:new Map([['p',{}]]),segments:[{id:'beam',from:[0,0,0],to:[1,0,0]}],meshes:wire.meshes};
  const snapshot=JSON.stringify(wire);assert.deepEqual(previewOutputGroups(wire).map(g=>[g.port,g.count]),[['jointCenters',1],['beams',1],['joints',1]]);
  const jointsHidden=filterPreviewOutputs(data,wire,new Set(['truss:joints']));
  assert.equal(jointsHidden.meshes.length,0);assert.equal(jointsHidden.segments.length,1);
  const beamsHidden=filterPreviewOutputs(data,wire,new Set(['truss:beams']));
  assert.equal(beamsHidden.meshes.length,1);assert.equal(beamsHidden.segments.length,0);
  assert.equal(JSON.stringify(wire),snapshot);
});
test('hiding a point output does not break another output whose line uses those endpoints',()=>{
  const wire={points:[{id:'a',provenance:provenance('ribs')}],edges:[{id:'rail',provenance:provenance('rails')}]};
  const data={points:new Map([['a',{}]]),segments:[{id:'rail',from:[0,0,0],to:[1,0,0]}],meshes:[]};
  const result=filterPreviewOutputs(data,wire,new Set(['truss:ribs']));assert.equal(result.points.size,0);assert.equal(result.segments.length,1);
});
test('output keys include the producing instance and counts deduplicate geometry aliases',()=>{
  const wire={points:[{id:'a',provenance:provenance('beams')}],curves:[{id:'a',provenance:provenance('beams')},
    {id:'b',provenance:{producer_method_instance_id:'other',output_port:'beams'}}]};
  assert.deepEqual(previewOutputGroups(wire).map(g=>[g.key,g.count]),[['truss:beams',1],['other:beams',1]]);
});
test('MT visibility filters individual geometric results and reports persisted output state',()=>{
  const wire={points:[{id:'p',visibility:false,provenance:provenance('points')}],
    edges:[{id:'edge',visibility:false,provenance:provenance('edges')}],
    curves:[{id:'curve',visibility:false,provenance:provenance('curves')}],
    meshes:[{id:'wing',visibility:false,provenance:provenance('wing')},{id:'rib',visibility:true,provenance:provenance('rib')}]};
  const data={points:new Map([['p',{}]]),segments:[{id:'edge'},{id:'curve'}],meshes:wire.meshes};
  const filtered=filterPreviewOutputs(data,wire);
  assert.equal(filtered.points.size,0);assert.equal(filtered.segments.length,0);assert.deepEqual(filtered.meshes.map(m=>m.id),['rib']);
  assert.deepEqual(previewOutputGroups(wire).map(g=>[g.port,g.visible]),[['points',false],['edges',false],['curves',false],['wing',false],['rib',true]]);
  // Reopening from source restores visibility with no local hidden-output state.
  wire.meshes[0].visibility=true;
  assert.deepEqual(filterPreviewOutputs(data,wire).meshes.map(m=>m.id),['wing','rib']);
});
test('source-backed preview requests exclude multi-megabyte derived geometry and recipe state',()=>{
  const payload=sourcePreviewPayload({sourcePath:'Model.mt',source:'MT Model {}',parameterValues:{runs:11},geometry:{mesh:'x'.repeat(3000000)},recipe:{derived:'x'.repeat(3000000)}});
  assert(JSON.stringify(payload).length<200);assert.equal(payload.source,'MT Model {}');
  assert(!('geometry' in payload));assert(!('recipe' in payload));
  const fallback=sourcePreviewPayload({sourcePath:'Model.mt',source:'',geometry:{id:1},recipe:{id:2}});
  assert.equal(fallback.geometry.id,1);assert.equal(fallback.recipe.id,2);
});

test('layout projection retains authored geometry and connections but omits derived mesh payloads',()=>{
  const geometry={component_id:'g',parameters:[{id:'count',default_value:11}],wireframe:{mesh:'x'.repeat(3000000)}};
  const recipe={methods:[{id:'truss'}]};
  const payload=projectSourcePayload({sourcePath:'Model.mt',source:'MT Model {}',geometry,recipe,nodePositions:{truss:{x:400,y:160}}});
  assert(JSON.stringify(payload).length<1000);assert.equal(payload.geometry.parameters[0].default_value,11);
  assert.equal(payload.node_positions.truss.x,400);assert.equal(payload.recipe,recipe);
  assert(!('wireframe' in payload.geometry));assert('wireframe' in geometry);
});
