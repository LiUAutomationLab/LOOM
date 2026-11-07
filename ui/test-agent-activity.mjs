import assert from 'node:assert/strict';
import {test} from 'node:test';
import {activityExport, boundedEvidence, savedWorkflowEvent} from './src/agentActivityData.js';

test('evidence export bounds large geometry and redacts credentials without mutating tool evidence',()=>{
  const result={native_brep:'private native payload',OPENAI_API_KEY:'secret-value',request:'password=hello Bearer abc',
    stations:Array.from({length:40},(_,i)=>i),signature:{outputs:[{name:'solid',type:'Solid'}]}};
  const before=structuredClone(result),turn={question:'Inspect',context:{source_hash:'abc',unsaved:true},
    agent_activity:{model_invocations:0,supervisor_steps:[]},trace:[],observations:[{skill:'inspect_model',result}]};
  const exported=activityExport(turn);
  assert.deepEqual(result,before);
  const safe=exported.observations[0].result;
  assert.equal(safe.native_brep,'[omitted]');assert.equal(safe.OPENAI_API_KEY,'[omitted]');
  assert.equal(safe.stations.items.length,16);assert.equal(safe.stations.total_items,40);assert.equal(safe.stations.truncated,true);
  assert.deepEqual(safe.signature,result.signature);assert.doesNotMatch(safe.request,/hello|abc/);
  assert.equal(exported.agent_activity.model_invocations,0);assert.equal(exported.context.unsaved,true);
});

test('historical turns have unknown activity, never an invented zero model-call count',()=>{
  assert.equal(activityExport({mode:'library_tools',trace:[]}).agent_activity,null);
  let deep={};for(let i=0;i<12;i++)deep={child:deep};
  assert.match(JSON.stringify(boundedEvidence(deep)),/omitted/);
});

test('only a matching real save receipt after application creates a saved event',()=>{
  const applied={source_path:'User Library/WingTutorial/TutorialWing.mt',source:'reviewed MT',requested_at:1000};
  const receipt={source_path:applied.source_path,draft_source:applied.source,content_hash:'saved-hash',saved_at:new Date(2000).toISOString()};
  assert.equal(savedWorkflowEvent(null,applied),null);
  assert.equal(savedWorkflowEvent({...receipt,source_path:'another.mt'},applied),null);
  assert.equal(savedWorkflowEvent({...receipt,saved_at:new Date(0).toISOString()},applied),null);
  assert.equal(savedWorkflowEvent({...receipt,saved_at:'invalid'},applied),null);
  assert.equal(savedWorkflowEvent(receipt,applied).exact_reviewed_draft,true);
  assert.equal(savedWorkflowEvent({...receipt,draft_source:'edited later'},applied).exact_reviewed_draft,false);
  assert.equal(savedWorkflowEvent(receipt,applied).content_hash,'saved-hash');
});
