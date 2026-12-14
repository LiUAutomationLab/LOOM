import assert from 'node:assert/strict';
import {test} from 'node:test';
import {previewOutputGroups,filterPreviewOutputs,sourcePreviewPayload,projectSourcePayload,expectEditReply,editReplyFor,evaluateUnlessEdited} from './src/previewOutputs.js';

const provenance=port=>({producer_method_instance_id:'truss',output_port:port});
test('beam and joint visibility is independent and does not mutate evaluated results',()=>{
  const wire={points:[{id:'p',provenance:provenance('jointCenters')}],
    curves:[{id:'beam',provenance:provenance('beams')}],meshes:[{id:'joint',provenance:provenance('joints')}]};
  const data={points:new Map([['p',{}]]),segments:[{id:'beam',from:[0,0,0],to:[1,0,0]}],meshes:wire.meshes};
  const snapshot=JSON.stringify(wire);assert.deepEqual(previewOutputGroups(wire).map(g=>[g.port,g.count]),[['jointCenters',1],['beams',1],['joints',1]]);
  assert.deepEqual(previewOutputGroups(wire).map(g=>g.solids),[0,0,1]);   // only the mesh is a body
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
test('source-backed preview requests exclude multi-megabyte derived geometry and recipe state',()=>{
  const payload=sourcePreviewPayload({sourcePath:'Model.mt',source:'MT Model {}',parameterValues:{runs:11},geometry:{mesh:'x'.repeat(3000000)},recipe:{derived:'x'.repeat(3000000)}});
  assert(JSON.stringify(payload).length<200);assert.equal(payload.source,'MT Model {}');
  assert(!('geometry' in payload));assert(!('recipe' in payload));
  assert(!('parameter_values' in payload),'the source states its defaults: the old values of the shown build would rebuild it');
  const fallback=sourcePreviewPayload({sourcePath:'Model.mt',source:'',geometry:{id:1},recipe:{id:2}});
  assert.equal(fallback.geometry.id,1);assert.equal(fallback.recipe.id,2);
  assert.deepEqual(sourcePreviewPayload({sourcePath:'Model.mt',source:'',parameterValues:{runs:11}}).parameter_values,{runs:11});
});

test('layout projection retains authored geometry and connections but omits derived mesh payloads',()=>{
  const geometry={component_id:'g',parameters:[{id:'count',default_value:11}],wireframe:{mesh:'x'.repeat(3000000)}};
  const recipe={methods:[{id:'truss'}]};
  const payload=projectSourcePayload({sourcePath:'Model.mt',source:'MT Model {}',geometry,recipe,nodePositions:{truss:{x:400,y:160}}});
  assert(JSON.stringify(payload).length<1000);assert.equal(payload.geometry.parameters[0].default_value,11);
  assert.equal(payload.node_positions.truss.x,400);assert.equal(payload.recipe,recipe);
  assert(!('wireframe' in payload.geometry));assert('wireframe' in geometry);
});

// A changed parameter: the editor's /edit reply becomes the view's model, so the view's /evaluate of the same text is not sent (P1).
const settle=()=>new Promise(resolve=>setTimeout(resolve,0));
test('the view does not ask /evaluate for a text whose /edit reply is given to it',async()=>{
  let give,asked=0,wanted=true;
  const given=new Promise(resolve=>{give=resolve;});
  expectEditReply('M.mt','text 1',given);
  assert.ok(editReplyFor('M.mt','text 1'));
  assert.equal(editReplyFor('M.mt','text 2'),null,'only the same text');
  assert.equal(editReplyFor('Other.mt','text 1'),null,'only the same model');
  const asking=evaluateUnlessEdited({sourcePath:'M.mt',source:'text 1',ask:()=>{asked++;return 'evaluated';},stillWanted:()=>wanted});
  await settle();assert.equal(asked,0,'nothing is sent while the /edit is on its way');
  give(true);await settle();
  wanted=false;          // the view renders the /edit reply: its effect for this text is cleaned up
  assert.equal(await asking,null);assert.equal(asked,0);
  assert.ok(editReplyFor('M.mt','text 1'),'a given reply stays named a while: an /evaluate due before the view shows it still finds it');
});
test('an /evaluate that comes due after the /edit reply was given, before the view shows it, is not sent either',async()=>{
  let asked=0,wanted=true;
  await expectEditReply('M.mt','landed early',Promise.resolve(true));await settle();
  const asking=evaluateUnlessEdited({sourcePath:'M.mt',source:'landed early',ask:()=>{asked++;return 'evaluated';},stillWanted:()=>wanted});
  setTimeout(()=>{wanted=false;},30);     // the view's render
  assert.equal(await asking,null);assert.equal(asked,0);
});
test('the view asks /evaluate when the /edit reply is not given to it, fails, or there is none',async()=>{
  for(const outcome of [false,'reject']){
    let asked=0;
    expectEditReply('M.mt','text '+outcome,outcome==='reject'?Promise.reject(new Error('build failed')):Promise.resolve(outcome));
    const result=await evaluateUnlessEdited({sourcePath:'M.mt',source:'text '+outcome,ask:()=>{asked++;return 'evaluated';}});
    assert.equal(result,'evaluated');assert.equal(asked,1,String(outcome));
  }
  let asked=0;
  assert.equal(await evaluateUnlessEdited({sourcePath:'M.mt',source:'never edited',ask:()=>{asked++;return 'evaluated';}}),'evaluated');   // finishing a sketch without an /edit
  assert.equal(asked,1);
  assert.equal(await evaluateUnlessEdited({sourcePath:'M.mt',source:'never edited',ask:()=>'x',stillWanted:()=>false}),null,'a view that moved on asks nothing');
});
test('a view that still wants the text after the /edit reply was given asks after all',async()=>{
  let asked=0;
  expectEditReply('M.mt','stuck',Promise.resolve(true));
  const began=Date.now();
  assert.equal(await evaluateUnlessEdited({sourcePath:'M.mt',source:'stuck',ask:()=>{asked++;return 'evaluated';}}),'evaluated');
  assert.equal(asked,1);assert.ok(Date.now()-began>=500,'after waiting for the view to take the reply');
});
test('a newer /edit of the same text replaces the older one',async()=>{
  let first,second;
  expectEditReply('M.mt','same',new Promise(resolve=>{first=resolve;}));
  const newer=expectEditReply('M.mt','same',new Promise(resolve=>{second=resolve;}));
  first(false);await settle();
  assert.equal(editReplyFor('M.mt','same'),newer,'the older settling does not forget the newer');
  second(false);await newer;await settle();
  assert.equal(editReplyFor('M.mt','same'),null,'a reply not given is forgotten at once');
});
