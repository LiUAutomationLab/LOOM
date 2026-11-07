import {bodyStoredPositions} from './mtInstanceGraph.js';

const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export function rememberBodyDiagram(current,change) {
  let next=current;
  const assign=(key,value)=>{if(!equal(current[key],value)){if(next===current)next={...current};next[key]=value;}};
  for(const key of ['implementation','regionPath'])if(key in change)assign(key,change[key]);
  if(change.layoutScope){
    const previous=current.layouts?.[change.layoutScope]||{};let layout=previous;
    for(const key of ['positions','expandedPorts','implementation'])if(key in change&&!equal(previous[key],change[key]))layout={...layout,[key]:change[key]};
    if(change.expandedPort && previous.expandedPorts?.[change.expandedPort.id]!==change.expandedPort.open)
      layout={...layout,expandedPorts:{...previous.expandedPorts,[change.expandedPort.id]:change.expandedPort.open}};
    if(change.viewport&&change.surface&&!equal(previous.viewports?.[change.surface],change.viewport))
      layout={...layout,viewports:{...previous.viewports,[change.surface]:change.viewport}};
    if(layout!==previous)assign('layouts',{...current.layouts,[change.layoutScope]:layout});
  }
  return next;
}

// Only world coordinates go into MT. Zoom/pan and collapsed ports stay view state.
export function bodyDiagramPositions(state) {
  return Object.assign({},...Object.values(state.layouts||{}).map(layout=>bodyStoredPositions(layout.positions||{},layout.implementation)));
}
