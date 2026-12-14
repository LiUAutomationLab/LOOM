import './testPortRules.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { layeredLayout } from './src/graphLayout.js';
import { wireTypesFit, bodyRegionGraph, modellingProjection, readableFormula, visibleBinding, bodyNodePositions, movedBodyPositions } from './src/mtInstanceGraph.js';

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
  const positions=layeredLayout(nodes,[{source:'a',target:'next'},{source:'b',target:'next'}],{a:{width:250,height:600},b:{width:230,height:350},next:{width:230,height:200}});
  const apart=(p,q,P,Q)=>p.x+P.width<=q.x||q.x+Q.width<=p.x||p.y+P.height<=q.y||q.y+Q.height<=p.y;
  assert(apart(positions.a,positions.b,{width:250,height:600},{width:230,height:350}),'measured cards do not overlap');
  assert(positions.next.x>=Math.max(positions.a.x+250,positions.b.x+230)+80,'the dependent column starts after the widest card');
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


const repeatedGraph = {nodes:[
  {id:'input',kind:'Module',scope:'collections',instance_symbol:'itemsInput',inputs:[],outputs:[{name:'value',type:'List<Station>'}],bindings:{}},
  {id:'repeat',kind:'RepeatedModule',scope:'collections',instance_symbol:'sections',
    iteration:{sequence_type:'List<Station>',item_type:'Station',variable:'station'},
    inputs:[{name:'radius',type:'Length'}],outputs:[{name:'profile',type:'Profile'}],bindings:{radius:'station.radius'}},
  {id:'output',kind:'Module',scope:'collections',instance_symbol:'resultsOutput',
    inputs:[{name:'value',type:'List<Profile>'}],outputs:[{name:'value',type:'List<Profile>'}],bindings:{value:'collections.profiles'}}
]};

test('control-region navigation preserves independent nested bodies and source identity',()=>{
  const then={nodes:[],edges:[]},body={nodes:[{id:'if',regions:{then}}],edges:[]};
  const root={nodes:[{id:'loop',regions:{body}}],edges:[]};
  assert.equal(bodyRegionGraph(root,[{node:'loop',branch:'body'},{node:'if',branch:'then'}]),then);
  assert.equal(bodyRegionGraph(root),root);
  assert.equal(bodyRegionGraph(root,[{node:'removed',branch:'body'}]),root);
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
  assert.equal(wireTypesFit(graph,{source:'source',sourceHandle:'out:results',target:'target',targetHandle:'in:points'}),true);
  assert.equal(readableFormula('components.web.results'),'web.results');
  assert.equal(visibleBinding('upper.points'),false);
  assert.equal(visibleBinding('inputs.height * 2'),true);
  assert.equal(visibleBinding('true'),true);
  assert.equal(visibleBinding('2'),true);
});
