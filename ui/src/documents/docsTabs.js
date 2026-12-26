import { groupOf } from './libraryDocuments.js';

// The tabs of the Documents workspace (proposal D, 2026-12-18): All, one for each family of document types, then Diagrams and Presentations.
// A family tab shows the reading page and filters the list on the left; related types share one, so a new type adds no tab.
export const FAMILIES = [
  { id: 'all', tab: 'doc_all', label: 'All documents' },
  { id: 'standards', tab: 'doc_standards', label: 'Standards and specifications' },   // a product specification is listed here too (DOC-070)
  { id: 'drawings', tab: 'drawing', label: 'Drawings' },
  { id: 'reports', tab: 'doc_reports', label: 'Reports' },
  { id: 'changes', tab: 'doc_changes', label: 'Changes' },
  { id: 'messages', tab: 'doc_messages', label: 'Messages' },
  { id: 'manuals', tab: 'doc_manuals', label: 'Manuals and lists' },
];
const FAMILY_OF_GROUP = { standards: 'standards', drawings: 'drawings', changes: 'changes', reports: 'reports', forms: 'reports', manuals: 'manuals', lists: 'manuals', emails: 'messages', notes: 'messages' };

/** The family a document belongs to, from a row of the list ({ project, profile, genre, document_type }). Minutes go with the mail; a shared document of no known kind is a standard. */
export function familyOf(row = {}) {
  if (row.profile === 'conv') return 'messages';
  return FAMILY_OF_GROUP[groupOf(row)] || (row.project ? 'reports' : 'standards');
}

export const FAMILY_OF_TAB = Object.fromEntries(FAMILIES.map(row => [row.tab, row.id]));
export const PAGE_OF_TAB = { ...Object.fromEntries(FAMILIES.map(row => [row.tab, 'read'])), drawing: 'drawing', doc_presentations: 'presentations', ag_diagrams: 'diagrams' };

/** The ribbon tab of a page with a family chosen: Diagrams and Presentations are their own; the drawing page is the Drawings tab; reading, writing, the library and the requirements are the family's. */
export function tabOf(page, family = 'all') {
  if (page === 'diagrams') return 'ag_diagrams';
  if (page === 'presentations') return 'doc_presentations';
  if (page === 'drawing') return 'drawing';
  if (page === 'library') return 'doc_all';   // only All has Import and the library's buttons (DOC-063)
  if (page === 'requirements') return family === 'standards' ? 'doc_standards' : 'doc_all';   // the tabs with the Requirements group
  return (FAMILIES.find(row => row.id === family) || FAMILIES[0]).tab;
}

/** The page shown when a tab is chosen while `now` is shown: a family tab keeps the document being read or written, else it reads. */
export function pageForTab(tab, now) {
  const page = PAGE_OF_TAB[tab];
  return page === 'read' && ['read', 'write'].includes(now) ? now : page;
}

// The tab and the page each tell the other when they change, so a message must not be answered with one: when both moved at once they swapped
// places for ever, and every turn asked the server again. Both sides speak in tabs.
/** fromTab(tab now, tab chosen): the ribbon moved. mustTell(tab): whether the ribbon has to be told of this tab (not when it asked for it). */
export function pageAndTab() {
  let asked = null;
  return {
    fromTab: (now, target) => { asked = target === now ? null : target; },
    mustTell: tab => { const told = asked === tab; asked = null; return !told; },
  };
}
