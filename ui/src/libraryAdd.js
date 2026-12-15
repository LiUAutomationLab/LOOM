// A file just created (File > New MT file) added to the library list the window already has, instead of reading the whole list again: the
// list is about 1 MB, and reading it again competed with the new model's first build (it took 0.9 to 1.8 s of the 2.5 to 4.6 s a new file
// took to settle). The server answers the create with the file's row and the folders it made (create_file in studio_server.py).

// `added`: { entry, folders, project, draft }. Returns a new list (the one given is shared by its readers and is not changed), or null when it cannot
// be added here and the list must be read again.
export function withAddedFile(list, added) {
  const entry = added?.entry;
  if (!list || !Array.isArray(list.entries) || !entry?.source_path) return null;
  const byPath = (a, b) => (a.source_path < b.source_path ? -1 : a.source_path > b.source_path ? 1 : 0);
  const entries = [...list.entries.filter(row => row.source_path !== entry.source_path), entry].sort(byPath);
  const folders = [...new Set([...(list.folders || []), ...(added.folders || [])])].sort();
  const project = added.project || entry.project;
  const projects = project && !(list.projects || []).includes(project) ? [...(list.projects || []), project].sort() : list.projects || [];
  const modified = project ? { ...(list.modified || {}), [project]: Date.now() / 1000 } : list.modified || {};
  const tags = added.draft && project ? { ...(list.tags || {}), [project]: 'draft' } : list.tags;
  return { ...list, entries, folders, projects, modified, tags };
}
