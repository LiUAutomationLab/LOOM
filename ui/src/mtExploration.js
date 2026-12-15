const PAGE_SIZE = 6;

const SECTION_LABELS = {
  configuration: 'Parameters', geometry: 'Geometry', engineering: 'Engineering',
  relations: 'Relations', relationships: 'Relationships', constraints: 'Constraints', methodSignature: 'Outputs', naturalLanguage: 'About',
  components: 'Components', algorithm: 'Steps', expressions: 'Expressions (legacy)',
  collections: 'Collections (legacy)', declarations: 'Declarations', contract: 'Contract',
};

export function sectionId(name) { return `section:${name}`; }

export function mtSections(model) {
  const groups = new Map();
  model.nodes.filter(node => node.kind === 'instance').forEach(node => {
    const name = node.element.section || 'other';
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(node);
  });
  const degree = new Map();
  model.edges.filter(edge => edge.kind === 'dependency').forEach(edge => {
    degree.set(edge.source, (degree.get(edge.source) || 0) + 1);
    degree.set(edge.target, (degree.get(edge.target) || 0) + 1);
  });
  return [...groups].sort(([a], [b]) => a.localeCompare(b)).map(([name, nodes]) => ({
    id: sectionId(name), name, label: SECTION_LABELS[name] || name,
    nodes: nodes.sort((a, b) => (degree.get(b.id) || 0) - (degree.get(a.id) || 0) || a.label.localeCompare(b.label)),
  }));
}

export function mtNeighbors(model, id, direction = 'both') {
  const byId = new Map(model.nodes.map(node => [node.id, node]));
  const candidates = new Map();
  model.edges.filter(edge => edge.kind === 'dependency').forEach(edge => {
    if (edge.target === id && direction !== 'consumers') candidates.set(edge.source, byId.get(edge.source));
    if (edge.source === id && direction !== 'inputs') candidates.set(edge.target, byId.get(edge.target));
  });
  return [...candidates.values()].filter(Boolean).sort((a, b) => a.label.localeCompare(b.label));
}

export function mtExploration(model, activePath, state = {}) {
  const sections = mtSections(model);
  const pages = state.pages || {}, expanded = state.expanded || {}, hidden = new Set(state.hidden || []);
  const pinned = new Set(state.pinned || []), direction = state.direction || 'both';
  const fileId = `file:${activePath}`;
  const focus = state.focusOnly && model.nodes.find(node => node.id === state.selected && node.kind === 'instance');
  if (focus) {
    const neighbors = mtNeighbors(model, focus.id, direction).filter(node => !hidden.has(node.id)).slice(0, 12);
    const ids = new Set([focus.id, ...neighbors.map(node => node.id)]);
    const inputs = neighbors.filter(node => model.edges.some(edge => edge.kind === 'dependency' && edge.source === node.id && edge.target === focus.id));
    const consumers = neighbors.filter(node => !inputs.includes(node));
    const positions = new Map([[focus.id, { x: 0, y: 0 }]]);
    inputs.forEach((node, index) => positions.set(node.id, { x: -280, y: (index - (inputs.length - 1) / 2) * 110 }));
    consumers.forEach((node, index) => positions.set(node.id, { x: 280, y: (index - (consumers.length - 1) / 2) * 110 }));
    return { nodes: [focus, ...neighbors].map(node => ({ ...node, position: positions.get(node.id) })),
      edges: model.edges.filter(edge => edge.kind === 'dependency' && ids.has(edge.source) && ids.has(edge.target)),
      sections, visible: ids, pageSize: PAGE_SIZE, total: model.nodes.filter(node => node.kind === 'instance').length,
      focused: true };
  }
  const zoom = state.zoom || 0;
  const center = state.center || { x: 0, y: 0 };
  const automaticSection = zoom >= 0.82 && sections.length ? sections.reduce((nearest, section, index) => {
    const angle = -Math.PI / 2 + 2 * Math.PI * index / sections.length;
    const x = Math.cos(angle) * 175, y = Math.sin(angle) * 175;
    const distance = (x - center.x) ** 2 + (y - center.y) ** 2;
    return !nearest || distance < nearest.distance - 1 || Math.abs(distance - nearest.distance) <= 1 && section.nodes.length > nearest.section.nodes.length
      ? { section, distance } : nearest;
  }, null)?.section : null;
  const automaticCount = zoom >= 1.3 ? Infinity : zoom >= 1.05 ? 24 : zoom >= 0.82 ? PAGE_SIZE : 0;
  const shownPages = Object.fromEntries(sections.map(section => [section.name, Math.max(pages[section.name] || 0,
    automaticSection?.name === section.name ? automaticCount : 0)]));
  const visible = new Set([fileId, ...sections.map(section => section.id)]);
  const pageMembers = new Set();
  sections.forEach(section => section.nodes.slice(0, shownPages[section.name]).forEach(node => {
    visible.add(node.id); pageMembers.add(node.id);
  }));
  pinned.forEach(id => visible.add(id));
  Object.entries(expanded).forEach(([id, count]) => {
    if (!count) return;
    visible.add(id);
    mtNeighbors(model, id, direction).slice(0, count).forEach(node => visible.add(node.id));
  });
  hidden.forEach(id => visible.delete(id));

  const positions = new Map([[fileId, { x: 0, y: 0 }]]);
  sections.forEach((section, index) => {
    const angle = -Math.PI / 2 + 2 * Math.PI * index / sections.length;
    const outward = { x: Math.cos(angle), y: Math.sin(angle) };
    const tangent = { x: -outward.y, y: outward.x };
    const hub = { x: outward.x * 175, y: outward.y * 175 };
    positions.set(section.id, hub);
    section.nodes.filter(node => visible.has(node.id)).forEach((node, number) => {
      if (!pageMembers.has(node.id) && !pinned.has(node.id)) return;
      const row = Math.floor(number / PAGE_SIZE), slot = number % PAGE_SIZE;
      const spread = (slot - (Math.min(PAGE_SIZE, section.nodes.length) - 1) / 2) * 85;
      positions.set(node.id, { x: hub.x + outward.x * (160 + row * 115) + tangent.x * spread,
        y: hub.y + outward.y * (160 + row * 115) + tangent.y * spread });
    });
  });
  Object.entries(expanded).forEach(([id, count]) => {
    if (!count || !visible.has(id)) return;
    const anchor = positions.get(id) || { x: 0, y: 0 };
    mtNeighbors(model, id, direction).slice(0, count).filter(node => visible.has(node.id) && !positions.has(node.id))
      .forEach((node, index) => {
        const dependency = model.edges.find(edge => edge.kind === 'dependency' &&
          (edge.source === id && edge.target === node.id || edge.target === id && edge.source === node.id));
        const sign = dependency?.target === id ? -1 : 1;
        positions.set(node.id, { x: anchor.x + sign * 200, y: anchor.y + (index - (count - 1) / 2) * 85 });
      });
  });
  model.nodes.filter(node => visible.has(node.id) && !positions.has(node.id)).forEach((node, index) => {
    positions.set(node.id, { x: 350, y: index * 100 });
  });
  const nodes = [model.nodes.find(node => node.id === fileId), ...sections.map(section => ({
    id: section.id, kind: 'section', label: section.label, subtitle: `${section.nodes.length} instances`,
    count: section.nodes.length, section: section.name, size: 76,
  })), ...model.nodes.filter(node => node.kind === 'instance' && visible.has(node.id))].filter(Boolean)
    .map(node => ({ ...node, position: positions.get(node.id) }));
  const ids = new Set(nodes.map(node => node.id));
  const edges = [
    ...sections.map(section => ({ id: `section-link:${section.id}`, source: fileId, target: section.id, kind: 'section' })),
    ...sections.flatMap(section => section.nodes.filter(node => zoom < 1.3 && pageMembers.has(node.id) && ids.has(node.id))
      .map(node => ({ id: `section-member:${node.id}`, source: section.id, target: node.id, kind: 'member' }))),
    ...model.edges.filter(edge => edge.kind === 'dependency' && ids.has(edge.source) && ids.has(edge.target) &&
      (state.showAllLinks || expanded[edge.source] || expanded[edge.target] || state.selected === edge.source || state.selected === edge.target)),
  ];
  return { nodes, edges, sections, visible, shownPages, automaticSection: automaticSection?.name,
    pageSize: PAGE_SIZE, total: model.nodes.filter(node => node.kind === 'instance').length };
}
