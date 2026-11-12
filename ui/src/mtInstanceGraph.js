import { valueTypesMatch } from './componentPorts.js';

export function bodyNodePositions(nodes,automatic={},saved={},dragging={},previous={}) {
  const valid=p=>Number.isFinite(p?.x) && Number.isFinite(p?.y);
  return Object.fromEntries(nodes.map(node=>[node.id,
    [dragging[node.id],saved[node.id],previous[node.id],automatic[node.id],node.position].find(valid) || {x:0,y:0}]));
}

export function bodyViewPositions(positions,implementation=false) {
  const prefix='implementation:';
  return Object.fromEntries(Object.entries(positions).filter(([id])=>id.startsWith(prefix)===implementation)
    .map(([id,position])=>[implementation?id.slice(prefix.length):id,position]));
}

export function bodyStoredPositions(positions,implementation=false) {
  return Object.fromEntries(Object.entries(positions).map(([id,position])=>[implementation?'implementation:'+id:id,position]));
}

// Implementation formulas may represent a module binding rather than a separate
// source declaration. Delete that binding, never the enclosing module by accident.
export function bodyGraphDeletion(graph,selection) {
  const node_ids=new Set(),connections=new Map();
  const disconnect=(target,port)=>connections.set(JSON.stringify([target,port]),{target,target_port:port});
  for(const selected of selection.nodes) {
    const node=graph.nodes.find(row=>row.id===selected.id);
    if(!node || node.boundary_kind || ['LanguageInputs','LanguageOutputs'].includes(node.kind))continue;
    if(node.edit_target?.field==='binding')disconnect(node.edit_target.node_id,node.edit_target.port);
    else if(node.source_span)node_ids.add(node.source_node_id || node.edit_target?.node_id || node.id);
  }
  for(const selected of selection.edges)for(const edge of selected.data?.connections || []) {
    const target=graph.nodes.find(node=>node.id===edge.target);
    if(target?.edit_target?.field==='binding')disconnect(target.edit_target.node_id,target.edit_target.port);
    else disconnect(edge.target,edge.target_port);
  }
  return {node_ids:[...node_ids],connections:[...connections.values()]};
}

export function movedBodyPositions(node,draggedNodes) {
  return Object.fromEntries((draggedNodes?.length?draggedNodes:[node])
    .filter(n=>n && Number.isFinite(n.position?.x) && Number.isFinite(n.position?.y))
    .map(n=>[n.id,{x:n.position.x,y:n.position.y}]));
}

export function bodyProducerForGeometry(graph,geometry) {
  const identity=geometry?.provenance?.geometry_id || geometry?.geometry_id;
  if(!identity)return null;
  return graph.nodes.filter(n=>n.kind==='Module').flatMap(node=>(node.runtime_calls || [])
    .filter(call=>identity===call.instance_path || identity.startsWith(call.instance_path+'.'))
    .map(call=>({node,length:call.instance_path.length})))
    .sort((a,b)=>b.length-a.length)[0]?.node.id || null;
}

// Reserve the actual editor/node height. Layout is derived and never changes MT.
export function layoutBodyInstances(nodes,measurements={},compact=false) {
  const columns=new Map(),positions={};
  nodes.forEach(node=>{const key=node.position.x;if(!columns.has(key))columns.set(key,[]);columns.get(key).push(node);});
  let x=0;
  [...columns.keys()].sort((a,b)=>a-b).forEach(key=>{
    const column=columns.get(key).sort((a,b)=>a.position.y-b.position.y);let y=0,width=compact?155:230;
    column.forEach(node=>{
      const size=measurements[node.id] || {width:compact?155:230,height:compact?64:node.parameter_control?.editor==='number'?460:300};
      positions[node.id]={x,y};y+=size.height+(compact?30:45);width=Math.max(width,size.width);
    });
    x+=width+(compact?45:90);
  });
  return positions;
}

// The graph is a source projection. A connection produces an MT binding edit.
export function moduleConnectionEdit(graph, connection) {
  const source = graph.nodes.find(n => n.id === connection.source);
  const target = graph.nodes.find(n => n.id === connection.target);
  const from = source?.outputs.find(p => 'out:' + p.name === connection.sourceHandle);
  const to = target?.inputs.find(p => 'in:' + p.name === connection.targetHandle);
  if (target?.boundary_kind==='class_outputs' && from?.expression && to && valueTypesMatch(from.type,to.type)) {
    return {output_port:to.name,expression:from.expression};
  }
  if (graph.basis==='MT source control flow') {
    if (target?.kind!=='Module' || !from?.expression || !to || to.static || !valueTypesMatch(from.type,to.type)) return null;
    if (['Dataflow','Unified'].includes(graph.execution_mode) || source.declarative_group!=null && source.declarative_group===target.declarative_group) {
      const dependencies=(graph.edges || []).filter(e=>!(e.target===target.id && e.target_port===to.name));
      const reaches=(node,seen=new Set())=>{
        if(node===source.id)return true;if(seen.has(node))return false;seen.add(node);
        return dependencies.some(e=>e.source===node && reaches(e.target,seen));
      };
      if(reaches(target.id))return null;
    } else if (source.source_span && target.source_span && source.source_span[0]>=target.source_span[0]) return null;
    return {scope:target.scope,symbol:target.instance_symbol,node_id:target.source_node_id,
      bindings:{...target.bindings,[to.name]:from.expression}};
  }
  if (to?.static) return null;
  const iteration = target?.kind === 'RepeatedModule' && connection.targetHandle === 'iteration:sequence';
  if (source?.kind !== 'Module' || !['Module','RepeatedModule'].includes(target?.kind) || !from ||
      !(iteration ? valueTypesMatch(from.type,target.iteration.sequence_type) : to && valueTypesMatch(from.type,to.type))) return null;
  if (graph.nodes.indexOf(source) >= graph.nodes.indexOf(target)) return null;
  const expression = source.kind === 'Module' ? `${source.scope}.${source.instance_symbol}.${from.name}` : null;
  return expression ? {scope:target.scope, symbol:target.instance_symbol,
    bindings:iteration ? {...target.bindings} : {...target.bindings, [to.name]:expression},
    ...(iteration ? {sequence:expression} : {})} : null;
}

export function bodyRegionGraph(root,path=[]) {
  return path.reduce((graph,step)=>graph.nodes.find(n=>n.id===step.node)?.regions?.[step.branch] || graph,root);
}

export function readableFormula(expression='') {
  return expression.replace(/\b(?:inputs|geometry|geometryObjects|collections|components|expressions|algorithm)\./g,'').replace(/\s\*\s/g,' × ');
}

export function visibleBinding(expression='') {
  if (['true','false'].includes(expression.trim())) return true;
  return !/^(?:(?:inputs|configuration|geometry|geometryObjects|collections|components|expressions|algorithm)\.)?[A-Za-z_]\w*(?:\.\w+)?$/.test(expression);
}

// Both canvas views show MT instances and I/O boundaries. Language statements
// remain inspectable code, with scripted dependencies distinguished from wires.
export function modellingProjection(graph) {
  const nodes=graph.nodes.map(n=>({...n,inputs:n.inputs.map(p=>({...p}))}));
  const instanceKinds=new Set(['Module','RepeatedModule','LanguageInputs','LanguageOutputs','Extends','Redeclare']);
  const scripts=new Map(nodes.filter(n=>!instanceKinds.has(n.kind)).map(n=>[n.id,n]));
  const visible=nodes.filter(n=>!scripts.has(n.id));
  const incoming=id=>graph.edges.filter(e=>e.target===id);
  const trace=(edge,seen=new Set())=>{
    const script=scripts.get(edge.source);
    if(!script)return [{...edge}];
    if(seen.has(script.id))return [];
    const visited=new Set([...seen,script.id]);
    return incoming(script.id).flatMap(upstream=>trace(upstream,visited).map(origin=>({...origin,
      target:edge.target,target_port:edge.target_port,target_role:edge.target_role,
      scripted:true,script_chain:[...(origin.script_chain || []),script.label || script.symbol || script.id]})));
  };
  const edges=[],seen=new Set();
  for(const edge of graph.edges) {
    if(scripts.has(edge.target))continue;
    const script=scripts.get(edge.source);
    if(script) {
      const port=visible.find(n=>n.id===edge.target)?.inputs.find(p=>p.name===edge.target_port);
      if(port)Object.assign(port,{inline_formula:script.expression,script_source_id:script.id});
    }
    for(const projected of trace(edge)) {
      const key=JSON.stringify(projected);
      if(!seen.has(key)){seen.add(key);edges.push(projected);}
    }
  }
  const implementations=new Map((graph.implementations || []).map(row=>[row.id,row]));
  for(const script of scripts.values())implementations.set(script.id,{...script,symbol:script.label || script.symbol || script.id});
  return {...graph,nodes:visible,edges,implementations:[...implementations.values()]};
}

export function modellingConnections(edges) {
  const pairs = new Map();
  for (const edge of edges) {
    const key = JSON.stringify([edge.source, edge.target]);
    if (!pairs.has(key)) pairs.set(key, {source: edge.source, target: edge.target, connections: []});
    pairs.get(key).connections.push(edge);
  }
  return [...pairs.values()];
}

// Merge repeated script paths only when their actual port endpoints match.
// Retain every path for inspection without inventing dependency ports.
export function implementationConnections(edges) {
  const result=[],scripted=new Map();
  for(const edge of edges) {
    if(edge.scripted) {
      const key=JSON.stringify([edge.source,edge.source_port,edge.target,edge.target_port,edge.target_role || '']);
      if(!scripted.has(key)) {
        const group={id:'body-script:'+key,source:edge.source,target:edge.target,
          source_port:edge.source_port,target_port:edge.target_port,target_role:edge.target_role,scripted:true,connections:[]};
        scripted.set(key,group);result.push(group);
      }
      scripted.get(key).connections.push(edge);
    } else {
      result.push({id:'body-port:'+JSON.stringify([edge.source,edge.source_port,edge.target,edge.target_port,edge.target_role || '']),
        source:edge.source,target:edge.target,source_port:edge.source_port,target_port:edge.target_port,
        target_role:edge.target_role,scripted:false,connections:[edge]});
    }
  }
  return result;
}

export function connectionBindings(connections,nodes) {
  const bindings=new Map(),lookup=new Map(nodes.map(node=>[node.id,node]));
  for(const edge of connections) {
    const key=JSON.stringify([edge.target,edge.target_port]),target=lookup.get(edge.target),source=lookup.get(edge.source);
    if(!bindings.has(key))bindings.set(key,{target:edge.target,port:edge.target_port,
      label:(target?.label || edge.target)+'.'+edge.target_port,
      expression:target?.bindings?.[edge.target_port] || target?.inputs?.find(port=>port.name===edge.target_port)?.source_ref || target?.inputs?.find(port=>port.name===edge.target_port)?.inline_formula || '',
      sources:[],scripts:[]});
    const binding=bindings.get(key),origin=(source?.label || edge.source)+'.'+edge.source_port;
    if(!binding.sources.includes(origin))binding.sources.push(origin);
    if(edge.script_chain?.length) {
      const chain=edge.script_chain.join(' → ');
      if(!binding.scripts.includes(chain))binding.scripts.push(chain);
    }
  }
  return [...bindings.values()];
}

export function connectionIsMuted(edge,selection) {
  if(selection.edges.length)return !selection.edges.some(selected=>selected.id===edge.id);
  if(selection.nodes.length)return !selection.nodes.some(node=>node.id===edge.source || node.id===edge.target);
  return false;
}
