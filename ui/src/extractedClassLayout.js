export function nodeBounds(node) {
  const data = node.data || {};
  const ports = (data.slots?.length || 0) + (data.valueSlots?.length || 0) + (data.perItemPorts?.length || 0) + (data.outputPorts?.length || 0) + (data.constructed && !data.hidePrimaryOutput ? 1 : 0);
  return { ...node.position, width: node.measured?.width || 210, height: Math.max(node.measured?.height || 0, 96 + 32 * ports) };
}

export function extractedClassPosition(nodes, selectedIds, portCount) {
  const selected = new Set(selectedIds);
  const visible = nodes.filter(node => !node.hidden);
  const members = visible.filter(node => selected.has(node.id));
  const position = members.length ? {
    x: members.reduce((sum, node) => sum + node.position.x, 0) / members.length,
    y: members.reduce((sum, node) => sum + node.position.y, 0) / members.length,
  } : { x: 80, y: 80 };
  const obstacles = visible.filter(node => !selected.has(node.id)).map(nodeBounds);
  const width = 210, height = 96 + 32 * portCount, gap = 40;
  for (let attempt = 0; attempt <= obstacles.length; attempt++) {
    const collisions = obstacles.filter(box => position.x < box.x + box.width + gap && position.x + width + gap > box.x
      && position.y < box.y + box.height + gap && position.y + height + gap > box.y);
    if (!collisions.length) break;
    position.y = Math.max(...collisions.map(box => box.y + box.height)) + gap;
  }
  return position;
}
