// The pages of the Documents workspace and their ribbon tabs. Each side tells the other when it changes, so a message must not be answered with one:
// when both moved at once they swapped places for ever, and every turn asked the server again.
export const PAGE_OF_TAB = { doc_document: 'read', doc_requirements: 'requirements', drawing: 'drawing', doc_presentations: 'presentations', ag_diagrams: 'diagrams' };
export const TAB_OF_PAGE = { library: 'doc_document', write: 'doc_document', ...Object.fromEntries(Object.entries(PAGE_OF_TAB).map(([tab, page]) => [page, tab])) };      // the Document tab has three pages

/** fromTab(page now, page of the tab): the ribbon moved. mustTell(page): whether the ribbon has to be told of this page (not when it asked for it). */
export function pageAndTab() {
  let asked = null;
  return {
    fromTab: (now, target) => { asked = target === now ? null : target; },
    mustTell: page => { const told = asked === page; asked = null; return !told; },
  };
}
