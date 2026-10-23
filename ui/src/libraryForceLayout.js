import { forceCollide, forceSimulation, forceX, forceY } from 'd3-force';

const nodeRadius = node => Math.max(Math.min(140, 22 + (node.label || '').length * 3.4),
  node.kind === 'group' ? 74
  : node.kind === 'category' || node.kind === 'category-page' ? 66
    : node.kind === 'batch' ? 58 : 52);

const branchSpan = count => count >= 2 ? Math.min(4.7, Math.max(2.6, count * 0.54)) : 0;

export function layoutLibraryGraph(graph, previous = {}, manual = {}) {
  const children = new Map(graph.nodes.map(node => [node.id, []]));
  const roots = [];
  graph.nodes.forEach(node => {
    if (node.parentId && children.has(node.parentId)) children.get(node.parentId).push(node);
    else roots.push(node);
  });

  // Reserve a territory for each expanded subtree before positioning its members.
  // Data-reference edges do not pull classes away from their classification parent.
  const extent = new Map(), orbit = new Map();
  const measure = node => {
    const descendants = children.get(node.id);
    if (!descendants.length) {
      const size = nodeRadius(node);
      extent.set(node.id, size);
      return size;
    }
    const sizes = descendants.map(measure);
    const span = descendants.length === 1 ? 0 : node.parentId ? branchSpan(descendants.length) : Math.PI * 2;
    const width = sizes.reduce((sum, size) => sum + 2 * size + 34, 0);
    const distance = Math.max(170, nodeRadius(node) + Math.max(...descendants.map(nodeRadius)) + 36,
      span ? width / span : 0);
    orbit.set(node.id, distance);
    const size = distance + Math.max(...sizes);
    extent.set(node.id, size);
    return size;
  };
  roots.forEach(measure);

  const total = roots.reduce((sum, root) => sum + 2 * extent.get(root.id) + 120, 0);
  const rootRadius = roots.length === 1 ? 0 : Math.max(280, total / (2 * Math.PI));
  const rootNodes = roots.map((node, index) => {
    const angle = -Math.PI / 2 + index * Math.PI * 2 / Math.max(roots.length, 1);
    return { id: node.id, x: Math.cos(angle) * rootRadius, y: Math.sin(angle) * rootRadius,
      anchorX: Math.cos(angle) * rootRadius, anchorY: Math.sin(angle) * rootRadius,
      radius: extent.get(node.id) + 45 };
  });
  if (rootNodes.length > 1) {
    forceSimulation(rootNodes)
      .force('collision', forceCollide(node => node.radius).strength(1).iterations(4))
      .force('anchorX', forceX(node => node.anchorX).strength(0.12))
      .force('anchorY', forceY(node => node.anchorY).strength(0.12))
      .stop().tick(180);
  }

  const positions = {};
  const place = (node, center, outward) => {
    positions[node.id] = { x: center.x, y: center.y };
    const descendants = children.get(node.id);
    if (!descendants.length) return;
    const distance = orbit.get(node.id);
    const span = descendants.length === 1 ? 0 : node.parentId ? branchSpan(descendants.length) : Math.PI * 2;
    const weights = descendants.map(child => 2 * extent.get(child.id) + 34);
    const totalWeight = weights.reduce((sum, weight) => sum + weight, 0);
    let used = 0;
    descendants.forEach((child, index) => {
      const angle = descendants.length === 1 ? outward
        : outward - span / 2 + span * (used + weights[index] / 2) / totalWeight;
      used += weights[index];
      place(child, { x: center.x + Math.cos(angle) * distance,
        y: center.y + Math.sin(angle) * distance }, angle);
    });
  };
  roots.forEach((node, index) => {
    const center = rootNodes[index];
    const outward = roots.length === 1 ? -Math.PI / 2 : Math.atan2(center.y, center.x);
    place(node, center, outward);
  });

  // Moving a hub carries its visible descendants; a child can then be adjusted alone.
  const shiftBranch = (id, dx, dy) => {
    positions[id] = { x: positions[id].x + dx, y: positions[id].y + dy };
    children.get(id).forEach(child => shiftBranch(child.id, dx, dy));
  };
  const applyManual = node => {
    if (manual[node.id]) {
      shiftBranch(node.id, manual[node.id].x - positions[node.id].x,
        manual[node.id].y - positions[node.id].y);
    }
    children.get(node.id).forEach(applyManual);
  };
  roots.forEach(applyManual);
  return Object.fromEntries(Object.entries(positions).map(([id, point]) => [id, {
    x: Math.round(point.x * 10) / 10, y: Math.round(point.y * 10) / 10,
  }]));
}
