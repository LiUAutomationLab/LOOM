import { paperOf } from './pageKinds.js';

// The documents in the Library: each stands in its project's folders, beside the models (LibraryPanel.jsx). What kind a document is gives its icon here
// and its tab in the Documents workspace (docsTabs.js).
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

const TABLER = { standards: 'ruler-measure', drawings: 'ruler-2' };
const kindOf = row => GROUPS.find(group => group.id === groupOf(row));
export const documentKind = row => kindOf(row).label;
export const documentIcon = row => TABLER[kindOf(row).id] || 'file-text';

const byName = (a, b) => (a.title || a.name).localeCompare(b.title || b.name, undefined, { numeric: true }) || String(a.revision || '').localeCompare(String(b.revision || ''), undefined, { numeric: true });
export const documentMatches = (row, needle) => { const text = `${row.path} ${row.id || ''} ${row.title || ''} ${row.reference || ''} ${row.summary || ''}`.toLowerCase(); return needle.toLowerCase().split(/\s+/).filter(Boolean).every(word => text.includes(word)); };

/** The documents put into the library tree, each in the folder of its project where its file is; the ones of no project are listed under References. */
export function placeDocuments(root, documents, needle = '') {
  for (const row of documents.filter(row => row.project && documentMatches(row, needle)).sort(byName)) {
    let branch = root;
    const parts = row.path.split('/').slice(0, -1);
    parts.forEach((part, index) => {
      const name = index === 0 ? part : part.replace(/^\d+/, '');
      branch = branch.children[name] ||= { children: {}, entries: [] };
      branch.folderPath = parts.slice(0, index + 1).join('/');
    });
    (branch.documents ||= []).push(row);
  }
  return root;
}
