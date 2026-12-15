// Which other parts a sketch reads (gap audit SK-140): the parts of the assembly its edges, its plane or its sizes come from, through the steps in between.
// `brought`: { input: part } of a part opened in its place (inPlace.js), whose inputs follow the neighbours.
const isPart = row => Boolean(row?.class) && !/^(Geometry|Collections)\./.test(row.class);

export function partsRead(name, modules = [], brought = {}) {
  const rows = new Map(modules.map(row => [row.name, row])), found = new Set(), seen = new Set(), todo = [name];
  while (todo.length) {
    const row = rows.get(todo.pop());
    if (!row || seen.has(row.name)) continue;
    seen.add(row.name);
    if (row.name !== name && isPart(row)) { found.add(row.name); continue; }
    for (const text of Object.values(row.bindings || {})) {
      const bare = String(text).replace(/"(?:[^"\\]|\\.)*"/g, '');
      for (const [, word, field] of bare.matchAll(/(?<![\w.])([A-Za-z_]\w*)\.(\w+)/g)) { if (word === 'inputs') { if (brought[field]) found.add(brought[field]); } else todo.push(word); }
    }
  }
  return [...found];
}

/** { input: part } of a part opened in its place. */
export const broughtFrom = place => Object.fromEntries([...(place?.links || []).map(row => [row.input, row.reads]), ...(place?.pending || []).map(row => [row.input, row.picked?.part || String(row.picked?.target || '').split('.')[0]])].filter(([, part]) => part));

export const isLocked = module => Boolean(module?.bindings?.held);

/** { locked, parts, title } for the mark on a sketch row, or null when it reads no other part. */
export function readMark(module, modules, brought) {
  if (!/^Geometry\.Sketches\.Sketch$/.test(module?.class || '')) return null;
  const parts = partsRead(module.name, modules, brought), locked = isLocked(module);
  if (!parts.length && !locked) return null;
  const names = parts.join(', ');
  return { locked, parts, title: locked ? `Locked: it stays as it was${names ? ` while ${names} changes` : ''}. Right-click to unlock` : `Reads ${names}: it changes when ${parts.length > 1 ? 'they do' : 'that does'}` };
}

/** The row of the right-click menu that locks or unlocks it. */
export const lockItems = mark => (name => (!mark ? [] : [{ id: 'sketch-lock', label: mark.locked ? 'Unlock' : 'Lock', icon: mark.locked ? 'Unlink' : 'Link',
  title: mark.locked ? 'It follows the other part again' : 'It stays as it is now while the other part changes', run: { type: 'command', command: mark.locked ? 'sketch.unlock' : 'sketch.lock', params: { name } } }]));

/** In a skeleton file (SK-138): a plane, axis or point given to the other parts, or not. A sketch has its own row (Use in other parts, sceneContext.js). */
export function shareItems(module, source = '') {
  if (!/\bskeleton\s+true\b/.test(source) || !/^Geometry\.(Planes|Points|Curves|Lines)\./.test(module?.class || '')) return [];
  const on = new RegExp(String.raw`\boutput\s+(Point|Line|Plane)\s+\w+\s+source\s+(?:steps|algorithm)\.${module.name}\.`).test(source);
  return [{ id: 'share-step', label: 'Use in other parts', checked: on, icon: on ? 'Check' : 'Link2', title: 'The other parts of an assembly can be placed on it, or read it', run: { type: 'command', command: 'skeleton.publish', params: { name: module.name, ...(on ? { off: true } : {}) } } }, { rule: true }];
}
