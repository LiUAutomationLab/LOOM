// The folders of a project that hold models, as the server has them (mtstudio/studio/project_places.py makes the new ones).
const NEW = ['Assemblies', 'Parts/Made', 'Parts/Bought', 'Parts/Fasteners'];
const NOT_FOR_MODELS = new Set(['harness', 'studies', 'presentations', 'pictures', 'reference', 'documents', 'drawings', 'stations']);

/** Can a model stand in this folder of a project ('' is its top)? */
export const holdsModels = folder => !NOT_FOR_MODELS.has(folder.split('/')[0].toLowerCase());

/** Where a file at `path` can go in its own project: its top, the folders that are there, and the new layout's own when the project has no library folder. */
export function foldersFor(path, folders) {
  const at = path.split('/').slice(2, -1).join('/'), have = new Set(folders.map(name => name.toLowerCase()));
  const made = have.has('library') ? [] : NEW.filter(name => !have.has(name.toLowerCase()));
  return ['', ...[...folders, ...made].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }))].filter(name => name !== at && holdsModels(name));
}
