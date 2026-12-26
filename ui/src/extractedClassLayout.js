export function nodeBounds(node) {
  const data = node.data || {};
  const ports = (data.slots?.length || 0) + (data.valueSlots?.length || 0) + (data.perItemPorts?.length || 0) + (data.outputPorts?.length || 0) + (data.constructed && !data.hidePrimaryOutput ? 1 : 0);
  return { ...node.position, width: node.measured?.width || 210, height: Math.max(node.measured?.height || 0, 96 + 32 * ports) };
}
