import { classNodeId, groupFor } from './knowledgeGraphModel.js';

const PALETTE = ['#13a6a3', '#df6383', '#d59435', '#6688ce', '#8b6fc1', '#52a47e', '#d47761', '#4aa8cf'];
const TYPE_COLORS = { Point: '#159db0', Line: '#4e7fcd', Plane: '#9272c1', Curve: '#537cc2',
  Profile: '#dc697d', Solid: '#56a370', Surface: '#40a6a0', Geometry: '#d99445' };

function hash(value) {
  let result = 2166136261;
  for (let i = 0; i < value.length; i++) result = Math.imul(result ^ value.charCodeAt(i), 16777619);
  return result >>> 0;
}

export function libraryNetwork(entries, links) {
  const byPath = new Map(entries.map(entry => [entry.source_path, entry]));
  const groups = new Map();
  entries.forEach(entry => {
    const name = groupFor(entry);
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(entry);
  });
  const groupNames = [...groups.keys()].sort();
  const groupColors = new Map(groupNames.map((name, index) => [name, PALETTE[index % PALETTE.length]]));
  const outputType = entry => entry.kind === 'Method' && entry.method_signature?.output?.type;
  const producers = new Map();
  entries.forEach(entry => {
    const type = outputType(entry);
    if (!type) return;
    if (!producers.has(type)) producers.set(type, []);
    producers.get(type).push(entry);
  });
  const types = [...producers.keys()].sort();
  const typeSet = new Set(types);
  const typeColor = type => TYPE_COLORS[type] || PALETTE[hash(type) % PALETTE.length];
  const uses = links.filter(link => byPath.has(link.source_path) && byPath.has(link.target_path));
  const degree = new Map(entries.map(entry => [entry.source_path, 0]));
  uses.forEach(link => {
    degree.set(link.source_path, degree.get(link.source_path) + link.count);
    degree.set(link.target_path, degree.get(link.target_path) + link.count);
  });
  const nodes = [
    ...groupNames.map(name => ({ id: `group:${name}`, kind: 'group', group: name,
      label: groups.get(name)[0]?.project_display_name || name.split('/').at(-1), count: groups.get(name).length, color: groupColors.get(name) })),
    ...types.map(type => ({ id: `type:${type}`, kind: 'type', label: type,
      count: producers.get(type).length, color: typeColor(type) })),
    ...entries.map(entry => ({ id: classNodeId(entry), kind: 'class', group: groupFor(entry),
      label: entry.display_name || entry.name, entry, degree: degree.get(entry.source_path), outputType: outputType(entry),
      color: typeSet.has(outputType(entry)) ? typeColor(outputType(entry)) : groupColors.get(groupFor(entry)) })),
  ];
  const typed = entries.filter(entry => typeSet.has(outputType(entry)));
  const groupTypes = new Map();
  typed.forEach(entry => {
    const key = `${groupFor(entry)}\u0000${outputType(entry)}`;
    groupTypes.set(key, (groupTypes.get(key) || 0) + 1);
  });
  const edges = [
    ...entries.filter(entry => !typeSet.has(outputType(entry))).map(entry => ({ id: `member:${entry.source_path}`, source: `group:${groupFor(entry)}`,
      target: classNodeId(entry), kind: 'membership', count: 1 })),
    ...[...groupTypes].map(([key, count]) => {
      const [group, type] = key.split('\u0000');
      return { id: `member-type:${key}`, source: `group:${group}`, target: `type:${type}`, kind: 'membership', count };
    }),
    ...typed.map(entry => ({ id: `output-type:${entry.source_path}`, source: `type:${outputType(entry)}`,
      target: classNodeId(entry), kind: 'output-type', count: 1 })),
    ...uses.map(link => ({ id: `use:${link.source_path}\u0000${link.target_path}`,
      source: classNodeId(byPath.get(link.source_path)), target: classNodeId(byPath.get(link.target_path)),
      kind: 'use', count: link.count })),
  ];
  return { nodes, edges, groups: groupNames.length, types: types.length, classes: entries.length, uses: uses.length };
}

export function focusLibraryNetwork(network, group) {
  if (!group) return network;
  const local = network.nodes.filter(node => node.group === group);
  if (!local.length) return network;
  const localIds = new Set(local.map(node => node.id));
  const ids = new Set(localIds);
  network.edges.filter(edge => edge.kind === 'use').forEach(edge => {
    if (localIds.has(edge.source)) ids.add(edge.target);
    if (localIds.has(edge.target)) ids.add(edge.source);
  });
  const visibleTypes = new Set(network.edges.filter(edge => edge.kind === 'output-type' && ids.has(edge.target))
    .map(edge => edge.source));
  visibleTypes.forEach(id => ids.add(id));
  network.edges.filter(edge => edge.kind === 'output-type' && visibleTypes.has(edge.source))
    .forEach(edge => ids.add(edge.target));
  network.nodes.filter(node => node.kind === 'class' && ids.has(node.id))
    .forEach(node => ids.add(`group:${node.group}`));
  const nodes = network.nodes.filter(node => ids.has(node.id));
  const edges = network.edges.filter(edge => ids.has(edge.source) && ids.has(edge.target));
  return { nodes, edges, groups: nodes.filter(node => node.kind === 'group').length,
    types: nodes.filter(node => node.kind === 'type').length,
    classes: nodes.filter(node => node.kind === 'class').length,
    uses: edges.filter(edge => edge.kind === 'use').length };
}

export function focusLibraryNetworkType(network, type) {
  if (!type) return network;
  const typeId = `type:${type}`;
  if (!network.nodes.some(node => node.id === typeId)) return network;
  const producerIds = new Set(network.edges.filter(edge => edge.kind === 'output-type' && edge.source === typeId)
    .map(edge => edge.target));
  const ids = new Set([typeId, ...producerIds]);
  network.edges.filter(edge => edge.kind === 'use').forEach(edge => {
    if (producerIds.has(edge.source)) ids.add(edge.target);
    if (producerIds.has(edge.target)) ids.add(edge.source);
  });
  network.nodes.filter(node => node.kind === 'class' && ids.has(node.id))
    .forEach(node => ids.add(`group:${node.group}`));
  const nodes = network.nodes.filter(node => ids.has(node.id));
  const edges = network.edges.filter(edge => ids.has(edge.source) && ids.has(edge.target)
    && (edge.kind !== 'output-type' || edge.source === typeId));
  return { nodes, edges, groups: nodes.filter(node => node.kind === 'group').length,
    types: 1, classes: nodes.filter(node => node.kind === 'class').length,
    uses: edges.filter(edge => edge.kind === 'use').length };
}

export function networkDragMembers(network, entries, nodeId) {
  const node = network.nodes.find(item => item.id === nodeId);
  if (!node) return [];
  if (node.kind === 'class') return [nodeId];
  if (node.kind === 'type') return [nodeId, ...network.nodes.filter(item =>
    item.kind === 'class' && item.outputType === node.label).map(item => item.id)];

  const owners = new Map();
  entries.forEach(entry => {
    const type = entry.kind === 'Method' && entry.method_signature?.output?.type;
    if (!type) return;
    if (!owners.has(type)) owners.set(type, new Set());
    owners.get(type).add(groupFor(entry));
  });
  const classes = network.nodes.filter(item => item.kind === 'class' && item.group === node.group);
  const localTypes = new Set(classes.map(item => item.outputType).filter(Boolean));
  const exclusiveTypes = network.nodes.filter(item => item.kind === 'type' && localTypes.has(item.label) &&
    owners.get(item.label)?.size === 1 && owners.get(item.label).has(node.group));
  return [nodeId, ...exclusiveTypes.map(item => item.id), ...classes.map(item => item.id)];
}

export function layoutLibraryNetwork(network) {
  const nodes = network.nodes.map(node => ({ ...node }));
  const index = new Map(nodes.map((node, i) => [node.id, i]));
  const groups = nodes.filter(node => node.kind === 'group');
  groups.forEach((group, i) => {
    const angle = i * Math.PI * (3 - Math.sqrt(5));
    const radius = 180 * Math.sqrt(i + 0.4);
    group.x = Math.cos(angle) * radius;
    group.y = Math.sin(angle) * radius;
    group.vx = 0; group.vy = 0;
  });
  const groupByName = new Map(groups.map(group => [group.group, group]));
  const typeNodes = nodes.filter(node => node.kind === 'type');
  typeNodes.forEach((node, i) => {
    const owners = nodes.filter(item => item.kind === 'class' && item.outputType === node.label)
      .map(item => groupByName.get(item.group)).filter(Boolean);
    const center = owners.reduce((point, owner) => ({ x: point.x + owner.x, y: point.y + owner.y }), { x: 0, y: 0 });
    const angle = i * Math.PI * (3 - Math.sqrt(5));
    node.x = center.x / Math.max(1, owners.length) + Math.cos(angle) * 155;
    node.y = center.y / Math.max(1, owners.length) + Math.sin(angle) * 155;
    node.vx = 0; node.vy = 0;
  });
  const typeByName = new Map(typeNodes.map(node => [node.label, node]));
  const byAnchor = new Map();
  nodes.filter(node => node.kind === 'class').forEach(node => {
    const anchor = typeByName.get(node.outputType) || groupByName.get(node.group);
    if (!byAnchor.has(anchor.id)) byAnchor.set(anchor.id, []);
    byAnchor.get(anchor.id).push(node);
  });
  byAnchor.forEach((members, anchorId) => {
    const anchor = nodes[index.get(anchorId)];
    members.sort((a, b) => b.degree - a.degree || a.label.localeCompare(b.label));
    members.forEach((member, j) => {
      const theta = j * Math.PI * (3 - Math.sqrt(5)) + (hash(anchorId) % 360) * Math.PI / 180;
      const spread = 100 + 35 * Math.sqrt(j);
      member.x = anchor.x + Math.cos(theta) * spread;
      member.y = anchor.y + Math.sin(theta) * spread;
      member.vx = 0; member.vy = 0;
    });
  });
  const springs = network.edges.map(edge => ({ ...edge, a: index.get(edge.source), b: index.get(edge.target) }))
    .filter(edge => edge.a != null && edge.b != null);
  for (let tick = 0; tick < 280; tick++) {
    const cooling = 1 - tick / 340;
    const fx = new Float64Array(nodes.length), fy = new Float64Array(nodes.length);
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j];
        const dx = b.x - a.x || 0.01, dy = b.y - a.y || 0.01;
        const distance2 = dx * dx + dy * dy + 100;
        const distance = Math.sqrt(distance2);
        const charge = a.kind === 'group' && b.kind === 'group' ? 28000
          : a.kind !== 'class' && b.kind !== 'class' ? 17000
            : a.kind !== 'class' || b.kind !== 'class' ? 6500 : 3200;
        const push = Math.min(10, charge / distance2) * cooling;
        fx[i] -= dx / distance * push; fy[i] -= dy / distance * push;
        fx[j] += dx / distance * push; fy[j] += dy / distance * push;
      }
    }
    springs.forEach(edge => {
      const a = nodes[edge.a], b = nodes[edge.b];
      const dx = b.x - a.x, dy = b.y - a.y, distance = Math.max(1, Math.hypot(dx, dy));
      const desired = edge.kind === 'membership' ? (a.kind === 'type' || b.kind === 'type' ? 225 : 155)
        : edge.kind === 'output-type' ? 125 : 280;
      const stiffness = edge.kind === 'membership' ? 0.009
        : edge.kind === 'output-type' ? 0.019 : 0.0035 * Math.min(3, Math.log2(edge.count + 1));
      const pull = Math.max(-8, Math.min(8, (distance - desired) * stiffness)) * cooling;
      fx[edge.a] += dx / distance * pull; fy[edge.a] += dy / distance * pull;
      fx[edge.b] -= dx / distance * pull; fy[edge.b] -= dy / distance * pull;
    });
    nodes.forEach((node, i) => {
      const inertia = node.kind === 'group' ? 0.18 : node.kind === 'type' ? 0.33 : 1;
      node.vx = (node.vx + (fx[i] - node.x * 0.0007) * inertia) * 0.8;
      node.vy = (node.vy + (fy[i] - node.y * 0.0007) * inertia) * 0.8;
      node.x += node.vx; node.y += node.vy;
    });
  }
  return new Map(nodes.map(node => [node.id, { x: Math.round(node.x), y: Math.round(node.y) }]));
}
