// Layered layout for the MT body graph: nodes flow left to right by dependency, wires cross as little as a few
// ordering sweeps can manage, and a layer taller than the picture wraps into extra columns instead of making one
// endless strip. Layout is derived only; it never changes MT (saved positions from the source win over it).

const GAP_X = 110, GAP_Y = 44, GROUP_GAP = 36, BAND_GAP = 120, SCREEN = 1.8;   // SCREEN: the width/height a layout aims for

// Auto groups: modules whose names start with the same camel-case word (rearWheel, rearAxle, rearMate -> "rear";
// fork, forkFrame, forkMate -> "fork"). Two or more members make a group.
export function stemOf(symbol = '') {
  const match = String(symbol).match(/^[a-z]+|^[A-Z][a-z]*/);
  return match && match[0].length >= 3 ? match[0].toLowerCase() : null;
}

export function autoGroups(nodes) {
  const members = new Map();
  for (const node of nodes) {
    if (node.kind !== 'Module' && node.kind !== 'RepeatedModule') continue;
    const stem = stemOf(node.instance_symbol || node.label);
    if (!stem) continue;
    if (!members.has(stem)) members.set(stem, []);
    members.get(stem).push(node.id);
  }
  return [...members].filter(([, ids]) => ids.length >= 2).map(([stem, ids]) => ({ id: 'group:' + stem, label: stem, members: ids }));
}

function layers(nodes, edges) {
  const ids = new Set(nodes.map(n => n.id)), incoming = new Map(nodes.map(n => [n.id, []]));
  for (const e of edges) if (ids.has(e.source) && ids.has(e.target) && e.source !== e.target) incoming.get(e.target).push(e.source);
  const level = new Map(), visiting = new Set();
  const rank = id => {
    if (level.has(id)) return level.get(id);
    if (visiting.has(id)) return 0;    // a cycle in a projection: break it here
    visiting.add(id);
    const value = incoming.get(id).length ? 1 + Math.max(...incoming.get(id).map(rank)) : 0;
    visiting.delete(id);
    level.set(id, value);
    return value;
  };
  nodes.forEach(n => rank(n.id));
  // Declared outputs sit in the last column, after everything that feeds them.
  const last = Math.max(0, ...level.values());
  nodes.filter(n => n.kind === 'LanguageOutputs').forEach(n => level.set(n.id, Math.max(level.get(n.id), last)));
  return level;
}

export function layeredLayout(nodes, edges, sizes = {}, { compact = false, groups = [], hubs = [] } = {}) {
  if (!nodes.length) return {};
  const fallback = { width: compact ? 215 : 230, height: compact ? 150 : 300 };
  const size = id => sizes[id] || fallback;
  const hub = new Set(hubs);
  const level = layers(nodes, edges);
  const groupOf = new Map(groups.flatMap(g => g.members.map(id => [id, g.id])));
  const columns = [];
  nodes.forEach((n, index) => { const l = level.get(n.id); (columns[l] ||= []).push({ id: n.id, index }); });
  // Barycentre ordering. Hub wires (the class inputs reach almost everything) carry no ordering information.
  const neighbours = new Map(nodes.map(n => [n.id, { up: [], down: [] }]));
  for (const e of edges) {
    if (hub.has(e.source) || !neighbours.has(e.source) || !neighbours.has(e.target)) continue;
    neighbours.get(e.target).up.push(e.source);
    neighbours.get(e.source).down.push(e.target);
  }
  const order = new Map();
  const renumber = () => columns.forEach(col => col?.forEach((row, i) => order.set(row.id, i / Math.max(1, col.length - 1))));
  renumber();
  const sweep = (direction) => {
    const sequence = direction === 'down' ? columns : [...columns].reverse();
    for (const col of sequence) {
      if (!col) continue;
      for (const row of col) {
        const near = neighbours.get(row.id)[direction === 'down' ? 'up' : 'down'];
        row.bary = near.length ? near.reduce((sum, id) => sum + order.get(id), 0) / near.length : order.get(row.id);
      }
      // Members of a group stay together: sort by the group's mean first.
      const groupMean = new Map();
      for (const row of col) {
        const g = groupOf.get(row.id);
        if (g) groupMean.set(g, [...(groupMean.get(g) || []), row.bary]);
      }
      const key = row => { const g = groupOf.get(row.id); return g ? groupMean.get(g).reduce((a, b) => a + b, 0) / groupMean.get(g).length : row.bary; };
      col.sort((a, b) => key(a) - key(b) || String(groupOf.get(a.id) || '').localeCompare(String(groupOf.get(b.id) || '')) || a.bary - b.bary || a.index - b.index);
      col.forEach((row, i) => order.set(row.id, i / Math.max(1, col.length - 1)));
    }
  };
  for (let i = 0; i < 4; i += 1) { sweep('down'); sweep('up'); }
  // A column taller than the target height wraps into extra columns beside it.
  const area = nodes.reduce((sum, n) => sum + size(n.id).width * size(n.id).height, 0);
  const tallest = Math.max(...nodes.map(n => size(n.id).height));
  const limit = Math.max(tallest, Math.sqrt(area) * 1.1);
  // Blocks: one per (sub-)column, its cards at local positions.
  const blocks = [];
  for (const col of columns) {
    if (!col?.length) continue;
    let block = null, y = 0, previousGroup;
    const open = () => { block = { items: [], width: 0, height: 0 }; blocks.push(block); y = 0; previousGroup = undefined; };
    open();
    for (const row of col) {
      const { width: w, height: h } = size(row.id), group = groupOf.get(row.id);
      if (y > 0 && y + h > limit) open();
      if (y > 0 && group !== previousGroup) y += GROUP_GAP;
      block.items.push({ id: row.id, y });
      block.height = y + h;
      y += h + GAP_Y;
      block.width = Math.max(block.width, w);
      previousGroup = group;
    }
  }
  // Bands: blocks are packed left to right and wrap onto a new band below, like words into lines. A long chain (a
  // list built by twenty appends in a row) would otherwise be one row twenty columns wide. The band width is the one
  // whose whole picture comes nearest a wide screen's shape; a layout that is not too wide stays one band.
  const pack = width => {
    const bands = [];
    let band = null;
    for (const block of blocks) {
      if (!band || band.width > 0 && band.width + GAP_X + block.width > width) { band = { blocks: [], width: 0, height: 0 }; bands.push(band); }
      band.width += (band.blocks.length ? GAP_X : 0) + block.width;
      band.height = Math.max(band.height, block.height);
      band.blocks.push(block);
    }
    return bands;
  };
  const shape = bands => {
    const w = Math.max(...bands.map(b => b.width)), h = bands.reduce((sum, b) => sum + b.height, 0) + BAND_GAP * (bands.length - 1);
    return Math.abs(Math.log((w / h) / SCREEN));
  };
  let best = pack(Infinity);
  if (blocks.length > 2) {
    const widest = Math.max(...blocks.map(b => b.width));
    let edge = 0;
    for (const block of blocks) {   // every place a band could end is a candidate width
      edge += (edge ? GAP_X : 0) + block.width;
      if (edge < widest) continue;
      const bands = pack(edge);
      if (shape(bands) < shape(best) - 0.05) best = bands;
    }
  }
  const positions = {};
  let top = 0;
  best.forEach((band, bandIndex) => {
    let x = 0;
    for (const block of band.blocks) {
      for (const item of block.items) positions[item.id] = { x, y: top + item.y, band: bandIndex };
      x += block.width + GAP_X;
    }
    top += band.height + BAND_GAP;
  });
  return positions;
}

// The frames drawn behind a group: one per column the group occupies (members in different dependency layers sit in
// different columns, and one box around them all would cover the cards between). Each frame boxes its members with room
// for a title; only the first carries the group's name and count.
export function groupFrames(groups, positions, sizes, hidden = new Set()) {
  const frames = [];
  for (const group of groups) {
    const shown = group.members.filter(id => positions[id] && !hidden.has(id));
    const columns = new Map();
    for (const id of shown) {
      const x = positions[id].x + '|' + (positions[id].band ?? 0);   // a column of one band
      if (!columns.has(x)) columns.set(x, []);
      columns.get(x).push(id);
    }
    [...columns.keys()].sort((a, b) => parseFloat(a) - parseFloat(b)).forEach((x, index) => {
      const boxes = columns.get(x).map(id => ({ ...positions[id], ...(sizes[id] || { width: 230, height: 150 }) }));
      const left = Math.min(...boxes.map(b => b.x)) - 12, top = Math.min(...boxes.map(b => b.y)) - 30;
      const right = Math.max(...boxes.map(b => b.x + b.width)) + 12, bottom = Math.max(...boxes.map(b => b.y + b.height)) + 12;
      frames.push({ ...group, id: index ? group.id + '#' + index : group.id, group: group.id, first: index === 0, columns: columns.size,
        x: left, y: top, width: right - left, height: bottom - top });
    });
  }
  return frames;
}

// A collapsed group is one card: wires to and from its members go to that card, wires inside it disappear.
export function collapseGroups(edges, groups, collapsed) {
  const alias = new Map();
  groups.filter(g => collapsed.has(g.id)).forEach(g => g.members.forEach(id => alias.set(id, g.id)));
  if (!alias.size) return edges;
  const seen = new Set(), result = [];
  for (const edge of edges) {
    const source = alias.get(edge.source) || edge.source, target = alias.get(edge.target) || edge.target;
    if (source === target) continue;
    const mapped = { ...edge, source, target, source_port: alias.has(edge.source) ? '@group' : edge.source_port,
      target_port: alias.has(edge.target) ? '@group' : edge.target_port, grouped: alias.has(edge.source) || alias.has(edge.target) };
    const key = [mapped.source, mapped.source_port, mapped.target, mapped.target_port].join('|');
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(mapped);
  }
  return result;
}

// Search: nodes whose name, class or symbol contains every word typed.
export function searchNodes(nodes, query, limit = 8) {
  const words = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const text = n => [n.label, n.class_name, n.instance_symbol, n.kind, n.expression].filter(Boolean).join(' ').toLowerCase();
  return nodes.filter(n => words.every(w => text(n).includes(w)))
    .sort((a, b) => Number(!String(a.label).toLowerCase().startsWith(words[0])) - Number(!String(b.label).toLowerCase().startsWith(words[0])))
    .slice(0, limit);
}
