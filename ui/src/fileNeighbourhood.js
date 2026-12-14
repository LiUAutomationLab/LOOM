// A file's place in the library: what it uses, what uses it, and the top-level models it ends up in. This is the
// knowledge graph's view of one file; how the file computes is the Nodes view's job, so its internals are not drawn here.
// `links` are the library map's rows: { source_path, target_path, count } meaning source uses target `count` times.

const LIMIT = 18;

function ranked(rows) {
  return rows.sort((a, b) => b.count - a.count || a.entry.name.localeCompare(b.entry.name));
}

export function fileNeighbourhood(entries, links, path, { limit = LIMIT } = {}) {
  const byPath = new Map(entries.map(entry => [entry.source_path, entry]));
  const center = byPath.get(path);
  if (!center) return null;
  const known = row => byPath.get(row) || { source_path: row, name: row.split('/').pop().replace(/\.mt$/, ''), kind: 'File', missing: true };
  const users = new Map();   // target -> [{ source, count }]
  for (const link of links) {
    if (!users.has(link.target_path)) users.set(link.target_path, []);
    users.get(link.target_path).push(link);
  }
  const uses = ranked(links.filter(link => link.source_path === path && link.target_path !== path)
    .map(link => ({ entry: known(link.target_path), count: link.count || 1 })));
  const usedBy = ranked((users.get(path) || []).filter(link => link.source_path !== path)
    .map(link => ({ entry: known(link.source_path), count: link.count || 1 })));
  // Up the chain of users to the models nothing else uses: those are what this file ends up in.
  const direct = new Set(usedBy.map(row => row.entry.source_path));
  const endsIn = new Map(), seen = new Set([path]);
  let frontier = usedBy.map(row => ({ path: row.entry.source_path, via: row.entry.source_path, steps: 1 }));
  while (frontier.length) {
    const next = [];
    for (const step of frontier) {
      if (seen.has(step.path)) continue;
      seen.add(step.path);
      const above = (users.get(step.path) || []).filter(link => link.source_path !== step.path);
      if (!above.length) {
        if (!direct.has(step.path) && !endsIn.has(step.path)) endsIn.set(step.path, { entry: known(step.path), via: step.via, steps: step.steps, count: 0 });
      } else above.forEach(link => next.push({ path: link.source_path, via: step.via, steps: step.steps + 1 }));
    }
    frontier = next;
  }
  const ends = [...endsIn.values()].sort((a, b) => a.steps - b.steps || a.entry.name.localeCompare(b.entry.name));
  const cut = rows => ({ rows: rows.slice(0, limit), more: Math.max(0, rows.length - limit), total: rows.length, all: rows });
  return { center, uses: cut(uses), usedBy: cut(usedBy), endsIn: cut(ends),
    standalone: !uses.length && !usedBy.length };
}

// Columns left to right in the direction things flow: what it uses -> the file -> what uses it -> where it ends up.
const COLUMN = 300, ROW = 82;

export function neighbourhoodLayout(n) {
  if (!n) return { nodes: [], edges: [] };
  const nodes = [], edges = [];
  const column = (rows, x, role, more) => {
    const height = (rows.length + (more ? 1 : 0)) * ROW;
    rows.forEach((row, index) => nodes.push({ id: `${role}:${row.entry.source_path}`, path: row.entry.source_path, role, entry: row.entry,
      count: row.count, steps: row.steps, via: row.via, x, y: index * ROW - height / 2 + ROW / 2 }));
    if (more) nodes.push({ id: `${role}:more`, role, more, x, y: rows.length * ROW - height / 2 + ROW / 2 });
  };
  column(n.uses.rows, -COLUMN, 'uses', n.uses.more);
  nodes.push({ id: 'center', path: n.center.source_path, role: 'center', entry: n.center, x: 0, y: 0 });
  column(n.usedBy.rows, COLUMN, 'usedBy', n.usedBy.more);
  column(n.endsIn.rows, COLUMN * 2, 'endsIn', n.endsIn.more);
  for (const row of n.uses.rows) edges.push({ id: `e:uses:${row.entry.source_path}`, source: `uses:${row.entry.source_path}`, target: 'center', count: row.count, kind: 'use' });
  for (const row of n.usedBy.rows) edges.push({ id: `e:usedBy:${row.entry.source_path}`, source: 'center', target: `usedBy:${row.entry.source_path}`, count: row.count, kind: 'use' });
  const shownUsers = new Set(n.usedBy.rows.map(row => row.entry.source_path));
  for (const row of n.endsIn.rows) edges.push({ id: `e:endsIn:${row.entry.source_path}`, source: shownUsers.has(row.via) ? `usedBy:${row.via}` : 'center',
    target: `endsIn:${row.entry.source_path}`, steps: row.steps, kind: 'reach' });
  return { nodes, edges };
}
