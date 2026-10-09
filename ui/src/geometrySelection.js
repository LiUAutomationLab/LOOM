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
    return [...new Set(result)].filter((id) => parameters.has(id));
  };
  return Object.fromEntries([...objects.values()].map((object) => {
    const instance = methods.get(object.producer_method_instance_id), method = definitions.get(instance?.method_id);
    const group = composites.get(object.id) || compositeMethods.get(instance?.composite_parent) || memberOwners.get(object.id);
    const hoverInstanceId = group?.output_object_id || object.id;
    const className = method?.source_path?.replace(/\.mt$/, '').split('/').map((part) => part.replace(/^\d+/, '')).join('.') || instance?.method_id || '';
    return [object.id, { ...object, symbol: facts.get(object.id)?.definition?.mt_symbol || object.id,
      method: className, methodInstanceId: instance?.id, parameterIds: dependencies(object.id),
      hoverInstanceId, hoverObjectIds: members(hoverInstanceId) }];
  }));
}
