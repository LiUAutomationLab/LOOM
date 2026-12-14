// How features of an MT depend on one another, read from their bindings. Pure, so it is tested without a browser (ui/test-dependents.mjs).

// The features a binding reads (`fluteOutline.profile` names fluteOutline), in order, once each.
export function readsFrom(bindings = {}, names = new Set()) {
  const found = [];
  for (const text of Object.values(bindings)) for (const [, name] of String(text ?? '').matchAll(/\b([A-Za-z_]\w*)\.[A-Za-z_]\w*/g)) if (names.has(name) && !found.includes(name)) found.push(name);
  return found;
}

// The features that read this one (what it feeds): every other feature with a binding that names it, in the order of the file.
export function dependentsOf(name, modules = []) {
  return modules.filter(row => row.name !== name && readsFrom(row.bindings || {}, new Set([name])).length).map(row => row.name);
}


// Everything a change to this feature reaches (kind "feeds": the features that read it, and those that read them, ...) or everything it is built from
// (kind "reads": what it reads, and what that reads, ...), in the order of the file.
export function relatedTo(name, kind, modules = []) {
  const byName = new Map(modules.map(row => [row.name, row])), names = new Set(modules.map(row => row.name)), found = new Set(), queue = [name];
  while (queue.length) {
    const here = queue.shift();
    const next = kind === 'reads' ? readsFrom(byName.get(here)?.bindings || {}, names) : dependentsOf(here, modules);
    for (const other of next) if (other !== name && !found.has(other)) { found.add(other); queue.push(other); }
  }
  return modules.map(row => row.name).filter(each => found.has(each));
}
