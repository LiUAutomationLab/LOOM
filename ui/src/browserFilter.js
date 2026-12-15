// What the Browser shows while it is filtered: by a typed search, and/or to the features that failed or warned.
// Pure functions, so the rules can be tested without the tree.

// Every word of the query must appear (in any order) somewhere in the text; case does not matter.
export function matchesQuery(text, query) {
  const words = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const haystack = String(text || '').toLowerCase();
  return words.every(word => haystack.includes(word));
}

// The inputs written inside a feature, as searchable text: "sizeX 0.2 m corner boxCorner.point". `bindings` is { input: expression }.
export const bindingsText = bindings => (bindings && typeof bindings === 'object' ? Object.entries(bindings).map(([input, value]) => `${input} ${value ?? ''}`).join(' ') : '');

// A module is found by its name, its class ("Fillet", "Boolean"), the short class name it shows, a tag it carries (`tags` is the file's
// { module: [tag] } map), or what is written inside it (an input and its value: "0.2 m", "boxCorner"). A word written tag:draft must match one of its tags only.
export function moduleMatches(module, query, tags = {}) {
  const own = (tags && tags[module.name]) || [], words = String(query || '').split(/\s+/).filter(Boolean);
  const wanted = words.filter(word => /^tag:/i.test(word)).map(word => word.slice(4).toLowerCase()), rest = words.filter(word => !/^tag:/i.test(word)).join(' ');
  return wanted.every(tag => own.some(have => have.toLowerCase().startsWith(tag))) && matchesQuery(`${module.name} ${module.class || ''} ${own.join(' ')} ${bindingsText(module.bindings)}`, rest);
}

// The modules to list: those matching the query, and when `onlyProblems`, only those with a problem (`problems` is a Map by module name).
export function filterModules(modules, { query = '', onlyProblems = false, problems = new Map(), tags = {} } = {}) {
  return modules.filter(module => moduleMatches(module, query, tags) && (!onlyProblems || problems.has(module.name)));
}

export const filterBodies = (bodies, query) => bodies.filter(body => matchesQuery(`${body.label} ${body.material || ''}`, query));
export const filterParameters = (parameters, query) => parameters.filter(parameter => matchesQuery(parameter.name, query));

// "Showing 2 of 14" for the line under the tools while a filter is on.
export const filterSummary = (shown, total) => `Showing ${shown} of ${total}`;
// While only what has a problem is shown: how many, or that nothing has one (GAP-052: "0 of 6" beside "No features have problems", above three marked parts)
export const problemSummary = shown => (shown ? `${shown} with ${shown === 1 ? 'a problem' : 'problems'}` : 'Nothing has a problem');

// One click on the eye: hide every body, or when some are hidden, show them all. Returns what to set, only for the bodies that must change.
export function toggleAllBodies(bodies) {
  const show = bodies.some(body => !body.visible);
  return { show, changes: bodies.filter(body => body.visible !== show).map(body => body.key) };
}
