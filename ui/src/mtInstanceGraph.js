import { valueTypesMatch } from './portRules.js';

export function bodyNodePositions(nodes,automatic={},saved={},dragging={}) {
  const valid=p=>Number.isFinite(p?.x) && Number.isFinite(p?.y);
  return Object.fromEntries(nodes.map(node=>[node.id,
    [dragging[node.id],saved[node.id],automatic[node.id],node.position].find(valid) || {x:0,y:0}]));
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

// The graph is a source projection; whether a wire is allowed is decided by the server (mt_graph_connect.check_connection),
// which answers with the MT binding edit or a reason. This only checks the socket types, so a drag can light up the sockets that fit.
export function wireTypesFit(graph, connection) {
  const source = graph.nodes.find(n => n.id === connection.source), target = graph.nodes.find(n => n.id === connection.target);
  if (!source || !target || source === target) return false;
  const from = source.outputs?.find(p => 'out:' + p.name === connection.sourceHandle);
  if (!from) return false;
  if (connection.targetHandle === 'iteration:sequence') return Boolean(target.iteration) && valueTypesMatch(from.type, target.iteration.sequence_type);
  const to = target.inputs?.find(p => 'in:' + p.name === connection.targetHandle);
  return Boolean(to) && !to.static && valueTypesMatch(from.type, to.type);
}

export function bodyRegionGraph(root,path=[]) {
  return path.reduce((graph,step)=>graph.nodes.find(n=>n.id===step.node)?.regions?.[step.branch] || graph,root);
}

export function readableFormula(expression='') {
  return expression.replace(/\b(?:inputs|geometry|geometryObjects|collections|components|expressions|algorithm|steps|parameters|configuration)\./g,'').replace(/\s\*\s/g,' × ');
}

export function visibleBinding(expression='') {
  if (['true','false'].includes(expression.trim())) return true;
  return !/^(?:(?:inputs|parameters|configuration|steps|geometry|geometryObjects|collections|components|expressions|algorithm)\.)?[A-Za-z_]\w*(?:\.\w+)?$/.test(expression);
}

// Expressions are source statements, not component instances. Keep their code
// inspectable and distinguish dependency paths through code from direct wires.
export function modellingProjection(graph) {
  const nodes=graph.nodes.map(n=>({...n,inputs:n.inputs.map(p=>({...p}))}));
  const scripts=new Map(nodes.filter(n=>['Expression','Constraint'].includes(n.kind)).map(n=>[n.id,n]));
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
