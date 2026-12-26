// Authoring helpers only. Types/bindings are validated by the MT compiler.
// The typed item classes a Map<T, R> can call: inputs item (and context, what every item shares) and one output.
export function itemMethods(catalog) {
  return (catalog?.methods || []).filter(m => {
    if (!m.selectable || m.generic || m.compiler_generated) return false;
    const signature = m.method_signature || {};
    const names = [...(signature.value_inputs || []), ...(signature.geometry_inputs || [])].map(p => p.name);
    return names.includes('item') && names.every(name => name === 'item' || name === 'context') && (signature.outputs || []).length === 1;
  });
}

// Every class a Map<T, R> can call with its inputs named, bind(Class, {x: item, ...}): a library class with inputs and at least one output.
export function mappableClasses(catalog) {
  return (catalog?.methods || []).filter(m => {
    if (!m.selectable || m.generic || m.compiler_generated || !m.qualified_class) return false;
    const signature = m.method_signature || {};
    return (signature.outputs || []).length > 0 && [...(signature.value_inputs || []), ...(signature.geometry_inputs || [])].length > 0;
  }).sort((a, b) => a.qualified_class.localeCompare(b.qualified_class));
}

export function itemPort(method, name) {
  const signature = method?.method_signature || {};
  return [...(signature.value_inputs || []), ...(signature.geometry_inputs || [])].find(p => p.name === name);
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
