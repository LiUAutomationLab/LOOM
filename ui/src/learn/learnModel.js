// Pure helpers for the Learn panel: progress that survives a restart, the steps of a tutorial page, and the Git commands
// shown on the GitHub page. Nothing here touches the DOM or the network, so test-learn.mjs covers it.

const KEY = 'mt-learn.v1';
const EMPTY = { done: {}, last: null, git: { user: '', project: 'my-MT', host: 'github.com' } };

export function readProgress(storage) {
  try {
    const saved = JSON.parse(storage?.getItem(KEY) || 'null');
    if (!saved || typeof saved !== 'object') return structuredClone(EMPTY);
    return { done: saved.done && typeof saved.done === 'object' ? saved.done : {}, last: typeof saved.last === 'string' ? saved.last : null, git: { ...EMPTY.git, ...(saved.git || {}) } };
  } catch { return structuredClone(EMPTY); }
}

export function saveProgress(storage, progress) {
  try { storage?.setItem(KEY, JSON.stringify(progress)); } catch { /* private window: progress lasts for this visit only */ }
}

export function toggleStep(progress, tutorial, step) {
  const before = progress.done[tutorial] || [];
  const after = before.includes(step) ? before.filter(id => id !== step) : [...before, step];
  return { ...progress, done: { ...progress.done, [tutorial]: after } };
}

export const resetTutorial = (progress, tutorial) => ({ ...progress, done: { ...progress.done, [tutorial]: [] } });

// The ids of the numbered steps of a tutorial page: <ol class="steps"><li id="..."> in the order written.
export function stepIds(html) {
  const list = /<ol class="steps">([\s\S]*)<\/ol>/.exec(html);
  return list ? [...list[1].matchAll(/^<li id="([\w-]+)">/gm)].map(match => match[1]) : [];
}

export function tutorialProgress(progress, tutorial, steps) {
  const done = (progress.done[tutorial] || []).filter(id => steps.includes(id)).length;
  return { done, total: steps.length, complete: steps.length > 0 && done === steps.length, started: done > 0 };
}

// The line above a tutorial's title. It said "Fuselage tutorial 12 of 13" on every page, the bent bracket and the moulded tray too.
export const tutorialEyebrow = (tutorial, tutorials) => `Tutorial ${tutorial.number} of ${Math.max(...tutorials.map(item => item.number))} · ${tutorial.time}`;

// The tutorial to offer next: the one last read if it is unfinished, otherwise the first unfinished one.
export function nextTutorial(progress, tutorials) {
  const open = tutorials.filter(item => !item.soon && !tutorialProgress(progress, item.id, item.steps).complete);
  return open.find(item => item.id === progress.last) || open[0] || null;
}

// ---- GitHub page ----
const USER = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,254}$/, PROJECT = /^[A-Za-z0-9_][A-Za-z0-9_. -]{0,254}$/, HOST = /^[A-Za-z0-9.-]+$/;

export function gitProblems({ user, project, host }) {
  const out = [];
  if (!user) out.push('Type your GitHub user name.');
  else if (!USER.test(user)) out.push('A user name has letters, digits, dots, dashes and underscores only.');
  if (!project) out.push('Type the name of the repository you created on GitHub.');
  else if (!PROJECT.test(project)) out.push('A project name has letters, digits, spaces, dots, dashes and underscores only.');
  if (!HOST.test(host || '')) out.push('The GitHub address is not valid.');
  return out;
}

// GitHub turns the project name into the last part of the address: lower case stays as typed, spaces become dashes.
export const projectSlug = project => String(project || '').trim().replace(/\s+/g, '-');

export function remoteUrl({ user, project, host }) {
  return `https://${host}/${String(user || '').trim()}/${projectSlug(project)}.git`;
}

// github.com, or the address of a GitLab server
export const newProjectUrl = host => host === 'github.com' ? 'https://github.com/new' : `https://${host}/projects/new#blank_project`;

export function gitCommands(form, message = 'My modifications') {
  const safe = String(message || 'My modifications').replace(/["\\$`]/g, '').replace(/\s+/g, ' ').trim() || 'My modifications';
  return [
    { id: 'check', title: 'Check where the folder pushes to', command: 'git remote -v' },
    { id: 'remote', title: 'Point it at your own repository', command: `git remote set-url origin ${remoteUrl(form)}` },
    { id: 'add', title: 'Add your changes', command: 'git add .' },
    { id: 'commit', title: 'Commit them', command: `git commit -m "${safe}"` },
    { id: 'branch', title: 'Name the branch main', command: 'git branch -M main' },
    { id: 'push', title: 'Push to your GitHub', command: 'git push -u origin main' },
  ];
}

// Is the folder still pushing to someone else's repository (the one it was cloned from)?
export function remoteIsOwn(remote, form) {
  if (!remote || !form.user) return false;
  return remote.replace(/\.git$/, '').toLowerCase().startsWith(`https://${form.host}/${form.user}/`.toLowerCase());
}

// The Learn home in two shelves: the fuselage course, read in order, and the workshops, each on its own and tagged with the tab it teaches.
export function shelves(tutorials) {
  return [
    { id: 'course', title: 'Fuselage course', note: 'In order: each tutorial builds on the one before.', items: tutorials.filter(item => item.shelf !== 'workshop') },
    { id: 'workshop', title: 'Workshops', note: 'Any order: each starts from nothing and takes under an hour.', items: tutorials.filter(item => item.shelf === 'workshop') },
  ].filter(shelf => shelf.items.length);
}

// The workshop that teaches what the open model uses, read from its module lines (`module Geometry.SheetMetal.BaseFlange flange;`); the first
// rule that matches wins, so a sheet-metal part with a sketch is offered sheet metal. Nothing is offered once that tutorial is finished.
const SUGGEST = [
  ['t12', /SheetMetal/], ['t11', /\.Weldments\./], ['t10', /\.Pipes\.|\.Cables\./],
  ['t13', /\.DraftFaces\b|\.Boss\b/], ['t9', /\.HoleWizard\b|\.IsoHoleSeries\b|\.BoltCircle\b/], ['t8', /\.LoftSketches\b/], ['t7', /\.Sketches\.Sketch\b/],
];
export function suggestTutorial(source, tutorials, progress) {
  const classes = [...String(source || '').matchAll(/^\s*module\s+([\w.]+)\s+\w+\s*;/gm)].map(match => match[1]).join(' ');
  if (!classes) return null;
  for (const [id, rule] of SUGGEST) {
    const tutorial = tutorials.find(item => item.id === id);
    if (tutorial && rule.test(classes)) return tutorialProgress(progress, id, tutorial.steps).complete ? null : tutorial;
  }
  return null;
}
