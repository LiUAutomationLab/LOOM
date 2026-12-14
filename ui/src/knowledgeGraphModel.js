export function groupFor(entry) {
  return entry.library_group === 'Standard Library'
    ? `Standard Library/${entry.category}`
    : `User Library/${entry.project || 'Unsorted'}`;
}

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
  return { mode: 'groups', groups: groups.map(([group, items]) => ({ group, count: items.length })),
    links: [...connections].map(([key, count]) => {
      const [source, target] = key.split('\u0000');
      return { source, target, count };
    }), total: groups.length };
}
