// User folders of the Browser's Features list. A folder is { name, members: [module names] }; the list is kept in the MT file (command
// module.folder) and is only how the tree is drawn: the modules and their order do not change. Pure helpers, tested in test-browser-folders.mjs.
import { groupModules } from './browserGroups.js';

const clean = list => (Array.isArray(list) ? list : []).filter(folder => folder && folder.name && Array.isArray(folder.members)).map(folder => ({ name: String(folder.name), members: [...folder.members] }));

// What the folders are after dropping members that are not modules any more, and folders left empty.
export function pruneFolders(folders, names) {
  const known = names instanceof Set ? names : new Set(names);
  return clean(folders).map(folder => ({ ...folder, members: folder.members.filter(member => known.has(member)) })).filter(folder => folder.members.length);
}

// A name no other folder has ("Folder", then "Folder 2" ...), compared without regard to case.
export function freeFolderName(folders, wanted = 'Folder') {
  const taken = new Set(clean(folders).map(folder => folder.name.toLowerCase()));
  const base = String(wanted).replace(/[|"\\\u0000-\u001f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'Folder';
  if (!taken.has(base.toLowerCase())) return base;
  let count = 2;
  while (taken.has(`${base} ${count}`.toLowerCase())) count += 1;
  return `${base} ${count}`;
}

// The features leave any folder they were in; the ones left empty go.
export function removeFrom(folders, names) {
  const gone = new Set(names);
  return clean(folders).map(folder => ({ ...folder, members: folder.members.filter(member => !gone.has(member)) })).filter(folder => folder.members.length);
}

// A new folder holding these features (in the order given), made at the end of the list.
export function addFolder(folders, wanted, names) {
  const members = [...new Set(names)];
  const rest = removeFrom(folders, members);
  return [...rest, { name: freeFolderName(rest, wanted), members }];
}

// These features go into the folder of that name (or stay in it); they leave any other.
export function moveInto(folders, folderName, names) {
  const moving = [...new Set(names)], rest = removeFrom(folders, moving);
  const target = rest.find(folder => folder.name === folderName);
  if (!target) return clean(folders);
  return rest.map(folder => folder === target ? { ...folder, members: [...folder.members, ...moving] } : folder);
}

export function renameFolder(folders, from, wanted) {
  const others = clean(folders).filter(folder => folder.name !== from);
  const name = freeFolderName(others, wanted);
  return clean(folders).map(folder => folder.name === from ? { ...folder, name } : folder);
}

export const deleteFolder = (folders, name) => clean(folders).filter(folder => folder.name !== name);   // the features stay, ungrouped

// A feature was renamed: its folder follows.
export const renameMember = (folders, from, to) => clean(folders).map(folder => ({ ...folder, members: folder.members.map(member => member === from ? to : member) }));

export const folderOf = (folders, name) => clean(folders).find(folder => folder.members.includes(name))?.name || null;

// The Components list in its own order (`component_order` in the file, AS-019): the parts named there first, in that order, then the others as built.
export function inOwnOrder(rows, order = []) {
  const at = new Map((order || []).map((name, index) => [name, index]));
  return at.size ? [...rows].sort((a, b) => (at.get(a.module.name) ?? at.size) - (at.get(b.module.name) ?? at.size)) : rows;
}

// The names after `name` is dropped before or after `target`.
export function orderAfterDrop(names, name, where, target) {
  const rest = names.filter(each => each !== name), at = rest.indexOf(target);
  if (at < 0 || !names.includes(name)) return names;
  rest.splice(where === 'after' ? at + 1 : at, 0, name);
  return rest;
}

// Items for the Features list, in order: { type: 'module', module }, an automatic group (see browserGroups.js) or { type: 'folder', key, name, modules, items }.
// A folder sits where its first member (in the file's order) is; inside it the alike holes still fold. Folders with no module showing are not drawn.
export function layoutFeatures(modules, folders, { grouped = true } = {}) {
  const index = new Map(modules.map((module, at) => [module.name, at]));
  const inside = new Map();
  const used = clean(folders).map(folder => {
    const members = modules.filter(module => folder.members.includes(module.name) && !inside.has(module.name));
    members.forEach(module => inside.set(module.name, folder.name));
    return { folder, members };
  }).filter(row => row.members.length);
  const loose = modules.filter(module => !inside.has(module.name));
  const placed = groupModules(loose, { enabled: grouped }).map(item => ({ at: index.get(item.type === 'module' ? item.module.name : item.modules[0].name), item }));
  for (const { folder, members } of used) {
    placed.push({ at: index.get(members[0].name), item: { type: 'folder', key: `folder:${folder.name}`, name: folder.name, modules: members, items: groupModules(members, { enabled: grouped }) } });
  }
  return placed.sort((a, b) => a.at - b.at).map(row => row.item);
}
