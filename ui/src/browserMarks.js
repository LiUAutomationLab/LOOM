// What the Browser keeps in the MT file besides folders (server: studio_document.py, commands document.favourites.set / tags.set / binder.set):
// favourites (starred rows), tags (free keywords on features) and the design binder (notes, links, file paths). Pure helpers, tested in test-browser-marks.mjs.

// ---- favourites: entries are "module:Name" (a feature or sketch row) or "body:Key" (a body row)
export const favouriteKey = (kind, name) => `${kind}:${name}`;
export const isFavourite = (favourites, kind, name) => (favourites || []).includes(favouriteKey(kind, name));
export function toggleFavourite(favourites, kind, name) {
  const key = favouriteKey(kind, name), list = (favourites || []).filter(Boolean);
  return list.includes(key) ? list.filter(entry => entry !== key) : [...list, key];
}
// The starred rows that still exist, in the order they were starred: [{ kind, name, label, class? }]. A feature or body that is gone is left out.
export function favouriteRows(favourites, modules, bodies) {
  const byModule = new Map((modules || []).map(module => [module.name, module])), byBody = new Map((bodies || []).map(body => [body.key, body]));
  const rows = [];
  for (const entry of favourites || []) {
    const at = entry.indexOf(':'), kind = entry.slice(0, at), name = entry.slice(at + 1);
    if (kind === 'module' && byModule.has(name)) rows.push({ kind, name, label: name, class: byModule.get(name).class });
    else if (kind === 'body' && byBody.has(name)) rows.push({ kind, name, label: byBody.get(name).label || name });
  }
  return rows;
}
// A feature was renamed: its star follows.
export const renameFavourite = (favourites, from, to) => (favourites || []).map(entry => entry === favouriteKey('module', from) ? favouriteKey('module', to) : entry);

// ---- tags: { moduleName: [tag, ...] }; a tag is one word
export const MAX_TAG = 40;
// What a typed tag box means: words split on spaces and commas, no quotes, bars or backslashes, at most 40 characters each, without repeats (case aside).
export function parseTags(text) {
  const seen = new Set(), tags = [];
  for (const word of String(text || '').split(/[\s,]+/)) {
    const tag = word.replace(/["\\|\u0000-\u001f]/g, '').slice(0, MAX_TAG);
    if (tag && !seen.has(tag.toLowerCase())) { seen.add(tag.toLowerCase()); tags.push(tag); }
  }
  return tags;
}
export const tagsOf = (tags, name) => (tags && tags[name]) || [];
// The whole tag map after a feature's tags are replaced (an empty list removes the entry).
export function withTags(tags, name, list) {
  const next = { ...(tags || {}) };
  if (list.length) next[name] = list; else delete next[name];
  return next;
}
export function renameTagged(tags, from, to) {
  if (!tags || !(from in tags)) return tags || {};
  const { [from]: moved, ...rest } = tags;
  return { ...rest, [to]: moved };
}
// Every tag in use with how many features carry it, most used first, then alphabetical: the "tags already used" list.
export function tagCounts(tags) {
  const counts = new Map();
  for (const list of Object.values(tags || {})) for (const tag of list) counts.set(tag.toLowerCase(), { tag: (counts.get(tag.toLowerCase())?.tag) || tag, count: (counts.get(tag.toLowerCase())?.count || 0) + 1 });
  return [...counts.values()].sort((a, b) => b.count - a.count || a.tag.localeCompare(b.tag));
}

// ---- design binder: [{ kind: 'note' | 'link' | 'file', title, target }]
export const BINDER_KINDS = ['note', 'link', 'file'];
const WEB = /^(https?:\/\/|mailto:)/i;
// A binder entry from what was typed: a note is its text; a link or file also has a target. Returns { entry } or { error }.
export function binderEntry(kind, title, target = '') {
  const text = String(title || '').replace(/\s+/g, ' ').trim(), where = String(target || '').trim();
  if (!BINDER_KINDS.includes(kind)) return { error: 'A binder entry is a note, link or file' };
  if (!text) return { error: 'Write the note or a title first' };
  if (text.length > 2000) return { error: 'Keep it under 2000 characters' };
  if (kind === 'link' && !WEB.test(where)) return { error: 'A link starts with http:// or https://' };
  if (kind === 'file' && !where) return { error: 'Give the file path' };
  return { entry: { kind, title: text, target: kind === 'note' ? '' : where } };
}
export const addBinderEntry = (entries, entry) => [...(entries || []), entry];
export const removeBinderEntry = (entries, index) => (entries || []).filter((_, at) => at !== index);
export const replaceBinderEntry = (entries, index, entry) => (entries || []).map((row, at) => at === index ? entry : row);
// A link opens in the browser; a note or a file path has nothing to open from here (the file path is shown and copied).
export const openableLink = entry => entry.kind === 'link' && WEB.test(entry.target);
export const binderLabel = entry => entry.kind === 'note' ? entry.title : `${entry.title} · ${entry.target}`;

// ---- right-click menu rows (SceneMenu items): the star for a feature or body, and Tag... for a feature
export function favouriteItem(favourites, kind, name) {
  const on = isFavourite(favourites, kind, name);
  return { id: 'favourite', label: on ? 'Remove from Favorites' : 'Add to Favorites', icon: 'Star', run: { type: 'command', command: 'document.favourites.set', params: { favourites: toggleFavourite(favourites, kind, name) } } };
}
export const tagItems = (name, tags) => {
  const has = tagsOf(tags, name).length > 0;
  return [{ id: 'tag', label: has ? 'Tags…' : 'Tag…', icon: 'Tag', run: { type: 'module', action: 'tag', name } },
    ...(has ? [{ id: 'untag', label: 'Remove tags', icon: 'Tag', run: { type: 'command', command: 'document.tags.set', params: { tags: withTags(tags, name, []) } } }] : [])];
};
