// Public ports are addressed by instance + port, even while old recipes retain
// a private output-object adapter. This module never owns model semantics.
export function instanceOutputPorts(recipe, catalog, instance) {
  const definition = catalog?.methods.find(row => row.id === instance?.method_id);
  const signature = definition?.method_signature;
  if (!signature) return [];
  const group = recipe.composites?.find(row => row.method_instance_id === instance.id);
  const outputs = [...(signature.outputs || [signature.output]), ...(signature.output_ports || [])];
  return outputs.map(port => {
    const typed = isValueType(port.type);
    return { ...port, typed, runtimeValue: typed || ['mtCompute','closedPolygonProfile','extrudeClosedProfile','polyline','sphere','planarSurface','bilinearSurface','surfacePointNormal','interpolatedCurve'].includes(definition.operation), shape: port.type.startsWith('List<') ? 'list' : 'item',
      objectId: typed ? null : group?.exposed_ports?.[port.name]
        || (!signature.output.internal && port.name === signature.output.name ? instance.output_object_id : null) };
  });
}

// Runtime geometry may have no legacy recipe object. Keep its identity separate
// from authoring object IDs so inspection cannot invent persistent canvas state.
export function evaluatedOutputPorts(recipe,catalog,instance,results={}) {
  return instanceOutputPorts(recipe,catalog,instance).map(port=>{
    const result=results?.[instance.id]?.[port.name];
    return {...port,result,evaluated:result!==undefined,
      runtimeObjectId:result && !Array.isArray(result) && typeof result==='object' ? result.id || result.geometry_id : null};
  });
}

export const isValueType = type => type?.startsWith('List<') || ['Integer', 'Real', 'Ratio', 'Length', 'Angle','Boolean','String'].includes(type);
export const valueTypesMatch = (source, target) => source === target || ['Integer', 'Ratio'].includes(source) && target === 'Real';

export function computeCallsForInstance(recipe, trace, instanceId) {
  const methods = new Map((recipe?.methods || []).map(row => [row.id, row]));
  const belongs = id => {
    const seen = new Set();
    while (id && !seen.has(id)) {
      if (id === instanceId) return true;
      seen.add(id);
      id = methods.get(id)?.composite_parent;
    }
    return false;
  };
  return (trace || []).filter(row => belongs(row.instance_path.split('.')[0].split('[')[0]));
}

export function valuePortOptions(recipe, catalog, type, targetId) {
  const target = recipe.methods.find(row => row.id === targetId);
  return recipe.methods.filter(row => row.id !== targetId && row.composite_parent === target?.composite_parent)
    .flatMap(instance => instanceOutputPorts(recipe, catalog, instance)
      .filter(port => port.runtimeValue && valueTypesMatch(port.type, type)).map(port => ({
        value: `port:${instance.id}:${port.name}`, label: `${recipe.objects.find(row => row.id === instance.output_object_id)?.label || instance.id}.${port.name} · ${port.type}`,
        endpoint: { instance_id: instance.id, port_id: port.name }
      })));
}

export function bindValuePort(recipe, catalog, targetId, portName, endpoint) {
  const target = recipe.methods.find(row => row.id === targetId);
  const source = recipe.methods.find(row => row.id === endpoint.instance_id);
  const slot = catalog.methods.find(row => row.id === target?.method_id)?.method_signature?.value_inputs.find(row => row.name === portName);
  const port = source && instanceOutputPorts(recipe, catalog, source).find(row => row.name === endpoint.port_id);
  if (!slot || !port?.runtimeValue || !valueTypesMatch(port.type, slot.type)) return { problem: 'Incompatible typed value ports (strict matching).' };
  if (source.composite_parent !== target.composite_parent) return { problem: 'Connect a declared output of the containing class.' };
  const next = { ...recipe, methods: recipe.methods.map(row => row.id === targetId ? {
    ...row, value_port_bindings: { ...row.value_port_bindings, [portName]: endpoint },
    values: { ...row.values, [portName]: `result(${endpoint.instance_id}.${endpoint.port_id})` }
  } : row), value_bindings: (recipe.value_bindings || []).filter(row => row.method_instance_id !== targetId || row.value_port !== portName) };
  const seen = new Set();
  const reaches = id => {
    if (id === targetId) return true;
    if (seen.has(id)) return false;
    seen.add(id);
    const row = next.methods.find(method => method.id === id);
    const dependencies = [...Object.values(row?.value_port_bindings || {}).map(item => item.instance_id),
      ...Object.values(row?.inputs || {}).flat().map(objectId => next.objects.find(object => object.id === objectId)?.producer_method_instance_id)];
    return dependencies.filter(Boolean).some(reaches);
  };
  if (reaches(endpoint.instance_id)) return { problem: 'Value connection creates a cycle.' };
  return { recipe: next };
}

export function disconnectValuePort(instance, port) {
  const bindings = { ...instance.value_port_bindings }, values = { ...instance.values };
  delete bindings[port];
  delete values[port];
  return { ...instance, value_port_bindings: bindings, values };
}

export function remapValuePorts(instance, identifiers) {
  const values = { ...instance.values };
  const bindings = Object.fromEntries(Object.entries(instance.value_port_bindings || {}).map(([port, endpoint]) => {
    const mapped = { ...endpoint, instance_id: identifiers.get(endpoint.instance_id) || endpoint.instance_id };
    values[port] = `result(${mapped.instance_id}.${mapped.port_id})`;
    return [port, mapped];
  }));
  return { ...instance, values, value_port_bindings: bindings };
}

export function withoutValueSources(instance, removed) {
  return Object.entries(instance.value_port_bindings || {}).reduce((current, [port, endpoint]) =>
    removed.has(endpoint.instance_id) ? disconnectValuePort(current, port) : current, instance);
}

export function projectedEdgeKey(edge) {
  // Two different public outputs may feed the same multi-input port.
  return JSON.stringify([edge.source, edge.sourceHandle, edge.target, edge.targetHandle,
    edge.data?.objectId || edge.id]);
}

export function projectedOutputPort(edge, group) {
  if (!group) return undefined;
  const endpoint = edge.data?.sourceEndpoint;
  return endpoint && endpoint.instance_id === group.method_instance_id ? endpoint.port_id
    : Object.entries(group.exposed_ports || {}).find(([, id]) => id === edge.source)?.[0];
}

export function recordPortConnection(recipe, connection, endpoint) {
  const instance = recipe.methods.find(row => row.id === connection.target);
  const port = connection.targetHandle.slice('input:'.length);
  const bindings = [...(instance.input_port_bindings?.[port] || [])];
  const count = (instance.inputs[port] || []).length;
  while (bindings.length < count - 1) bindings.push(null);
  bindings.push(endpoint);
  return { ...recipe, methods: recipe.methods.map(row => row.id === instance.id ? {
    ...row, input_port_bindings: { ...row.input_port_bindings, [port]: bindings }
  } : row) };
}

export function withInputIds(instance, port, identifiers) {
  const previous = instance.inputs[port] || [];
  const bindings = instance.input_port_bindings?.[port];
  return { ...instance, inputs: { ...instance.inputs, [port]: identifiers },
    ...(bindings ? { input_port_bindings: { ...instance.input_port_bindings,
      [port]: identifiers.map(id => bindings[previous.indexOf(id)] || null) } } : {}) };
}

export function inputPortOptions(recipe, catalog, accepted, targetId) {
  return recipe.methods.filter(row => !row.composite_parent && row.id !== targetId).flatMap(instance => {
    const label = recipe.objects.find(row => row.id === instance.output_object_id)?.label || instance.id;
    return instanceOutputPorts(recipe, catalog, instance).filter(port => port.objectId && accepted.includes(port.type)
      || port.objectId && accepted.includes(recipe.objects.find(row => row.id === port.objectId)?.type)).map(port => ({
      value: `port:${instance.id}:${port.name}`, label: `${label}.${port.name} · ${port.type}`,
      objectId: port.objectId, endpoint: { instance_id: instance.id, port_id: port.name, object_id: port.objectId }
    }));
  });
}
