// The Optimise start page (no model chosen yet): what it lists and how, as pure functions.
//   the open model first; your studies to continue; small examples to try; then three recent models, and every model folded by project.
// `models` come from GET /api/optimization/studies: the User Library models that have parameters, each { path, name, project, part, parameters }.

const words = query => String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
const matches = (model, query) => { const hay = `${model.name} ${model.project} ${model.path}`.toLowerCase(); return words(query).every(word => hay.includes(word)); };

// Three models to offer under the search: the ones you opened last (that have parameters), then others, never the open one.
export function recentModels({ models = [], recent = [], openPath = '', limit = 3 }) {
  const byPath = new Map(models.filter(model => !model.part).map(model => [model.path, model]));
  const picked = [];
  for (const row of recent) {
    const model = byPath.get(row.path);
    if (model && model.path !== openPath && !picked.includes(model)) picked.push(model);
    if (picked.length >= limit) return picked;
  }
  for (const model of byPath.values()) {
    if (model.path !== openPath && !picked.includes(model)) picked.push(model);
    if (picked.length >= limit) break;
  }
  return picked;
}

// Every model folded by project: a project holds its models and, folded again, the parts in its library folder.
export function projectGroups(models = [], query = '') {
  const groups = new Map();
  for (const model of models.filter(row => matches(row, query))) {
    const key = model.project || 'Other';
    if (!groups.has(key)) groups.set(key, { project: key, models: [], parts: [] });
    groups.get(key)[model.part ? 'parts' : 'models'].push(model);
  }
  return [...groups.values()].sort((a, b) => a.project.localeCompare(b.project));
}

// "3 days ago", "just now": when a study last ran (`when` is seconds since 1970, as the server writes it, or an ISO date).
export function timeAgo(when, now = Date.now()) {
  const at = typeof when === 'number' ? (when < 1e12 ? when * 1000 : when) : Date.parse(when);
  if (!Number.isFinite(at)) return '';
  const minutes = Math.max(0, Math.round((now - at) / 60000));
  if (minutes < 2) return 'just now';
  if (minutes < 60) return `${minutes} minutes ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? '' : 's'} ago`;
  const days = Math.round(hours / 24);
  return `${days} day${days === 1 ? '' : 's'} ago`;
}

// What the "Continue a study" row says about a study.
export function studyNote(study, now = Date.now()) {
  if (!study.runs) return 'set up, not run yet';
  const ago = timeAgo(study.when, now);
  return `${study.designs} design${study.designs === 1 ? '' : 's'}${study.state === 'running' ? ', running' : ''}${ago ? ` · ${ago}` : ''}`;
}

export const fileName = path => String(path || '').split('/').pop();
