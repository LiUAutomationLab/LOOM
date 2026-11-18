import assert from 'node:assert/strict';
import {test} from 'node:test';
import {preparePopoutStyles} from './src/popoutStyles.js';
import {rememberBodyDiagram,bodyDiagramPositions} from './src/bodyDiagramState.js';
import {bodyNodePositions,layoutBodyInstances} from './src/mtInstanceGraph.js';

test('loaded application CSS is copied without waiting for a cloned link request',async()=>{
  const appended=[],frames=[];
  const source={querySelectorAll:()=>[{tagName:'LINK',sheet:{cssRules:[{cssText:'.mt-chat { display: grid; }'}]},
    cloneNode(){throw new Error('Loaded CSS must not be fetched again');}}]};
  const destination={createElement:()=>({}),head:{appendChild:style=>appended.push(style)}};
  const ready=preparePopoutStyles(source,destination,{closed:false,requestAnimationFrame:callback=>frames.push(callback)});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(appended[0].textContent,'.mt-chat { display: grid; }');
  frames.shift()();frames.shift()();await ready;
});

test('popout graph mounting waits for destination CSS and its layout frames',async()=>{
  const events=new Map(),frames=[],appended=[];
  const link={tagName:'LINK',href:'http://localhost/assets/app.css',cloneNode:()=>({
    addEventListener:(name,callback)=>events.set(name,callback)
  })};
  const style={tagName:'STYLE',cloneNode:()=>({inline:true})};
  const source={querySelectorAll:()=>[link,style]};
  const destination={head:{appendChild:copy=>appended.push(copy)}};
  const popup={closed:false,requestAnimationFrame:callback=>frames.push(callback)};
  let mounted=false;
  const ready=preparePopoutStyles(source,destination,popup).then(()=>{mounted=true;});
  assert.equal(appended.length,2);assert.equal(appended[0].href,link.href);
  assert.equal(mounted,false);assert.equal(frames.length,0);
  events.get('load')();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(mounted,false);assert.equal(frames.length,1);
  frames.shift()();assert.equal(mounted,false);
  frames.shift()();await ready;assert.equal(mounted,true);
});

test('a failed stylesheet does not mount a graph with unstyled node measurements',async()=>{
  let reject;
  const source={querySelectorAll:()=>[{tagName:'LINK',href:'broken.css',cloneNode:()=>({addEventListener:(name,callback)=>{if(name==='error')reject=callback;}})}]};
  const ready=preparePopoutStyles(source,{head:{appendChild(){}}},{closed:false,requestAnimationFrame(){throw new Error('Must not fit an unstyled graph');}});
  reject();await assert.rejects(ready,/stylesheet/);
});

test('docking keeps world coordinates while window viewports remain independent',()=>{
  const nodes=['inputs','wing','stations','ribs','outputs'].map((id,i)=>({id,position:{x:i*340,y:0}}));
  const positions=layoutBodyInstances(nodes,Object.fromEntries(nodes.map(n=>[n.id,{width:155,height:66}])),true);
  let state=rememberBodyDiagram({layouts:{}},{layoutScope:'model:modelling',implementation:false,positions});
  state=rememberBodyDiagram(state,{layoutScope:'model:modelling',surface:'docked',viewport:{x:80,y:150,zoom:1.5}});
  state=rememberBodyDiagram(state,{layoutScope:'model:modelling',surface:'detached',viewport:{x:35,y:180,zoom:.95}});
  const remembered=state.layouts['model:modelling'];
  // Simulate the old CSS race: 1100px-wide unstyled blocks were measured.
  const bad=layoutBodyInstances(nodes,Object.fromEntries(nodes.map(n=>[n.id,{width:1100,height:100}])),true);
  assert(bad.outputs.x>4000);
  assert.deepEqual(bodyNodePositions(nodes,bad,{}, {},remembered.positions),positions);
  assert.equal(remembered.positions.outputs.x,800);
  assert.equal(remembered.viewports.docked.zoom,1.5);
  assert.equal(remembered.viewports.detached.zoom,.95);
  assert.equal(rememberBodyDiagram(state,{layoutScope:'model:modelling',positions}),state);
});

test('implementation, script region and expanded ports survive remount without leaking into MT annotations',()=>{
  let state=rememberBodyDiagram({layouts:{}},{implementation:true,regionPath:[{node:'each_rib',branch:'body'}]});
  state=rememberBodyDiagram(state,{layoutScope:'model:implementation',implementation:true,positions:{rib:{x:320,y:80}}});
  state=rememberBodyDiagram(state,{layoutScope:'model:implementation',expandedPort:{id:'rib',open:true}});
  state=rememberBodyDiagram(state,{layoutScope:'model:modelling',implementation:false,positions:{wing:{x:200,y:0}}});
  assert.deepEqual(state.regionPath,[{node:'each_rib',branch:'body'}]);
  assert.equal(state.layouts['model:implementation'].expandedPorts.rib,true);
  assert.deepEqual(bodyDiagramPositions(state),{'implementation:rib':{x:320,y:80},wing:{x:200,y:0}});
});
