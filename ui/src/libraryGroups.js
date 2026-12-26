// The folders that group projects in the Library (studio_project_groups.py): a list the library keeps, nothing on disk moves. A project in a
// folder is listed there only, whatever its kind; drafts are in no project yet, so in no folder. No React here: tested without a browser.

export const MT_PROJECT_DRAG = 'application/x-mt-project';   // a project dragged onto a folder of the Library
export const groupKey = name => `folder:${name}`;            // how the Library remembers that a folder is open

/** { project: folder name } */
export const groupIndex = groups => Object.fromEntries((groups || []).flatMap(group => group.projects.map(project => [project, group.name])));

/** Whether a project is listed in this section: 'projects', 'samples' or 'drafts' (`own`, from its kind), or a folder ('folder:Name'). */
export function inSection(project, own, section, index) {
  const group = own === 'drafts' ? '' : index[project] || '';
  return group ? section === groupKey(group) : section === own;
}

/** The project a library path is in, '' for the Standard Library. */
export const projectOf = path => /^User Library\/([^/]+)(\/|$)/.exec(path || '')?.[1] || '';

/** A search finds a project by the name of the folder it is in. */
export const groupMatches = (path, needle, index) => Boolean(needle) && (index[projectOf(path)] || '').toLowerCase().includes(needle);

/** The open folders after one was renamed: it stays open under its new name. */
export const renamedKey = (expanded, from, to) => new Set([...expanded].map(key => (key === groupKey(from) ? groupKey(to) : key)));
