import { groupFor } from './knowledgeGraphModel.js';

const BATCH_SIZE = 10;
const CATEGORY_PAGE_SIZE = 6;

export const groupId = name => `group:${name}`;
export const categoryId = (group, name) => `category:${group}:${name}`;
export const pageId = group => `category-page:${group}`;
export const batchId = (group, category, index) => `batch:${group}:${category}:${index}`;
export const classId = entry => `class:${entry.source_path}`;

function categoryFor(entry) {
  return entry.kind === 'Method' && entry.method_signature?.output?.type
    ? entry.method_signature.output.type : entry.kind;
}

function ring(items, center, xRadius, yRadius, start = -Math.PI / 2, spread = Math.PI * 2) {
  return new Map(items.map((item, index) => {
    const angle = angleFor(index, items.length, start, spread);
    return [item.id, { x: center.x + Math.cos(angle) * xRadius,
      y: center.y + Math.sin(angle) * yRadius }];
  }));
}

function angleFor(index, length, start, spread) {
  return start + (spread === Math.PI * 2 ? index / Math.max(1, length)
    : (index - (length - 1) / 2) / Math.max(1, length - 1)) * spread;
}

export function aggregateLibrary(entries, links, state = {}) {
  const groups = new Map();
  entries.forEach(entry => {
    const name = groupFor(entry);
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(entry);
  });
  const groupNames = [...groups.keys()].sort();
  const openGroups = new Set(state.openGroups || (state.group ? [state.group] : []));
  const openCategories = new Set(state.openCategories ||
    (state.group && state.category ? [categoryId(state.group, state.category)] : []));
  const openPages = new Set(state.openPages || []);
  const openBatches = new Set(state.openBatches ||
    (state.group && state.category && state.batch ? [state.batch] : []));
  const byPath = new Map(entries.map(entry => [entry.source_path, entry]));
  const nodes = [], edges = [], visible = new Set(), categoryNames = new Map();
  const add = node => { nodes.push(node); visible.add(node.id); };
  const connect = (source, target, count) => edges.push({ id: `member:${target}`,
    source, target, kind: 'membership', count });

  const groupNodes = groupNames.map(name => ({ id: groupId(name), kind: 'group',
    label: name.split('/').at(-1), group: name, count: groups.get(name).length,
    expanded: openGroups.has(name) }));
  const groupPositions = ring(groupNodes, { x: 0, y: 0 },
    Math.max(230, groupNodes.length * 39), Math.max(170, groupNodes.length * 28));
  groupNodes.forEach(node => add({ ...node, position: groupPositions.get(node.id) }));

  groupNames.forEach(group => {
    if (!openGroups.has(group)) return;
    const members = groups.get(group);
    const categories = new Map();
    members.forEach(entry => {
      const name = categoryFor(entry);
      if (!categories.has(name)) categories.set(name, []);
      categories.get(name).push(entry);
    });
    const names = [...categories.keys()].sort((a, b) =>
      categories.get(b).length - categories.get(a).length || a.localeCompare(b));
    categoryNames.set(group, names);
    const hidden = names.slice(CATEGORY_PAGE_SIZE);
    const page = pageId(group);
    const pageOpen = openPages.has(page) || hidden.some(name => openCategories.has(categoryId(group, name)));
    const firstNodes = names.slice(0, CATEGORY_PAGE_SIZE).map(name => ({
      id: categoryId(group, name), kind: 'category', label: name, group,
      count: categories.get(name).length, expanded: openCategories.has(categoryId(group, name)),
      parentId: groupId(group),
    }));
    if (hidden.length) firstNodes.push({ id: page, kind: 'category-page', label: 'Other types',
      group, count: hidden.reduce((sum, name) => sum + categories.get(name).length, 0),
      expanded: pageOpen, parentId: groupId(group) });
    const root = groupPositions.get(groupId(group));
    const outward = Math.atan2(root.y, root.x) || -Math.PI / 2;
    const firstPositions = ring(firstNodes, root, 195, 155, outward, Math.PI * 1.25);
    firstNodes.forEach(node => {
      add({ ...node, position: firstPositions.get(node.id) });
      connect(groupId(group), node.id, node.count);
    });
    const extraNodes = pageOpen ? hidden.map(name => ({ id: categoryId(group, name),
      kind: 'category', label: name, group, count: categories.get(name).length,
      expanded: openCategories.has(categoryId(group, name)), parentId: page })) : [];
    const extraPositions = ring(extraNodes, firstPositions.get(page) || root,
      155, 135, outward, Math.PI * 1.2);
    extraNodes.forEach(node => {
      add({ ...node, position: extraPositions.get(node.id) });
      connect(page, node.id, node.count);
    });

    [...firstNodes, ...extraNodes].filter(node => node.kind === 'category' && node.expanded).forEach(parent => {
      const categoryEntries = [...categories.get(parent.label)]
        .sort((a, b) => a.source_path.localeCompare(b.source_path));
      const batches = categoryEntries.length > BATCH_SIZE
        ? Array.from({ length: Math.ceil(categoryEntries.length / BATCH_SIZE) }, (_, index) => ({
          id: batchId(group, parent.label, index), kind: 'batch', group, category: parent.label,
          label: `${parent.label} ${index * BATCH_SIZE + 1}-${Math.min(categoryEntries.length, (index + 1) * BATCH_SIZE)}`,
          count: Math.min(BATCH_SIZE, categoryEntries.length - index * BATCH_SIZE),
          expanded: openBatches.has(batchId(group, parent.label, index)), parentId: parent.id,
          entries: categoryEntries.slice(index * BATCH_SIZE, (index + 1) * BATCH_SIZE),
        })) : [];
      const children = batches.length ? batches : categoryEntries.map(entry => ({
        id: classId(entry), kind: 'class', label: entry.name, entry, group, parentId: parent.id,
      }));
      const center = nodes.find(node => node.id === parent.id).position;
      const direction = Math.atan2(center.y - root.y, center.x - root.x);
      const childPositions = ring(children, center, Math.max(135, children.length * 25),
        Math.max(115, children.length * 22), direction, Math.PI * 1.35);
      children.forEach(node => {
        add({ ...node, position: childPositions.get(node.id) });
        connect(parent.id, node.id, node.count || 1);
      });
      batches.filter(node => node.expanded).forEach(batch => {
        const leaves = batch.entries.map(entry => ({ id: classId(entry), kind: 'class',
          label: entry.name, entry, group, parentId: batch.id }));
        const anchor = nodes.find(node => node.id === batch.id).position;
        const leafPositions = ring(leaves, anchor, 180, 160,
          Math.atan2(anchor.y - center.y, anchor.x - center.x), Math.PI * 1.5);
        leaves.forEach(node => {
          add({ ...node, position: leafPositions.get(node.id) });
          connect(batch.id, node.id, 1);
        });
      });
    });
  });

  const representative = entry => {
    const group = groupFor(entry), category = categoryFor(entry);
    if (visible.has(classId(entry))) return classId(entry);
    const siblings = groups.get(group).filter(item => categoryFor(item) === category)
      .sort((a, b) => a.source_path.localeCompare(b.source_path));
    const index = siblings.findIndex(item => item.source_path === entry.source_path);
    const batch = batchId(group, category, Math.floor(index / BATCH_SIZE));
    if (visible.has(batch)) return batch;
    if (visible.has(categoryId(group, category))) return categoryId(group, category);
    if (visible.has(pageId(group))) return pageId(group);
    return groupId(group);
  };
  const references = new Map();
  links.forEach(link => {
    const sourceEntry = byPath.get(link.source_path), targetEntry = byPath.get(link.target_path);
    if (!sourceEntry || !targetEntry) return;
    const source = representative(sourceEntry), target = representative(targetEntry);
    if (source === target || !visible.has(source) || !visible.has(target)) return;
    const key = `${source}\u0000${target}`;
    if (!references.has(key)) references.set(key, { id: `use:${key}`, source, target,
      kind: 'use', count: 0 });
    references.get(key).count += link.count || 1;
  });
  const originalCount = nodes.filter(node => node.kind === 'class').length;
  const originalOnly = state.originalOnly && originalCount > 0;
  return { nodes: originalOnly ? nodes.filter(node => node.kind === 'class') : nodes,
    edges: originalOnly ? [...references.values()].filter(edge =>
      edge.source.startsWith('class:') && edge.target.startsWith('class:'))
      : [...edges, ...references.values()],
    total: entries.length, originalCount, aggregateCount: nodes.length - originalCount,
    referenceCount: links.filter(link => byPath.has(link.source_path) && byPath.has(link.target_path)).length,
    groupNames, categoryNames,
  };
}
