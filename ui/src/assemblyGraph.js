// The assembly tree of the knowledge graph: the main assembly at the left, what each level holds to its right (AssemblyTreeView.jsx draws it).
// `parts` is the server's (mtstudio/studio/library_structure.py): { path: { name, kind, uses: [{ path, count }] } }; a count is how many ONE of the assembly holds.

export const COLUMN = 270, ROW = 38;

/** How each kind of item looks. A new kind needs a line here and its rule in library_structure._item. `one`: one item in the assembly above it, folded at first. */
export const KINDS = {
  assembly: { icon: 'stack-2', label: 'Assembly' },
  welded: { icon: 'stack-2', label: 'Welded assembly', one: true },
  part: { icon: 'box', label: 'Part' },
};

const times = (a, b) => a === null || b === null ? null : a * b;

/** The items to draw, top down: { key, path, kind, name, parent, depth, count, total, more, open }. `total` is how many the whole product holds along
    this branch. `closed` has the keys that are folded; an assembly inside itself is not followed. */
export function treeItems({ main, parts }, closed = new Set()) {
  const items = [];
  const add = (path, count, above, from) => {
    const key = [...above, path].join('|'), part = parts[path] || {}, uses = above.includes(path) ? [] : part.uses || [], more = uses.length > 0;
    const item = { key, path, kind: part.kind || 'part', name: part.name || path.split('/').pop().replace(/\.mt$/, ''), parent: from?.key || null, depth: above.length,
      count, total: from ? times(from.total, count) : count, more, open: more && !closed.has(key) };
    items.push(item);
    if (item.open) uses.forEach(use => add(use.path, use.count, [...above, path], item));
  };
  if (main) add(main, 1, [], null);
  return items;
}

/** The assemblies that hold something, below the main one: what "Fold to the top level" folds. */
export const foldable = found => treeItems(found).filter(item => item.more && item.parent).map(item => item.key);

/** What is folded before anyone folds or shows anything: the items that are one item, however many parts they are made of. */
export const foldedAtFirst = found => treeItems(found).filter(item => item.more && item.parent && KINDS[item.kind]?.one).map(item => item.key);

/** { key: { x, y } }: one row for each item that shows nothing below it, and an assembly level with the middle of what it holds. */
export function treePlaces(items) {
  const below = new Map(items.map(item => [item.key, []])), places = {};
  items.forEach(item => { if (item.parent) below.get(item.parent).push(item.key); });
  let row = 0;
  items.forEach(item => { if (!below.get(item.key).length) places[item.key] = { x: item.depth * COLUMN, y: row++ * ROW }; });
  [...items].reverse().forEach(item => {
    const held = below.get(item.key);
    if (held.length) places[item.key] = { x: item.depth * COLUMN, y: (places[held[0]].y + places[held.at(-1)].y) / 2 };
  });
  return places;
}
