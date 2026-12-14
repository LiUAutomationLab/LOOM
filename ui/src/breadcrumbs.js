// The trail over the 3D view: Project > File > Feature (> its class), each part with the places next to it.
//   Project   the project folder; its menu lists the other projects of the User Library (picking one opens its main model)
//   File      the model; its menu lists the other models of the project
//   Feature   what is selected in the Browser; its menu lists every feature of the file
//   Class     when the selected feature is a model of the library (a part in an assembly), a last step that opens that model
// Pure: it takes the lists and returns rows, so it can be tested without a page.

const nameOf = path => String(path).split('/').pop().replace(/\.mt$/, '');
const KIND_WORD = { sketch: 'Sketch', solid: 'Solid', surface: 'Surface', pattern: 'Pattern', cut: 'Cut', reference: 'Reference', output: 'Output', layout: 'Layout' };

// The user's own projects and shipped ones, as "Library/Project/File.mt" paths grouped by their first two folders.
export function projectOf(path) { const parts = String(path).split('/'); return parts.length >= 3 ? `${parts[0]}/${parts[1]}` : ''; }

export function breadcrumbTrail({ sourcePath = '', libraryPaths = [], modules = [], selectedFeature = '', classes = new Map(), kindOf = () => 'other' } = {}) {
  if (!sourcePath) return [];
  const project = projectOf(sourcePath), trail = [];
  if (project) {
    const projects = [...new Set(libraryPaths.map(projectOf).filter(item => item && item.startsWith(project.split('/')[0] + '/')))].sort((a, b) => a.localeCompare(b));
    const mainOf = folder => { const inside = libraryPaths.filter(path => projectOf(path) === folder), same = `${folder}/${folder.split('/')[1]}.mt`; return inside.includes(same) ? same : inside.sort()[0]; };
    trail.push({ kind: 'project', label: project.split('/')[1], title: `Project ${project}`, items: projects.map(folder => ({ label: folder.split('/')[1], active: folder === project, open: mainOf(folder) })) });
  }
  trail.push({ kind: 'file', label: nameOf(sourcePath), title: sourcePath,
    items: project ? libraryPaths.filter(path => projectOf(path) === project).sort((a, b) => a.localeCompare(b)).map(path => ({ label: nameOf(path), active: path === sourcePath, open: path })) : [] });
  const row = modules.find(item => item.name === selectedFeature);
  if (row) {
    const kind = kindOf(row.class);
    trail.push({ kind: 'feature', label: row.name, tag: KIND_WORD[kind] || '', title: `${row.name}: ${row.class}${row.suppressed ? ' (suppressed)' : ''}`,
      items: modules.map(item => ({ label: item.name, tag: String(item.class || '').split('.').pop(), active: item.name === row.name, dim: Boolean(item.suppressed), select: item.name })) });
    const info = classes.get(String(row.class || '').split('<')[0]);
    if (info?.source_path && info.source_path !== sourcePath) trail.push({ kind: 'class', label: info.name || nameOf(info.source_path), title: `${info.class}: open its model`, open: info.source_path, items: [] });
  }
  return trail;
}
