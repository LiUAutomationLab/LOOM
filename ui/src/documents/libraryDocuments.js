import { paperOf } from './pageKinds.js';

// The Library's Documents side: every document of every project, under its project and then its kind (LibraryDocuments.jsx draws it).
// The panel beside an open document lists one project only (DocumentsWorkspace.jsx Collection); this one is for finding any of them.
export const GROUPS = [
  { id: 'standards', label: 'Standards, specifications', icon: 'Landmark' },
  { id: 'drawings', label: 'Drawings', icon: 'Ruler' },
  { id: 'changes', label: 'Change orders', icon: 'ClipboardList' },
  { id: 'reports', label: 'Reports', icon: 'ScrollText' },
  { id: 'manuals', label: 'Manuals and procedures', icon: 'BookOpen' },
  { id: 'emails', label: 'Emails', icon: 'Mail' },
  { id: 'notes', label: 'Notes', icon: 'NotebookPen' },
  { id: 'lists', label: 'Lists and datasheets', icon: 'Table2' },
  { id: 'forms', label: 'Records and forms', icon: 'FileText' },
];
const OF_PROFILE = { norm: 'standards', proc: 'manuals', list: 'lists', form: 'forms' };

/** The kind a document is filed under, from what it says about itself: first how it looks on paper, then its type, then its profile. */
export function groupOf(row) {
  const paper = paperOf({ profile: row.profile, genre: row.genre, documentType: row.document_type });
  if (paper === 'sheet') return 'drawings';
  if (paper === 'note') return 'notes';
  if (paper === 'mail') return 'emails';
  if (/\.Change\./.test(row.document_type || '')) return 'changes';
  return OF_PROFILE[row.profile] || 'reports';
}

const byName = (a, b) => (a.title || a.name).localeCompare(b.title || b.name, undefined, { numeric: true }) || String(a.revision || '').localeCompare(String(b.revision || ''), undefined, { numeric: true });
const matches = (row, words) => { const text = `${row.id || ''} ${row.title || ''} ${row.name || ''} ${row.reference || ''} ${row.summary || ''} ${row.project || ''}`.toLowerCase(); return words.every(word => text.includes(word)); };

/** { shared: rows, projects: [{ name, rows, groups: [{ id, label, icon, rows }] }] } of the documents that match the search, the open project first.
 *  Without a search, `all` the projects are there, also one with no document yet: that is where its first one is added. */
export function documentTree(documents, query = '', current = '', all = []) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean), found = documents.filter(row => matches(row, words)).sort(byName);
  const names = [...new Set([...found.map(row => row.project).filter(Boolean), ...(words.length ? [] : all)])].sort((a, b) => (b === current) - (a === current) || a.localeCompare(b, undefined, { numeric: true }));
  return { shared: found.filter(row => !row.project), projects: names.map(name => {
    const rows = found.filter(row => row.project === name);
    return { name, rows, groups: GROUPS.map(group => ({ ...group, rows: rows.filter(row => groupOf(row) === group.id) })).filter(group => group.rows.length) };
  }) };
}
