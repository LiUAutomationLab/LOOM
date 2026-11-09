import assert from 'node:assert/strict';
import test from 'node:test';
import { moduleConnectionEdit, layoutBodyInstances, bodyRegionGraph, modellingProjection, modellingConnections, readableFormula, visibleBinding, bodyNodePositions, movedBodyPositions, bodyGraphDeletion, bodyViewPositions, bodyStoredPositions } from './src/mtInstanceGraph.js';

test('modelling and implementation diagrams preserve independent positions for the same MT instances',()=>{
  const modelling={'body:algorithm.pipe':{x:200,y:0}},implementation={'body:algorithm.pipe':{x:850,y:120}};
  const saved={...bodyStoredPositions(modelling),...bodyStoredPositions(implementation,true)};
  assert.deepEqual(bodyViewPositions(saved),modelling);
  assert.deepEqual(bodyViewPositions(saved,true),implementation);
});

test('disconnecting a wire keeps existing boxes in place when dependency columns change',()=>{
  const nodes=[{id:'first',position:{x:0,y:0}},{id:'consumer',position:{x:340,y:0}},{id:'last',position:{x:680,y:0}}];
  const original=bodyNodePositions(nodes,layoutBodyInstances(nodes,{},true));
  const disconnected=nodes.map(node=>({...node,position:{x:0,y:0}}));
  const changedLayout=layoutBodyInstances(disconnected,{},true);
  assert.notDeepEqual(changedLayout,original);
  assert.deepEqual(bodyNodePositions(disconnected,changedLayout,{}, {},original),original);
  assert.deepEqual(bodyNodePositions(disconnected,changedLayout,{consumer:{x:500,y:120}},{},original).consumer,{x:500,y:120});
});

test('both graph views delete source declarations and resolve formula boxes to their owning binding',()=>{
  const module={id:'body:algorithm.line',kind:'Module',source_span:[10,60]};
  const formula={id:module.id+'/binding/length',kind:'Expression',source_span:[10,60],edit_target:{node_id:module.id,field:'binding',port:'length'}};
  const graph={nodes:[module,formula,{id:'body:@inputs',kind:'LanguageInputs'}]};
  assert.deepEqual(bodyGraphDeletion(graph,{nodes:[module],edges:[]}),{node_ids:[module.id],connections:[]});
  const edge={data:{connections:[{target:formula.id,target_port:'dependency1'}]}};
  assert.deepEqual(bodyGraphDeletion(graph,{nodes:[formula],edges:[edge]}),{node_ids:[],connections:[{target:module.id,target_port:'length'}]});
  assert.deepEqual(bodyGraphDeletion(graph,{nodes:[{id:'body:@inputs'}],edges:[]}),{node_ids:[],connections:[]});
});

test('dragged and saved MT body nodes override automatic layout without changing other regions',()=>{
  const nodes=[{id:'body:components.beams',position:{x:10,y:20}},{id:'other',position:{x:0,y:0}}];
  const saved={'body:components.beams':{x:500,y:-200},'body:geometry.each_point/movedPoint':{x:99,y:88}};
  const automatic={'body:components.beams':{x:300,y:10},other:{x:150,y:0}};
  assert.deepEqual(bodyNodePositions(nodes,automatic,saved)['body:components.beams'],{x:500,y:-200});
  const dragging=movedBodyPositions({id:'body:components.beams',position:{x:0,y:80}});
  assert.deepEqual(bodyNodePositions(nodes,automatic,saved,dragging),{'body:components.beams':{x:0,y:80},other:{x:150,y:0}});
  assert.deepEqual(saved['body:components.beams'],{x:500,y:-200});
  assert.deepEqual(nodes[0].position,{x:10,y:20});
  assert.deepEqual(movedBodyPositions(null,[{id:'a',position:{x:1,y:2}},{id:'b',position:{x:3,y:4}}]),{a:{x:1,y:2},b:{x:3,y:4}});
  assert.deepEqual(bodyNodePositions(nodes,automatic,{'body:components.beams':{x:NaN,y:Infinity}})['body:components.beams'],automatic['body:components.beams']);
});

test('expanded parameter editors reserve measured heights without overlapping adjacent inputs',()=>{
  const nodes=[{id:'a',position:{x:0,y:0}},{id:'b',position:{x:0,y:280}},{id:'next',position:{x:320,y:0}}];
  const positions=layoutBodyInstances(nodes,{a:{width:250,height:600},b:{width:230,height:350},next:{width:230,height:200}});
  assert(positions.b.y>=positions.a.y+600+40);assert(positions.next.x>=positions.a.x+250+80);
  assert.equal(nodes[1].position.y,280);
});

const graph = {nodes:[
  {id:'body:collections.countInput',kind:'Module',scope:'collections',instance_symbol:'countInput',
    inputs:[{name:'value',type:'Integer'}],outputs:[{name:'value',type:'Integer'}],bindings:{value:'inputs.count'}},
  {id:'body:collections.indices',kind:'Module',scope:'collections',instance_symbol:'indices',
    inputs:[{name:'count',type:'Integer'}],outputs:[{name:'values',type:'List<Integer>'}],bindings:{count:'7'}},
  {id:'body:collections.series',kind:'Module',scope:'collections',instance_symbol:'series',
    inputs:[{name:'indices',type:'List<Integer>'},{name:'start',type:'Integer'}],outputs:[{name:'values',type:'List<Integer>'}],
    bindings:{indices:'[0,1,2]',start:'10',step:'-2'}},
  {id:'body:collections.valuesOutput',kind:'Module',scope:'collections',instance_symbol:'valuesOutput',
    inputs:[{name:'value',type:'List<Integer>'}],outputs:[{name:'value',type:'List<Integer>'}],bindings:{value:'[0]'}}
]};
test('a typed list wire edits the actual scoped MT module binding',()=> {
  const edit = moduleConnectionEdit(graph,{source:graph.nodes[1].id,sourceHandle:'out:values',target:graph.nodes[2].id,targetHandle:'in:indices'});
  assert.deepEqual(edit,{scope:'collections',symbol:'series',bindings:{indices:'collections.indices.values',start:'10',step:'-2'}});
  assert.equal(graph.nodes[2].bindings.indices,'[0,1,2]');
});
test('input library instances are actual source endpoints',()=> {
  assert.deepEqual(moduleConnectionEdit(graph,{source:graph.nodes[0].id,sourceHandle:'out:value',target:graph.nodes[1].id,targetHandle:'in:count'}),
    {scope:'collections',symbol:'indices',bindings:{count:'collections.countInput.value'}});
});
test('output library instances are actual target endpoints',()=> {
  assert.deepEqual(moduleConnectionEdit(graph,{source:graph.nodes[2].id,sourceHandle:'out:values',target:graph.nodes[3].id,targetHandle:'in:value'}),
    {scope:'collections',symbol:'valuesOutput',bindings:{value:'collections.series.values'}});
});
test('scalar/list mismatch and backward dependencies are rejected',()=> {
  for (const connection of [
    {source:graph.nodes[0].id,sourceHandle:'out:value',target:graph.nodes[2].id,targetHandle:'in:indices'},
    {source:graph.nodes[3].id,sourceHandle:'out:value',target:graph.nodes[2].id,targetHandle:'in:indices'}
  ]) assert.equal(moduleConnectionEdit(graph,connection),null);
});
test('synthetic interface nodes cannot act as MT component endpoints',()=> {
  const withSynthetic = {nodes:[{id:'body:@inputs',kind:'Interface',outputs:[{name:'count',type:'Integer'}],inputs:[]},...graph.nodes]};
  assert.equal(moduleConnectionEdit(withSynthetic,{source:'body:@inputs',sourceHandle:'out:count',target:graph.nodes[1].id,targetHandle:'in:count'}),null);
});

test('a static typed method binding is configured rather than connected as runtime data',()=> {
  const nodes=[{id:'method',kind:'Module',scope:'collections',instance_symbol:'choice',inputs:[],outputs:[{name:'value',type:'Method<Station,Profile>'}]},
    {id:'mapped',kind:'Module',scope:'collections',instance_symbol:'mapped',inputs:[{name:'method',type:'Method<Station,Profile>',static:true}],outputs:[{name:'results',type:'List<Profile>'}],bindings:{method:'configuration.method'}}];
  assert.equal(moduleConnectionEdit({nodes},{source:'method',sourceHandle:'out:value',target:'mapped',targetHandle:'in:method'}),null);
});

const repeatedGraph = {nodes:[
  {id:'input',kind:'Module',scope:'collections',instance_symbol:'itemsInput',inputs:[],outputs:[{name:'value',type:'List<Station>'}],bindings:{}},
  {id:'repeat',kind:'RepeatedModule',scope:'collections',instance_symbol:'sections',
    iteration:{sequence_type:'List<Station>',item_type:'Station',variable:'station'},
    inputs:[{name:'radius',type:'Length'}],outputs:[{name:'profile',type:'Profile'}],bindings:{radius:'station.radius'}},
  {id:'output',kind:'Module',scope:'collections',instance_symbol:'resultsOutput',
    inputs:[{name:'value',type:'List<Profile>'}],outputs:[{name:'value',type:'List<Profile>'}],bindings:{value:'collections.profiles'}}
]};
test('ordered sequence connection edits the MT repetition header, not an invented method input',()=> {
  assert.deepEqual(moduleConnectionEdit(repeatedGraph,{source:'input',sourceHandle:'out:value',target:'repeat',targetHandle:'iteration:sequence'}),
    {scope:'collections',symbol:'sections',bindings:{radius:'station.radius'},sequence:'collections.itemsInput.value'});
  assert.equal(repeatedGraph.nodes[1].inputs.some(p=>p.name==='items'),false);
});
test('an ordered list cannot bind directly to a scalar per-item radius',()=> {
  assert.equal(moduleConnectionEdit(repeatedGraph,{source:'input',sourceHandle:'out:value',target:'repeat',targetHandle:'in:radius'}),null);
});
test('per-item outputs cannot escape the repetition through implicit list gathering',()=> {
  assert.equal(moduleConnectionEdit(repeatedGraph,{source:'repeat',sourceHandle:'out:profile',target:'output',targetHandle:'in:value'}),null);
});

test('control-region navigation preserves independent nested bodies and source identity',()=>{
  const then={nodes:[],edges:[]},body={nodes:[{id:'if',regions:{then}}],edges:[]};
  const root={nodes:[{id:'loop',regions:{body}}],edges:[]};
  assert.equal(bodyRegionGraph(root,[{node:'loop',branch:'body'},{node:'if',branch:'then'}]),then);
  assert.equal(bodyRegionGraph(root),root);
  assert.equal(bodyRegionGraph(root,[{node:'removed',branch:'body'}]),root);
});

test('completed list outputs reconnect to actual modules through a source binding patch',()=>{
  const nodes=[{id:'loop',kind:'Loop',source_span:[10,50],outputs:[{name:'points',type:'List<Point>',expression:'geometry.points'}]},
    {id:'curve',kind:'Module',scope:'geometry',instance_symbol:'curve',source_node_id:'curve',source_span:[60,90],
      inputs:[{name:'points',type:'List<Point>'}],bindings:{points:'[]'}}];
  const graph={basis:'MT source control flow',nodes};
  const c={source:'loop',sourceHandle:'out:points',target:'curve',targetHandle:'in:points'};
  assert.deepEqual(moduleConnectionEdit(graph,c),{scope:'geometry',symbol:'curve',node_id:'curve',bindings:{points:'geometry.points'}});
  nodes[1].inputs[0].type='Point';assert.equal(moduleConnectionEdit(graph,c),null);
  nodes[1].inputs[0].type='List<Point>';nodes[1].source_span=[0,5];assert.equal(moduleConnectionEdit(graph,c),null);
});

test('dataflow allows forward source bindings but rejects real dependency cycles',()=>{
  const graph={basis:'MT source control flow',execution_mode:'Dataflow',nodes:[
    {id:'first',kind:'Module',scope:'collections',instance_symbol:'first',source_node_id:'first',source_span:[0,10],inputs:[{name:'left',type:'Integer'}],outputs:[{name:'value',type:'Integer',expression:'collections.first.value'}],bindings:{left:'1'}},
    {id:'later',kind:'Module',scope:'collections',instance_symbol:'later',source_node_id:'later',source_span:[20,30],inputs:[{name:'left',type:'Integer'}],outputs:[{name:'value',type:'Integer',expression:'collections.later.value'}],bindings:{left:'2'}}
  ],edges:[]};
  const connection={source:'later',sourceHandle:'out:value',target:'first',targetHandle:'in:left'};
  assert.equal(moduleConnectionEdit(graph,connection).bindings.left,'collections.later.value');
  graph.edges=[{source:'first',source_port:'value',target:'later',target_port:'left'}];
  assert.equal(moduleConnectionEdit(graph,connection),null);
});

test('unified algorithms allow a completed loop list to wire to an earlier component',()=>{
  const graph={basis:'MT source control flow',execution_mode:'Unified',nodes:[
    {id:'output',kind:'Module',scope:'components',instance_symbol:'output',source_node_id:'output',source_span:[0,10],inputs:[{name:'value',type:'List<Point>'}],outputs:[{name:'value',type:'List<Point>'}],bindings:{value:'[]'}},
    {id:'loop',kind:'Loop',source_span:[30,60],outputs:[{name:'points',type:'List<Point>',expression:'algorithm.points'}]}
  ],edges:[]};
  const connection={source:'loop',sourceHandle:'out:points',target:'output',targetHandle:'in:value'};
  assert.deepEqual(moduleConnectionEdit(graph,connection),{scope:'components',symbol:'output',node_id:'output',bindings:{value:'algorithm.points'}});
  graph.edges=[{source:'output',target:'loop',source_port:'value',target_port:'items'}];
  assert.equal(moduleConnectionEdit(graph,connection),null);
});

test('ordered algorithms allow forward wiring inside one local declarative group only',()=>{
  const graph={basis:'MT source control flow',execution_mode:'Ordered',nodes:[
    {id:'first',kind:'Module',scope:'algorithm',instance_symbol:'first',source_node_id:'first',declarative_group:100,source_span:[20,30],inputs:[{name:'left',type:'Integer'}],outputs:[{name:'value',type:'Integer',expression:'first.value'}],bindings:{left:'1'}},
    {id:'later',kind:'Module',scope:'algorithm',instance_symbol:'later',source_node_id:'later',declarative_group:100,source_span:[40,50],inputs:[{name:'left',type:'Integer'}],outputs:[{name:'value',type:'Integer',expression:'later.value'}],bindings:{left:'2'}}
  ],edges:[]};
  const c={source:'later',sourceHandle:'out:value',target:'first',targetHandle:'in:left'};
  assert.equal(moduleConnectionEdit(graph,c).bindings.left,'later.value');
  graph.edges=[{source:'first',source_port:'value',target:'later',target_port:'left'}];
  assert.equal(moduleConnectionEdit(graph,c),null);
  graph.edges=[];graph.nodes[1].declarative_group=200;
  assert.equal(moduleConnectionEdit(graph,c),null);
});

test('scripted formulas remain code and retain explicit dependency paths and edit targets',()=>{
  const graph={nodes:[{id:'input',kind:'LanguageInputs',inputs:[],outputs:[{name:'value',type:'Integer'}]},
    {id:'formula',kind:'Expression',expression:'inputs.count * 2',edit_target:{field:'binding',node_id:'method',port:'count'},inputs:[{name:'x',type:'Integer'}],outputs:[{name:'value',type:'Integer'}]},
    {id:'method',kind:'Module',inputs:[{name:'count',type:'Integer'}],outputs:[]}],edges:[
      {source:'input',source_port:'value',target:'formula',target_port:'x'},
      {source:'formula',source_port:'value',target:'method',target_port:'count'}]};
  const projected=modellingProjection(graph);
  assert.equal(projected.nodes.length,2);assert.equal(projected.nodes[1].inputs[0].inline_formula,'inputs.count * 2');
  assert.equal(projected.edges[0].scripted,true);
  assert.deepEqual(projected.edges[0].script_chain,['formula']);
  assert.equal(projected.implementations[0].edit_target.node_id,'method');
  assert.equal(graph.nodes.length,3);assert.equal(graph.nodes[2].inputs[0].inline_formula,undefined);
  graph.nodes[1].inputs[0].type='List<Integer>';assert.equal(modellingProjection(graph).nodes.length,2);
  assert.equal(readableFormula('inputs.runCount * 2'),'runCount × 2');
  assert.equal(visibleBinding('geometry.divided.points'),false);assert.equal(visibleBinding('[true,false]'),true);
});

test('only instantiated MT classes and input/output boundaries become boxes, including within scripted scopes',()=>{
  const body={nodes:[
    {id:'iteration-input',kind:'LanguageInputs',inputs:[],outputs:[]},
    {id:'point',kind:'Module',class_name:'Geometry.Points.PointXYZ',inputs:[],outputs:[]},
    {id:'append',kind:'Append',expression:'point.point',inputs:[],outputs:[]},
    {id:'iteration-output',kind:'LanguageOutputs',inputs:[],outputs:[]},
  ],edges:[]};
  const root={nodes:[
    {id:'input',kind:'LanguageInputs',inputs:[],outputs:[{name:'count',type:'Integer'}]},
    {id:'math',kind:'Module',class_name:'Collections.Math.MultiplyInteger',inputs:[],outputs:[]},
    {id:'loop',kind:'Loop',label:'For each item',expression:'range(inputs.count)',inputs:[{name:'count',type:'Integer'}],outputs:[{name:'points',type:'List<Point>'}],regions:{body}},
    {id:'if',kind:'Conditional',expression:'inputs.count > 0',inputs:[],outputs:[]},
    {id:'output',kind:'LanguageOutputs',inputs:[{name:'points',type:'List<Point>'}],outputs:[]},
  ],edges:[
    {source:'input',source_port:'count',target:'loop',target_port:'count'},
    {source:'loop',source_port:'points',target:'output',target_port:'points'},
  ]};
  const original=structuredClone(root),projected=modellingProjection(root);
  assert.deepEqual(projected.nodes.map(n=>n.id),['input','math','output']);
  assert.deepEqual(projected.edges.map(e=>[e.source,e.target,e.scripted]),[['input','output',true]]);
  assert.equal(projected.implementations.find(n=>n.id==='loop').regions.body,body);
  const child=bodyRegionGraph(root,[{node:'loop',branch:'body'}]);
  assert.deepEqual(modellingProjection(child).nodes.map(n=>n.id),['iteration-input','point','iteration-output']);
  assert.deepEqual(root,original);
});

test('overview wires group both direct and scripted dependencies without altering typed edges', () => {
  const geometry = {source:'section', source_port:'plane', target:'plate', target_port:'plane'};
  const formula = {source:'section', source_port:'chord', target:'plate', target_port:'width', scripted:true};
  const anotherTarget = {source:'section', source_port:'chord', target:'spar', target_port:'width'};
  const anotherSource = {source:'inputs', source_port:'radius', target:'spar', target_port:'radius'};
  const edges = [geometry, formula, anotherTarget, anotherSource];
  const original = structuredClone(edges);

  assert.deepEqual(modellingConnections(edges), [
    {source:'section', target:'plate', connections:[geometry, formula]},
    {source:'section', target:'spar', connections:[anotherTarget]},
    {source:'inputs', target:'spar', connections:[anotherSource]},
  ]);
  assert.deepEqual(edges, original);
});

test('named list expressions and constants do not become components or direct typed wires',()=>{
  const graph={nodes:[
    {id:'a',kind:'Module',inputs:[],outputs:[{name:'curve',type:'Curve'}]},
    {id:'b',kind:'Module',inputs:[],outputs:[{name:'curve',type:'Curve'}]},
    {id:'list',kind:'Expression',statement_kind:'let',label:'curves',expression:'[a.curve,b.curve]',inputs:[{name:'a',type:'Curve'},{name:'b',type:'Curve'}],outputs:[{name:'value',type:'List<Curve>'}]},
    {id:'constant',kind:'Expression',statement_kind:'let',label:'count',expression:'3',inputs:[],outputs:[{name:'value',type:'Integer'}]},
    {id:'output',kind:'LanguageOutputs',inputs:[{name:'curves',type:'List<Curve>'},{name:'count',type:'Integer'}],outputs:[]}
  ],edges:[
    {source:'a',source_port:'curve',target:'list',target_port:'a'},
    {source:'b',source_port:'curve',target:'list',target_port:'b'},
    {source:'list',source_port:'value',target:'output',target_port:'curves'},
    {source:'constant',source_port:'value',target:'output',target_port:'count'}
  ]};
  const projected=modellingProjection(graph);
  assert.deepEqual(projected.nodes.map(n=>n.id),['a','b','output']);
  assert.equal(projected.edges.length,2);assert.ok(projected.edges.every(e=>e.scripted));
  assert.equal(projected.nodes[2].inputs[1].inline_formula,'3');
  assert.equal(projected.implementations.length,2);
  assert.equal(graph.nodes[4].inputs[1].inline_formula,undefined);
  const chained={...graph,nodes:[...graph.nodes,{id:'alias',kind:'Expression',label:'alias',expression:'curves',inputs:[{name:'x',type:'List<Curve>'}],outputs:[{name:'value',type:'List<Curve>'}]}],edges:[
    ...graph.edges.filter(e=>e.source!=='list'),
    {source:'list',source_port:'value',target:'alias',target_port:'x'},
    {source:'alias',source_port:'value',target:'output',target_port:'curves'}]};
  assert.ok(modellingProjection(chained).edges.every(e=>e.script_chain.join(',')==='curves,alias'));
});

test('scripted checks stay inspectable without becoming undeclared modelling components',()=>{
  const graph={nodes:[
    {id:'inputs',kind:'LanguageInputs',inputs:[],outputs:[{name:'height',type:'Length'}]},
    {id:'check',kind:'Constraint',label:'Check',expression:'inputs.height > 0 m',source_span:[10,39],inputs:[{name:'height',type:'Length'}],outputs:[]},
    {id:'member',kind:'Module',class_name:'Geometry.Solids.Cylinder',inputs:[{name:'height',type:'Length'}],outputs:[]}
  ],edges:[{source:'inputs',source_port:'height',target:'check',target_port:'height'},
           {source:'inputs',source_port:'height',target:'member',target_port:'height'}]};
  const projected=modellingProjection(graph);
  assert.deepEqual(projected.nodes.map(n=>n.id),['inputs','member']);
  assert.equal(projected.edges.length,1);
  assert.equal(projected.implementations[0].expression,'inputs.height > 0 m');
  assert.deepEqual(projected.implementations[0].source_span,[10,39]);
  assert.equal(graph.nodes[1].kind,'Constraint');
});

test('declared components reconnect through expression bindings including previously defaulted ports',()=>{
  const graph={basis:'MT source control flow',execution_mode:'Dataflow',nodes:[
    {id:'source',kind:'Module',scope:'components',instance_symbol:'web',inputs:[],outputs:[{name:'results',type:'List<Point>',expression:'components.web.results'}]},
    {id:'target',kind:'Module',scope:'components',instance_symbol:'topBeam',source_node_id:'body:components.topBeam',inputs:[{name:'points',type:'List<Point>'}],outputs:[],bindings:{}}
  ],edges:[]};
  assert.deepEqual(moduleConnectionEdit(graph,{source:'source',sourceHandle:'out:results',target:'target',targetHandle:'in:points'}),
    {scope:'components',symbol:'topBeam',node_id:'body:components.topBeam',bindings:{points:'components.web.results'}});
  assert.equal(readableFormula('components.web.results'),'web.results');
  assert.equal(visibleBinding('upper.points'),false);
  assert.equal(visibleBinding('inputs.height * 2'),true);
  assert.equal(visibleBinding('true'),true);
  assert.equal(visibleBinding('2'),true);
});
