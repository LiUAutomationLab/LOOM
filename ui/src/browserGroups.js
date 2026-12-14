import { CATEGORIES, labelOf } from './classPresentation.js';
// Folding long runs of alike features in the Browser's Features list: eight deckHole0..7 holes are one row "deckHole x8" you can open, fifty screws are one
// row "Fasteners x50". The grouping is only how the tree is drawn; the MT source, the modules and their order do not change.
//
// 1. a family: three or more modules of one class whose names differ only by a trailing number (deckHole0, deckHole1 ...)
// 2. a category: four or more of the remaining modules that are holes, fasteners, welds or placements, whatever their names
// 3. a run: four or more of the remaining modules of one class one after another ("Strut x5"), as the Code view's group headers fold them
// A module never sits in two groups; a group sits where its first module was.

export const MIN_FAMILY = 3;
export const MIN_CATEGORY = 4;
export const MIN_RUN = 4;

// the categories (holes, fasteners, welds, placements) are classPresentation.js's

export const stemOf = name => String(name).replace(/[_-]?\d+$/, '') || String(name);

// Items for the tree, in order: { type: 'module', module } or { type: 'group', key, label, kind, modules }.
export function groupModules(modules, { enabled = true } = {}) {
  if (!enabled) return modules.map(module => ({ type: 'module', module }));
  const taken = new Map();   // module name -> the group that holds it
  const families = new Map();
  for (const module of modules) {
    const stem = stemOf(module.name), key = `${module.class}|${stem}`;
    if (stem === module.name) continue;   // a name with no number is not part of a family
    if (!families.has(key)) families.set(key, { key: `family:${key}`, label: stem, kind: 'family', cls: module.class, modules: [] });
    families.get(key).modules.push(module);
  }
  for (const group of families.values()) if (group.modules.length >= MIN_FAMILY) for (const module of group.modules) taken.set(module.name, group);
  for (const category of CATEGORIES) {
    const rest = modules.filter(module => !taken.has(module.name) && category.test(module.class || ''));
    if (rest.length < MIN_CATEGORY) continue;
    const group = { key: `category:${category.id}`, label: category.label, kind: 'category', cls: '', modules: rest };
    for (const module of rest) taken.set(module.name, group);
  }
  for (let at = 0; at < modules.length;) {   // runs of one class among what is left, in the file's order
    if (taken.has(modules[at].name) || !modules[at].class) { at += 1; continue; }
    let end = at + 1;
    while (end < modules.length && !taken.has(modules[end].name) && modules[end].class === modules[at].class) end += 1;
    if (end - at >= MIN_RUN) {
      const run = modules.slice(at, end), cls = modules[at].class;
      const group = { key: `run:${run[0].name}`, label: labelOf(cls) || cls.split('.').pop(), kind: 'run', cls, modules: run };
      for (const module of run) taken.set(module.name, group);
    }
    at = end;
  }
  const items = [], placed = new Set();
  for (const module of modules) {
    const group = taken.get(module.name);
    if (!group) items.push({ type: 'module', module });
    else if (!placed.has(group.key)) { placed.add(group.key); items.push({ type: 'group', ...group }); }
  }
  return items;
}
