// Geometry metadata is authored in MT. Filtering changes display, never modelling.
const visible = row => (row?.visibility ?? row?.provenance?.visibility) !== false;
export function previewOutputKey(row) {
  const p=row?.provenance;
  return p?.producer_method_instance_id && p.output_port ? `${p.producer_method_instance_id}:${p.output_port}` : null;
}

export function previewOutputGroups(wire={}) {
  const groups=new Map();
  for(const kind of ['points','edges','curves','meshes']) for(const row of wire[kind] || []) {
    const key=previewOutputKey(row);if(!key)continue;
    if(!groups.has(key))groups.set(key,{key,instanceId:row.provenance.producer_method_instance_id,port:row.provenance.output_port,ids:new Set(),visible:false,authoredColors:new Set()});
    groups.get(key).ids.add(row.id);
    groups.get(key).visible ||= visible(row);
    if(row.color)groups.get(key).authoredColors.add(row.color);
  }
  const instances=new Set([...groups.values()].map(g=>g.instanceId));
  const palette=['#2878b5','#d55e00','#009e73','#cc79a7','#8c6bb1','#a6761d','#17a2b8','#e69f00','#587b20','#d64c65','#5969a8','#427c70'];
  const colors=new Map([...groups.values()].sort((a,b)=>a.port.localeCompare(b.port)||a.key.localeCompare(b.key)).map((g,i)=>[g.key,palette[i%palette.length]]));
  return [...groups.values()].map(({authoredColors,...g})=>({...g,count:g.ids.size,color:authoredColors.size===1?[...authoredColors][0]:colors.get(g.key),label:instances.size>1?`${g.instanceId}.${g.port}`:g.port}));
}

export function filterPreviewOutputs(renderData,wire={},hidden=new Set(),isolated=null) {
  const hiddenIds=new Set(previewOutputGroups(wire).filter(g=>hidden.has(g.key)).flatMap(g=>[...g.ids]));
  for(const kind of ['points','edges','curves','meshes']) for(const row of wire[kind] || [])if(!visible(row))hiddenIds.add(row.id);
  if(isolated)for(const kind of ['points','edges','curves','meshes'])for(const row of wire[kind]||[])if(previewOutputKey(row)!==isolated)hiddenIds.add(row.id);
  return {...renderData,points:new Map([...renderData.points].filter(([id])=>!hiddenIds.has(id))),
    // Segment coordinates have already been resolved. Hiding a point's output
    // must not remove another output's connected line (e.g. frame rails).
    segments:renderData.segments.filter(row=>!hiddenIds.has(row.id)),
    meshes:(renderData.meshes || []).filter(row=>!hiddenIds.has(row.id))};
}

export function sourcePreviewPayload({sourcePath,source,parameterValues,geometry,recipe}) {
  // MT is sufficient for source-backed previews. Do not post native meshes or
  // duplicate derived traces back to the server when changing a parameter.
  return {source_path:sourcePath,source,parameter_values:parameterValues,
    ...(!source?.trim() ? {...(geometry?{geometry}:{}),...(recipe?{recipe}:{})} : {})};
}

export function acceptedSourcePreview({workspace,sourcePath,source,geometry,recipe}) {
  // Reuse only the exact accepted draft, never geometry from another source,
  // an uncompiled edit, or a separately edited legacy recipe/parameter set.
  if(!workspace || workspace.entry?.source_path!==sourcePath || workspace.source!==source ||
      workspace.geometry!==geometry || workspace.recipe!==recipe)return null;
  const wireframe=workspace.wireframe || geometry?.wireframe;
  return wireframe?{wireframe,warnings:workspace.warnings || [],basis:'MT source'}:null;
}

export function projectSourcePayload({sourcePath,source,geometry,recipe,nodePositions}) {
  const {wireframe,...authoredGeometry}=geometry || {};
  return {source_path:sourcePath,source,geometry:authoredGeometry,recipe,
    ...(nodePositions!==undefined?{node_positions:nodePositions}:{})};
}
