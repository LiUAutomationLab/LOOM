import test from 'node:test';
import assert from 'node:assert/strict';
import { pageAndTab, TAB_OF_PAGE, PAGE_OF_TAB } from './src/documents/docsTabs.js';

test('a page and a tab that move at the same moment come to rest', () => {
  const sync = pageAndTab(), messages = [];
  let page = 'drawing', tab = 'doc_document', turns = 0;
  messages.push(['page', page], ['tab', tab]);
  while (messages.length && turns++ < 50) {
    const [from, value] = messages.shift();
    if (from === 'tab') { const next = PAGE_OF_TAB[value]; sync.fromTab(page, next); if (next !== page) { page = next; if (sync.mustTell(page)) messages.push(['page', page]); } }
    else if (TAB_OF_PAGE[value] !== tab) { tab = TAB_OF_PAGE[value]; messages.push(['tab', tab]); }
  }
  assert.ok(turns < 50, 'they kept swapping places');
  assert.equal(PAGE_OF_TAB[tab], page);
});

test('every page has a tab, and the Document tab opens the page a person reads', () => {
  for (const page of ['library', 'read', 'write']) assert.equal(TAB_OF_PAGE[page], 'doc_document');
  assert.equal(PAGE_OF_TAB.doc_document, 'read');
});
