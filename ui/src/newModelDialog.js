// The New MT file dialog's choices that do not need React: where a new model goes when the dialog opens.

// The User Library project a file is in ("User Library/Gears/Spur.mt" is in Gears), when it is one of `projects`; else ''.
export function projectOfFile(path, projects = []) {
  const name = /^User Library\/([^/]+)\/.+\.mt$/.exec(path || '')?.[1];
  return name && projects.includes(name) ? name : '';
}

// The destination the dialog opens on: the open file's project, so the new model sits beside it; the last one chosen only when no file of a
// project is open (hand build item 29: it opened on NewModel, left from an earlier new file, while a practice file was open).
// With neither, or with a draft open, the new file is a draft (studio_drafts.py): `projects` holds no drafts.
export const DRAFTS = ':drafts';   // the dialog's choice for it: no project can have this name
export const startProject = (sourcePath, projects, lastChosen = '') => projectOfFile(sourcePath, projects) || lastChosen || DRAFTS;
