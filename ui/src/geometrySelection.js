export function retainGeneratedSelection(identifiers, rendered) {
  const available = new Set(rendered);
  return identifiers.filter(id => !/\[\d+\]/.test(id) || available.has(id));
}

function resultKey(row) {
  const p=row?.provenance;
  if(!p?.producer_method_instance_id || !p.output_port)return null;
  const address=Array.isArray(p.collection_path)?['collection',p.collection_path]
    :p.source_item_type==='List<Integer>' && Array.isArray(p.source_item) && p.source_item.length<=16
      && p.source_item.every(Number.isInteger)?['item',p.source_item]
    :p.source_item_type==='Station' && Number.isInteger(p.source_item?.index)?['station',p.source_item.index]:null;
  return address?JSON.stringify([p.producer_method_instance_id,p.output_port,p.element_type,address]):null;
}

export function reconcileGeneratedSelection(identifiers,previous,next,rendered) {
  const rows=wire=>new Map(['points','edges','curves','meshes'].flatMap(kind=>wire?.[kind] || []).map(row=>[row.id,row]));
  const before=rows(previous),after=rows(next),available=new Set(rendered),byKey=new Map();
  for(const row of after.values()){
    const key=resultKey(row);if(!key)continue;
    if(!byKey.has(key))byKey.set(key,[]);byKey.get(key).push(row.id);
  }
  return identifiers.flatMap(id=>{
    const key=resultKey(before.get(id));
    if(key){
      const candidates=byKey.get(key) || [];
      const found=candidates.length===1?candidates[0]:resultKey(after.get(id))===key?id:null;
      return found && available.has(found)?[found]:[];
    }
    return before.has(id)?available.has(id)?[id]:[]:retainGeneratedSelection([id],rendered);
  });
}

export function geometrySelection(geometry, recipe, catalog) {
  const objects = new Map((recipe?.objects || geometry?.geometry_objects || []).map((row) => [row.id, row]));
  const methods = new Map((recipe?.methods || []).map((row) => [row.id, row]));
  const definitions = new Map((catalog?.methods || []).map((row) => [row.id, row]));
  const parameters = new Set((geometry?.parameters || []).map((row) => row.id));
  const facts = new Map((geometry?.geometry_objects || []).map((row) => [row.id, row]));
  const frames = new Map((geometry?.coordinate_frames || []).map((row) => [row.id, row]));
  const composites = new Map((recipe?.composites || []).map((row) => [row.output_object_id, row]));
  const compositeMethods = new Map((recipe?.composites || []).map((row) => [row.method_instance_id, row]));
  const assemblyMembers = new Map();
  (geometry?.geometry_relations || []).filter(row => row.predicate === 'OrderedMember').forEach(row => {
    if (!assemblyMembers.has(row.subject_id)) assemblyMembers.set(row.subject_id, []);
    assemblyMembers.get(row.subject_id).push(row.object_id);
  });
  const memberOwners = new Map();
  [...composites.values()].sort((a, b) => a.member_object_ids.length - b.member_object_ids.length).forEach((group) => {
    group.member_object_ids.forEach((id) => { if (!memberOwners.has(id)) memberOwners.set(id, group); });
  });
  const members = (id, seen = new Set()) => {
    if (seen.has(id)) return [];
    seen.add(id);
    return [id, ...(composites.get(id)?.member_object_ids || assemblyMembers.get(id) || []).flatMap((member) => members(member, seen))];
  };
  const references = (values) => String(JSON.stringify(values) || '').match(/\b[A-Za-z_]\w*\b/g)?.filter((id) => parameters.has(id)) || [];
  const dependencies = (objectId, seen = new Set()) => {
    if (seen.has(objectId)) return [];
    seen.add(objectId);
    const method = methods.get(objects.get(objectId)?.producer_method_instance_id);
    const fact = facts.get(objectId), factParameters = references(fact?.coordinate_expressions);
    let frame = frames.get(fact?.definition?.local_frame_id || fact?.frame_id);
    const visitedFrames = new Set();
    while (frame && !visitedFrames.has(frame.id)) {
      visitedFrames.add(frame.id); factParameters.push(...references(frame.transform_to_parent));
      frame = frames.get(frame.parent_frame_id);
    }
    if (!method) return [...new Set(factParameters)];
    const instances = [method, methods.get(method.composite_parent)].filter(Boolean);
    const result = [...factParameters, ...instances.flatMap((instance) => {
      const expressions = Object.values(instance.values || {}).flatMap((value) => String(value).match(/\b[A-Za-z_]\w*\b/g) || []);
      const bindings = (recipe.value_bindings || []).filter((row) => row.method_instance_id === instance.id)
        .flatMap((row) => row.parameter_ids || [row.parameter_id]);
      return [...expressions.filter((id) => parameters.has(id)), ...bindings];
    })];
    Object.values(method.inputs || {}).flat().forEach((id) => result.push(...dependencies(id, seen)));
    Object.values(method.value_port_bindings || {}).forEach(endpoint=>{
      const source=methods.get(endpoint.instance_id);
      if(source)result.push(...dependencies(source.output_object_id,seen));
    });
    if(method.composite_parent){const parent=methods.get(method.composite_parent);if(parent)result.push(...dependencies(parent.output_object_id,seen));}
    return [...new Set(result)].filter((id) => parameters.has(id));
  };
  const generated = [...(geometry?.wireframe?.points || []),...(geometry?.wireframe?.edges || []),...(geometry?.wireframe?.curves || []),...(geometry?.wireframe?.meshes || [])];
  generated.filter(row => row.provenance?.generated_index !== undefined).forEach(row => {
    objects.set(row.id, { id: row.id, type: row.provenance.element_type || 'Profile', label: row.label || objects.get(row.id)?.label, ...row.provenance,
      producer_method_instance_id: row.provenance.producer_method_instance_id });
  });
  // Output items made by one instance of the project's own class (User Library/<project>/library/*.mt) hover as one thing:
  // the iPhone's screen face is twelve coloured pieces but one screen. Items from Standard Library operations still hover alone.
  const unitOf = new Map(), units = new Map();
  generated.forEach(row => {
    const chain = row.mt_call_chain || [], outer = chain[chain.length - 2];
    if (row.provenance?.generated_index === undefined || !outer?.instance_path || !/^User Library\/[^/]+\/(library|Parts|Assemblies|SubAssemblies)\//i.test(outer.source_path || '')) return;
    unitOf.set(row.id, outer.instance_path);
    units.set(outer.instance_path, [...(units.get(outer.instance_path) || []), row.id]);
  });
  const unitMembers = id => { const members = units.get(unitOf.get(id)); return members && members.length > 1 ? members : [id]; };
  return Object.fromEntries([...objects.values()].map((object) => {
    const instance = methods.get(object.producer_method_instance_id), method = definitions.get(instance?.method_id);
    const group = composites.get(object.id) || compositeMethods.get(instance?.composite_parent) || memberOwners.get(object.id);
    const parentInstance = methods.get(group?.method_instance_id);
    const multiOutput = definitions.get(parentInstance?.method_id)?.method_signature?.output?.internal;
    const publicPort = multiOutput ? Object.entries(group.exposed_ports || {}).find(([, id]) => id === object.id)?.[0] : null;
    const generated = object.generated_index !== undefined;
    const hoverInstanceId = generated || publicPort ? object.id : group?.output_object_id || object.id;
    const className = method?.source_path?.replace(/\.mt$/, '').split('/').map((part) => part.replace(/^\d+/, '')).join('.') || instance?.method_id || '';
    return [object.id, { ...object, symbol: facts.get(object.id)?.definition?.mt_symbol || object.id,
      method: className, methodInstanceId: publicPort ? parentInstance.id : instance?.id, outputPort: generated ? object.output_port : publicPort || null, generatedIndex: object.generated_index, station: object.source_item || object.station,
      parameterIds: dependencies(object.id), configurationDependencies:object.configuration_dependencies,
      parameterOrigin:object.parameter_origin,
      authoredAt:object.authored_at,sourcePoints:object.source_points,callChain:object.mt_call_chain,collectionPath:object.collection_path,
      hoverInstanceId, hoverObjectIds: generated ? unitMembers(object.id) : [...members(hoverInstanceId), ...[...objects.values()].filter(row => row.generated_index !== undefined && (row.id.startsWith(hoverInstanceId + '.') || row.producer_method_instance_id===instance?.id)).map(row => row.id)] }];
  }));
}
