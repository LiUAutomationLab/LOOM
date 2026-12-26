// Deleting and restoring in the Library: the words of the question and of the notice, and which open files a deletion takes along.
// No React here, so the rules are tested without a browser. The files themselves are moved by studio_trash.py.
import { t } from './i18n/index.js';

export const isProject = path => /^User Library\/[^/]+$/.test(path || '');
const nameOf = path => path.split('/').pop().replace(/\.mt$/, '');

/** Those of `all` that are one of `paths`, or in one of them. */
export const pathsIn = (paths, all) => [...new Set(all)].filter(path => paths.some(place => path === place || path.startsWith(`${place}/`)));

/** What the notice says went to the trash. */
export const deletedWords = entries => (entries.length === 1 ? t('Deleted {name}.', { name: nameOf(entries[0].path) })
  : entries.every(entry => entry.kind === 'draft') ? t('Deleted {count} drafts.', { count: entries.length }) : t('Deleted {count} projects.', { count: entries.length }));

/** The question before projects go: { title, message }. */
export function deleteQuestion({ names, unsaved = [], drafts = false }) {
  const many = names.length > 1;
  const title = !many ? t('Delete {name}?', { name: names[0] }) : drafts ? t('Delete {count} drafts?', { count: names.length }) : t('Delete {count} projects?', { count: names.length });
  const listed = many ? `${names.slice(0, 8).join(', ')}${names.length > 8 ? ` +${names.length - 8}` : ''}. ` : '';
  const lost = unsaved.length ? ` ${t('Unsaved changes in {names} will be lost.', { names: unsaved.join(', ') })}` : '';
  return { title, message: `${listed}${many ? t('They go to the Trash in the Library, where you can restore them.') : t('It goes to the Trash in the Library, where you can restore it.')}${lost}` };
}

/** The list after a rename: the old name's place goes to the new one. */
export const renamedIn = (list, from, to) => (list.includes(from) ? [...new Set(list.map(name => (name === from ? to : name)))] : list);
