// What the Browser keeps selected when the features change under it. A feature that was renamed is followed to its new name; one that was deleted (or undone away)
// is dropped, so the selection never names a feature that is not there (the menu counted ghosts, and F2 and the keys found nothing after a rename). Pure (test-browser-selection.mjs).

// `renames` is { oldName: newName } for renames in flight. Returns { selected, picked } with the same Set when nothing changed.
export function pruneSelection({ selected, picked }, names, renames = {}) {
  const known = names instanceof Set ? names : new Set(names);
  const follow = name => (known.has(name) ? name : (renames[name] && known.has(renames[name]) ? renames[name] : null));
  const nextSelected = selected ? (follow(selected) || '') : '';
  const kept = [...picked].map(follow).filter(Boolean);
  const same = kept.length === picked.size && kept.every(name => picked.has(name));
  return { selected: nextSelected, picked: same ? picked : new Set(kept) };
}

// The features between two rows of the list as it is drawn (`order`: the visible rows, top to bottom), both ends included. An end that is not drawn
// (a filter hid it, its folder is closed) gives just the clicked row, never a range through rows nobody sees.
export function rangeBetween(order, from, to) {
  const a = order.indexOf(from), b = order.indexOf(to);
  if (b < 0) return [];
  if (a < 0) return [to];
  return order.slice(Math.min(a, b), Math.max(a, b) + 1);
}
