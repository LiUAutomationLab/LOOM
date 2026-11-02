export const INSTANCE_KINDS = new Set([
  'Parameter', 'Module', 'GeometryObject', 'Frame', 'Port', 'Operation',
  'Product', 'Component', 'Function', 'Interface', 'Relationship', 'Constraint',
  'Computation', 'ComputedValue', 'Loop', 'LoopVariable', 'Conditional',
  'ConditionalBranch', 'Append', 'MappedModule', 'MapVariable',
]);

function angleFor(index, total) {
  return -Math.PI / 2 + 2 * Math.PI * index / Math.max(total, 1);
}

export function currentMtGraph(entries, sourcePath, activePath, graph, options = {}) {
  const current = entries.find(entry => entry.source_path === sourcePath);
  if (!current) return { nodes: [], edges: [], total: 0, shown: 0, files: [] };
  const files = (current.library_group === 'Standard Library'
    ? [current] : entries.filter(entry => entry.library_group !== 'Standard Library' && entry.project === current.project))
    .sort((a, b) => (a.source_path === sourcePath ? -1 : b.source_path === sourcePath ? 1 : a.source_path.localeCompare(b.source_path)));
  const projectName = current.library_group === 'Standard Library' ? 'Standard Library' : current.project;
  const nodes = [{ id: 'project', kind: 'project', label: projectName, subtitle: `${files.length} MT ${files.length === 1 ? 'file' : 'files'}`,
    position: { x: -68, y: -68 }, size: 136 }];
  const edges = [];
  const filePositions = new Map();
  files.forEach((file, index) => {
    const angle = angleFor(index, files.length);
    const position = { x: Math.cos(angle) * 275 - 46, y: Math.sin(angle) * 275 - 46 };
    filePositions.set(file.source_path, position);
    nodes.push({ id: `file:${file.source_path}`, kind: 'file', label: file.name, subtitle: file.kind,
      position, size: 92, path: file.source_path, active: file.source_path === activePath });
    edges.push({ id: `contains:file:${file.source_path}`, source: 'project', target: `file:${file.source_path}`, kind: 'contains' });
  });
  if (!graph || graph.class?.source_path !== activePath) return { nodes, edges, total: 0, shown: 0, files };
  const all = new Map(graph.nodes.map(node => [node.element_id, node]));
  const candidates = graph.nodes.filter(node => INSTANCE_KINDS.has(node.kind));
  const query = (options.search || '').trim().toLowerCase();
  const kind = options.kind || 'all';
  const matching = candidates.filter(node => (kind === 'all' || node.kind === kind) &&
    (!query || `${node.display_name} ${node.symbol_path} ${node.construction_name || ''} ${node.mt_type || ''}`.toLowerCase().includes(query)));
  const limit = options.limit ?? 180;
  const selected = matching.slice(0, limit);
  const selectedIds = new Set(selected.map(node => node.element_id));
  const nearest = id => {
    let node = all.get(id);
    while (node && !selectedIds.has(node.element_id)) node = all.get(node.parent_element_id);
    return node?.element_id;
  };
  const fileNode = `file:${activePath}`;
  const instanceId = id => `instance:${id}`;
  const count = selected.length;
  selected.forEach((node, index) => {
    const ring = Math.floor(index / 20);
    const ringCount = Math.min(20, count - ring * 20);
    const angle = angleFor(index % 20, ringCount) + ring * 0.17;
    const radius = 190 + ring * 135;
    const size = node.kind === 'Module' || node.construction_name ? 42 : node.kind === 'Component' || node.kind === 'Product' ? 52 : 32;
    nodes.push({ id: instanceId(node.element_id), kind: 'instance', label: node.symbol_path?.replace(/^[^.]+\./, '') || node.display_name,
      subtitle: node.construction_name || node.mt_type || node.kind, position: { x: Math.cos(angle) * radius - size / 2,
        y: Math.sin(angle) * radius - size / 2 }, size, element: node });
    const parent = nearest(node.parent_element_id);
    edges.push({ id: `contains:${node.element_id}`, source: parent ? instanceId(parent) : fileNode,
      target: instanceId(node.element_id), kind: 'contains' });
  });
  const dependencies = new Map();
  graph.bindings.forEach(binding => {
    if (!binding.source_element_id) return;
    const source = nearest(binding.source_element_id), target = nearest(binding.target_element_id);
    if (!source || !target || source === target) return;
    const key = `${source}:${target}`;
    if (!dependencies.has(key)) dependencies.set(key, { id: `dependency:${key}`, source: instanceId(source),
      target: instanceId(target), kind: 'dependency', bindings: [] });
    dependencies.get(key).bindings.push(binding);
  });
  edges.push(...dependencies.values());
  return { nodes, edges, total: matching.length, shown: selected.length, files };
}
