export const SEMANTIC_KINDS = new Set([
  'ClassRoot', 'Parameter', 'Port', 'Module', 'GeometryObject', 'Frame',
  'Operation', 'Relationship', 'Constraint', 'Product', 'Component',
  'Function', 'Interface', 'InterfaceField', 'ExecutionRequirement',
  'Computation', 'ComputedValue', 'Loop', 'LoopVariable', 'Conditional',
  'ConditionalBranch', 'Append', 'MappedModule', 'MapVariable',
  'BaseClass', 'SlotInterface', 'DefaultClass', 'ImplementedInterface',
]);

export const KIND_GROUPS = {
  all: null,
  geometry: new Set(['GeometryObject', 'Frame']),
  methods: new Set(['Module', 'Operation', 'BaseClass', 'SlotInterface', 'DefaultClass', 'ImplementedInterface']),
  parameters: new Set(['Parameter']),
  ports: new Set(['Port', 'Interface', 'InterfaceField']),
  architecture: new Set(['Product', 'Component', 'Function', 'Relationship', 'Constraint']),
  logic: new Set(['Computation', 'ComputedValue', 'Loop', 'LoopVariable', 'Conditional', 'ConditionalBranch', 'Append', 'MappedModule', 'MapVariable']),
};

export function groupFor(entry) {
  return entry.library_group === 'Standard Library'
    ? `Standard Library/${entry.category}`
    : `User Library/${entry.project || 'Unsorted'}`;
}

export const classNodeId = entry => entry.class_id
  ? `class:${entry.project_id}:${entry.class_id}`
  : `class:${entry.source_path}`;

export function libraryView(entries, links, expandedGroup) {
  const rows = new Map();
  entries.forEach(entry => {
    const group = groupFor(entry);
    if (!rows.has(group)) rows.set(group, []);
    rows.get(group).push(entry);
  });
  const visiblePaths = new Set(entries.map(entry => entry.source_path));
  const activeLinks = links.filter(link => visiblePaths.has(link.source_path) && visiblePaths.has(link.target_path));
  if (expandedGroup && rows.has(expandedGroup)) {
    const local = rows.get(expandedGroup);
    const localPaths = new Set(local.map(entry => entry.source_path));
    const adjacent = activeLinks.filter(link => localPaths.has(link.source_path) || localPaths.has(link.target_path));
    const scores = new Map();
    adjacent.forEach(link => {
      scores.set(link.source_path, (scores.get(link.source_path) || 0) + link.count);
      scores.set(link.target_path, (scores.get(link.target_path) || 0) + link.count);
    });
    const byPath = new Map(entries.map(entry => [entry.source_path, entry]));
    const sort = (a, b) => (scores.get(b.source_path) || 0) - (scores.get(a.source_path) || 0) || a.name.localeCompare(b.name);
    const primary = [...local].sort(sort).slice(0, 18);
    const externalPaths = [...new Set(adjacent.flatMap(link => [link.source_path, link.target_path]))]
      .filter(path => !localPaths.has(path));
    const external = externalPaths.map(path => byPath.get(path)).filter(Boolean).sort(sort).slice(0, 12);
    const shown = [...primary, ...external];
    const shownPaths = new Set(shown.map(entry => entry.source_path));
    return { mode: 'classes', entries: shown,
      links: adjacent.filter(link => shownPaths.has(link.source_path) && shownPaths.has(link.target_path)),
      primaryCount: primary.length, total: local.length + externalPaths.length };
  }
  const groups = [...rows].sort(([a], [b]) => a.localeCompare(b));
  const connections = new Map();
  const byPath = new Map(entries.map(entry => [entry.source_path, entry]));
  activeLinks.forEach(link => {
    const source = groupFor(byPath.get(link.source_path));
    const target = groupFor(byPath.get(link.target_path));
    if (source === target) return;
    const key = `${source}\u0000${target}`;
    connections.set(key, (connections.get(key) || 0) + link.count);
  });
  return { mode: 'groups', groups: groups.map(([group, items]) => ({
    group, label: items[0]?.project_display_name || group.split('/').at(-1), count: items.length,
  })),
    links: [...connections].map(([key, count]) => {
      const [source, target] = key.split('\u0000');
      return { source, target, count };
    }), total: groups.length };
}

export function semanticGraph(graph) {
  const all = new Map(graph.nodes.map(node => [node.element_id, node]));
  const nodes = graph.nodes.filter(node => SEMANTIC_KINDS.has(node.kind));
  const visible = new Set(nodes.map(node => node.element_id));
  const nearest = id => {
    let current = all.get(id);
    while (current && !visible.has(current.element_id)) current = all.get(current.parent_element_id);
    return current?.element_id;
  };
  const edges = new Map();
  graph.bindings.forEach(binding => {
    if (!binding.source_element_id) return;
    const source = nearest(binding.source_element_id);
    const target = nearest(binding.target_element_id);
    if (!source || !target || source === target) return;
    const key = `${source}\u0000${target}\u0000${binding.kind}`;
    if (!edges.has(key)) edges.set(key, { source, target, kind: binding.kind, bindings: [] });
    edges.get(key).bindings.push(binding);
  });
  const structure = nodes.flatMap(node => {
    const parent = nearest(node.parent_element_id);
    return parent && parent !== node.element_id
      ? [{ source: parent, target: node.element_id, kind: 'Structure', bindings: [] }] : [];
  });
  return { nodes, bindings: [...edges.values()], structure, byId: new Map(nodes.map(node => [node.element_id, node])) };
}

export function selectNeighborhood(model, { focusId, depth = 1, kind = 'all', section = 'all', relation = 'data', limit = 42 }) {
  const allowed = KIND_GROUPS[kind];
  const candidate = model.nodes.filter(node => (!allowed || allowed.has(node.kind))
    && (section === 'all' || node.section === section));
  const ids = new Set(candidate.map(node => node.element_id));
  const focus = ids.has(focusId) ? focusId : candidate[0]?.element_id;
  const sourceEdges = relation === 'structure' ? model.structure
    : relation === 'all' ? [...model.bindings, ...model.structure]
      : model.bindings.filter(edge => relation === 'data' || edge.kind === relation);
  const edges = sourceEdges.filter(edge => ids.has(edge.source) && ids.has(edge.target));
  const adjacency = new Map(candidate.map(node => [node.element_id, []]));
  edges.forEach(edge => {
    adjacency.get(edge.source).push([edge.target, 1]);
    adjacency.get(edge.target).push([edge.source, -1]);
  });
  const distance = new Map(focus ? [[focus, { level: 0, side: 0 }]] : []);
  const queue = focus ? [focus] : [];
  for (let i = 0; i < queue.length && queue.length < limit; i++) {
    const current = queue[i], state = distance.get(current);
    if (state.level >= depth) continue;
    const neighbors = adjacency.get(current) || [];
    neighbors.sort(([a], [b]) => (adjacency.get(b)?.length || 0) - (adjacency.get(a)?.length || 0));
    for (const [next, direction] of neighbors) {
      if (distance.has(next) || queue.length >= limit) continue;
      distance.set(next, { level: state.level + 1, side: state.side || direction });
      queue.push(next);
    }
  }
  const selected = candidate.filter(node => distance.has(node.element_id));
  const selectedIds = new Set(selected.map(node => node.element_id));
  return { focus, nodes: selected, edges: edges.filter(edge => selectedIds.has(edge.source) && selectedIds.has(edge.target)),
    distance, hidden: candidate.length - selected.length, total: candidate.length };
}

export function preferredFocus(model) {
  const degree = new Map();
  model.bindings.forEach(edge => {
    degree.set(edge.source, (degree.get(edge.source) || 0) + edge.bindings.length);
    degree.set(edge.target, (degree.get(edge.target) || 0) + edge.bindings.length);
  });
  return [...model.nodes].sort((a, b) => (degree.get(b.element_id) || 0) - (degree.get(a.element_id) || 0)
    || Number(b.kind === 'Module' || b.kind === 'GeometryObject') - Number(a.kind === 'Module' || a.kind === 'GeometryObject')
    || a.symbol_path.localeCompare(b.symbol_path))[0]?.element_id;
}
