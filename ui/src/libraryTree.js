export function libraryBranch(entry) {
  const parts = (entry.source_path || '').split('/').slice(0, -1);
  const root = parts.shift();
  const group = root === 'Standard Library' || root === 'User Library' ? root : 'User Library';
  return [group, ...parts.map(part => part.replace(/^\d+/, ''))];
}

export function canonicalSourcePath(path, projects=[]) {
  const parts=path.split('/');
  if(parts[0]!=='User Library'||parts.length<3||projects.some(p=>p.name===parts[1]))return path;
  const matches=projects.filter(p=>(p.path_aliases||[]).includes(parts[1]));
  return matches.length===1?[parts[0],matches[0].name,...parts.slice(2)].join('/'):path;
}
