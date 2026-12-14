// How the Conversations list is laid out: pinned first, then each group by name, then the rest under "Recent".
// A pinned conversation shows under Pinned even when it has a group.
export function groupThreads(threads) {
  const pinned = threads.filter(item => item.pinned);
  const rest = threads.filter(item => !item.pinned);
  const names = [...new Set(rest.map(item => item.folder).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const loose = rest.filter(item => !item.folder);
  const groups = [];
  if (pinned.length) groups.push({ key: 'pinned', label: 'Pinned', items: pinned });
  for (const name of names) groups.push({ key: `folder:${name}`, label: name, folder: name, items: rest.filter(item => item.folder === name) });
  if (loose.length) groups.push({ key: 'recent', label: groups.length ? 'Recent' : '', items: loose });
  return groups;
}

/** Under a conversation's name: how long it is and when it was last used ("3 turns · 2 h ago"), so two of the same name can be told apart. */
export function historyLine(item, now = Date.now()) {
  const turns = Number(item.turns) || 0;
  const at = Date.parse(String(item.updated_at || '').replace(' ', 'T') + (/[zZ]|[+-]\d\d:?\d\d$/.test(item.updated_at || '') ? '' : 'Z'));
  const minutes = Number.isFinite(at) ? Math.max(0, Math.round((now - at) / 60000)) : null;
  const when = minutes == null ? '' : minutes < 1 ? 'just now' : minutes < 60 ? `${minutes} min ago` : minutes < 1440 ? `${Math.round(minutes / 60)} h ago`
    : minutes < 2880 ? 'yesterday' : `${Math.round(minutes / 1440)} days ago`;
  return [turns ? `${turns} turn${turns === 1 ? '' : 's'}` : '', when].filter(Boolean).join(' · ');
}
