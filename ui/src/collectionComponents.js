// Authoring helpers only. Types/bindings are validated by the MT compiler.
export function collectionMethods(catalog) {
  const operations = new Set(['mtCompute', 'compositePointLine', 'pointXYZ', 'pointOffset',
    'planeThroughPointNormal', 'circleProfile', 'addReal', 'multiplyReal', 'subtractInteger',
    'divideInteger', 'scaleAngle', 'sine', 'scaleLength']);
  return (catalog?.methods || []).filter(m => m.selectable && !m.generic && !m.compiler_generated
    && m.collection_callable !== false && operations.has(m.operation) && m.method_signature?.outputs.every(p => !p.type.startsWith('List<')));
}

export function defaultMapBindings(method, itemType) {
  const ports = [...(method?.method_signature?.value_inputs || []), ...(method?.method_signature?.geometry_inputs || [])];
  return Object.fromEntries(ports.map(port => {
    if (itemType === 'Station') {
      const fields = { position: 'item.position', radius: 'item.radius', nx: 'item.normal[0]', ny: 'item.normal[1]', nz: 'item.normal[2]' };
      if (fields[port.name]) return [port.name, fields[port.name]];
    }
    if (port.type === itemType || port.type === 'Real' && ['Integer', 'Ratio'].includes(itemType)) return [port.name, 'item'];
    const parameter = method?.parameters?.find(p => port.source === 'configuration.' + p.name);
    return [port.name, parameter?.default || (port.type === 'Length' ? '1 m' : port.type === 'Angle' ? '0 deg' : port.type === 'Real' || port.type === 'Ratio' ? '1' : port.type === 'Integer' ? '1' : 'item')];
  }));
}
