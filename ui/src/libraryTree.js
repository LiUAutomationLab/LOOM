const folder = entry => (entry.source_path || '').split('/').slice(0, -1).join('/');
const namespace = entry => (entry.namespace || entry.category || '').split('.').filter(Boolean);
const userFolder = entry => (entry.source_path || '').split('/').slice(0, -1)
  .some(part => ['Sandbox', 'Examples', 'UserClasses', 'User classes', 'Products'].includes(part.replace(/^\d+/, '')));
const userDocument = entry => Boolean(entry.source_binding) || entry.kind === 'Example' || entry.geometry_descriptor?.usage === 'Instance';

export function libraryBranch(entry, entries = []) {
  const user = userFolder(entry) || userDocument(entry)
    || entries.some(other => folder(other) === folder(entry) && userDocument(other));
  const root = user ? 'User classes' : 'MT classes';
  const parts = namespace(entry).filter(part => !['Sandbox', 'Examples', 'UserClasses', 'User classes', 'Products'].includes(part));
  return [root, ...parts];
}
