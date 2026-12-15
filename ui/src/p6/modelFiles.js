// The files behind a model, for Pack and go, Copy design and Used in (gap audit AS-161 to AS-163): the words and the ticks, apart from React.
export const stemOf = path => String(path || '').split('/').pop().replace(/\.mt$/, '');

export function sizeText(bytes = 0) {
  return bytes < 1024 ? `${bytes} B` : bytes < 1024 ** 2 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

// What the zip holds, in one line: "27 files, 310 KB. 51 classes come with the app and stay out."
export function packSummary({ files = [], standard = 0 } = {}, appClasses = false) {
  const size = sizeText(files.reduce((sum, row) => sum + (row.bytes || 0), 0));
  const shipped = !standard ? '' : appClasses ? ` And ${standard} classes of the app.` : ` ${standard} classes come with the app and stay out.`;
  return `${files.length} file${files.length === 1 ? '' : 's'}, ${size}.${shipped}`;
}

// The parts a copied design can make new files of: the MT files in projects, the assembly itself aside.
export function copyRows({ files = [], source_path: start } = {}) {
  return files.filter(row => row.path.endsWith('.mt') && row.path !== start && row.path.startsWith('User Library/') && !['rules and materials'].includes(row.kind));
}

// Every file that becomes new: the ticked ones, and the sub-assemblies that hold them (they must name the new part). `held` are those added.
export function copySet(rows, ticked) {
  const by = new Map(rows.map(row => [row.path, row])), all = new Set(ticked), queue = [...ticked];
  while (queue.length) for (const reader of by.get(queue.pop())?.read_by || []) if (by.has(reader) && !all.has(reader)) { all.add(reader); queue.push(reader); }
  return { all, held: [...all].filter(path => !ticked.has(path)) };
}

export function usedInText({ used_in: direct = [], through = [] } = {}, name = 'This part') {
  if (!direct.length) return `${name} is used in no other file.`;
  return `${name} is used in ${direct.length} file${direct.length === 1 ? '' : 's'}${through.length ? `, and through them in ${through.length} more` : ''}.`;
}
