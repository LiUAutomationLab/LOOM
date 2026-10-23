import { mtNeighbors, mtSections } from './mtExploration.js';

const MAX_LEAVES = 9;

function categoryFor(node) {
  const element = node.element;
  if (element.section === 'geometry') {
    return element.mt_type || element.construction_name?.split('.').at(-1) || element.kind;
  }
  return element.kind;
}

function fan(items, center, angle, radius, spread = 1.5) {
  const positions = new Map();
  items.forEach((item, index) => {
    const theta = angle + (index - (items.length - 1) / 2) * Math.min(0.34, spread / Math.max(items.length - 1, 1));
    const ring = Math.floor(index / 14);
    const distance = radius + ring * 110;
    positions.set(item.id, { x: center.x + Math.cos(theta) * distance, y: center.y + Math.sin(theta) * distance });
  });
  return positions;
}

export function aggregationTree(model) {
  const sections = mtSections(model).map(section => {
    const byCategory = new Map();
    section.nodes.forEach(node => {
      const name = categoryFor(node);
      if (!byCategory.has(name)) byCategory.set(name, []);
      byCategory.get(name).push(node);
    });
    const categories = [...byCategory].sort(([a], [b]) => a.localeCompare(b)).map(([name, unsorted]) => {
      const members = [...unsorted].sort((a, b) => a.element.symbol_path.localeCompare(b.element.symbol_path));
      return ({
      id: `category:${section.name}:${name}`, name, label: name, section: section.name,
      members, batches: members.length <= MAX_LEAVES ? [] : Array.from(
        { length: Math.ceil(members.length / MAX_LEAVES) }, (_, index) => ({
          id: `batch:${section.name}:${name}:${index}`, label: `${name} ${index * MAX_LEAVES + 1}-${Math.min(members.length, (index + 1) * MAX_LEAVES)}`,
          section: section.name, category: name, members: members.slice(index * MAX_LEAVES, (index + 1) * MAX_LEAVES),
        })),
      });
    });
    return { ...section, categories };
  });
  const pathByInstance = new Map();
  sections.forEach(section => section.categories.forEach(category => category.members.forEach((node, index) => {
    pathByInstance.set(node.id, { section: section.id, category: category.id,
      batch: category.batches.length ? category.batches[Math.floor(index / MAX_LEAVES)].id : null });
  })));
  return { sections, pathByInstance };
}

export function aggregateMtGraph(model, activePath, state = {}) {
  const tree = aggregationTree(model);
  const fileId = `file:${activePath}`;
  const hidden = new Set(state.hidden || []);
  const openSections = new Set(state.sections || (state.section ? [state.section] : []));
  const openCategories = new Set(state.categories || (state.category ? [state.category] : []));
  const openBatches = new Set(state.batches || (state.batch ? [state.batch] : []));
  const pinned = new Set(state.pinned || []);
  const visible = new Map();
  const positions = new Map([[fileId, { x: 0, y: 0 }]]);
  const structureEdges = [];
  const add = (node, position) => { visible.set(node.id, { ...node, position }); positions.set(node.id, position); };
  const file = model.nodes.find(node => node.id === fileId);
  if (file) add({ ...file, size: 100 }, { x: 0, y: 0 });

  tree.sections.forEach((item, index) => {
    const angle = -Math.PI / 2 + index * Math.PI * 2 / Math.max(tree.sections.length, 1);
    const position = { x: Math.cos(angle) * 290, y: Math.sin(angle) * 290 };
    add({ id: item.id, kind: 'section', label: item.label, count: item.nodes.length,
      size: Math.min(100, 68 + Math.sqrt(item.nodes.length) * 3), expanded: openSections.has(item.id),
      section: item.name, parentId: fileId, subtitle: `${item.nodes.length} instances` }, position);
    structureEdges.push({ id: `section:${item.id}`, source: fileId, target: item.id, kind: 'section' });
  });
  tree.sections.filter(section => openSections.has(section.id)).forEach(section => {
    const anchor = positions.get(section.id);
    const angle = Math.atan2(anchor.y, anchor.x);
    const categoryPositions = fan(section.categories, anchor, angle, 245, 2.3);
    section.categories.forEach(item => {
      add({ id: item.id, kind: 'aggregate', label: item.label,
      count: item.members.length, size: Math.min(84, 46 + Math.sqrt(item.members.length) * 4),
      expanded: openCategories.has(item.id), parentId: section.id,
      subtitle: `${item.members.length} instances` }, categoryPositions.get(item.id));
      structureEdges.push({ id: `category:${item.id}`, source: section.id, target: item.id, kind: 'member' });
      if (!openCategories.has(item.id)) return;
      const categoryAnchor = positions.get(item.id);
      const categoryAngle = Math.atan2(categoryAnchor.y, categoryAnchor.x);
      const children = item.batches.length ? item.batches : item.members;
      const childPositions = fan(children, categoryAnchor, categoryAngle,
        item.batches.length ? 195 : 155, 2.2);
      children.forEach(child => {
        add(child.members ? { ...child, kind: 'aggregate', count: child.members.length,
          size: 52, expanded: openBatches.has(child.id), parentId: item.id }
          : { ...child, parentId: item.id }, childPositions.get(child.id));
        structureEdges.push({ id: `child:${child.id}`, source: item.id, target: child.id, kind: 'member' });
        if (!child.members || !openBatches.has(child.id)) return;
        const batchAnchor = positions.get(child.id);
        const batchAngle = Math.atan2(batchAnchor.y, batchAnchor.x);
        const leafPositions = fan(child.members, batchAnchor, batchAngle, 150, 2.4);
        child.members.forEach(leaf => {
          add({ ...leaf, parentId: child.id }, leafPositions.get(leaf.id));
          structureEdges.push({ id: `leaf:${leaf.id}`, source: child.id, target: leaf.id, kind: 'member' });
        });
      });
    });
  });
  pinned.forEach(id => {
    if (visible.has(id)) return;
    const path = tree.pathByInstance.get(id);
    const node = model.nodes.find(item => item.id === id);
    if (!node || !path) return;
    const anchor = positions.get(path.batch || path.category) || positions.get(path.section) || { x: 0, y: 0 };
    const index = [...pinned].indexOf(id);
    add({ ...node, parentId: path.batch || path.category || path.section },
      { x: anchor.x + 125, y: anchor.y + index * 75 });
  });
  hidden.forEach(id => { visible.delete(id); positions.delete(id); });

  const representative = id => {
    if (visible.has(id)) return id;
    const path = tree.pathByInstance.get(id);
    if (!path) return null;
    return [path.batch, path.category, path.section].find(candidate => candidate && visible.has(candidate)) || null;
  };
  const dependencyEdges = new Map();
  let visibleOriginalEdges = 0;
  model.edges.filter(edge => edge.kind === 'dependency').forEach(edge => {
    if (hidden.has(edge.source) || hidden.has(edge.target)) return;
    const source = representative(edge.source), target = representative(edge.target);
    if (!source || !target || source === target) return;
    const key = `${source}\u0000${target}`;
    if (!dependencyEdges.has(key)) dependencyEdges.set(key, { id: `aggregate:${key}`, source, target,
      kind: 'dependency', count: 0, bindings: [], original: source === edge.source && target === edge.target });
    const item = dependencyEdges.get(key);
    item.count += edge.bindings?.length || 1;
    if (item.bindings.length < 12) item.bindings.push(...(edge.bindings || []).slice(0, 12 - item.bindings.length));
    if (item.original) visibleOriginalEdges += 1;
  });
  const nodes = [...visible.values()];
  const original = nodes.filter(node => node.kind === 'instance');
  const filtered = state.originalOnly && original.length > 0;
  return { nodes: filtered ? original : nodes,
    edges: filtered ? [...dependencyEdges.values()].filter(edge => edge.original)
      : [...structureEdges.filter(edge => visible.has(edge.source) && visible.has(edge.target)),
        ...dependencyEdges.values()],
    sections: tree.sections, tree, originalCount: original.length, visibleOriginalEdges,
    total: model.nodes.filter(node => node.kind === 'instance').length,
    dependencyTotal: model.edges.filter(edge => edge.kind === 'dependency').length,
    aggregateCount: nodes.filter(node => node.kind === 'section' || node.kind === 'aggregate').length,
  };
}

export { mtNeighbors };
