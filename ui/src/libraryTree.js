export function libraryBranch(entry) {
  const parts = (entry.source_path || '').split('/').slice(0, -1);
  const root = parts.shift();
  const group = root === 'Standard Library' || root === 'User Library' ? root : 'User Library';
  return [group, ...parts.map(part => part.replace(/^\d+/, ''))];
}
