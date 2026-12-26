import test from 'node:test';
import assert from 'node:assert/strict';
import { FAMILY_OF_TAB, PAGE_OF_TAB, familyOf, pageAndTab, pageForTab, tabOf } from './src/documents/docsTabs.js';

test('a page and a tab that move at the same moment come to rest', () => {
  const sync = pageAndTab(), messages = [];
  let page = 'drawing', family = 'all', tab = 'doc_all', turns = 0;
  messages.push(['page', tabOf(page, family)], ['tab', tab]);
  while (messages.length && turns++ < 50) {
    const [from, value] = messages.shift();
    if (from === 'tab') { const now = tabOf(page, family); if (now === value) continue; sync.fromTab(now, value); family = FAMILY_OF_TAB[value] || family; page = pageForTab(value, page); const told = tabOf(page, family); if (sync.mustTell(told)) messages.push(['page', told]); }
    else if (value !== tab) { tab = value; messages.push(['tab', tab]); }
  }
  assert.ok(turns < 50, 'they kept swapping places');
  assert.equal(tabOf(page, family), tab);
});

test('a family tab reads, keeps a document being written, and the pages of their own keep their tabs', () => {
  for (const page of ['read', 'write']) assert.equal(tabOf(page, 'reports'), 'doc_reports');
  for (const page of ['library', 'requirements']) assert.equal(tabOf(page, 'reports'), 'doc_all');   // under a tab that has their buttons (DOC-063)
  assert.equal(tabOf('drawing', 'reports'), 'drawing');
  assert.equal(tabOf('diagrams', 'reports'), 'ag_diagrams');
  assert.equal(PAGE_OF_TAB.doc_all, 'read');
  assert.equal(pageForTab('doc_changes', 'write'), 'write');
  assert.equal(pageForTab('doc_changes', 'drawing'), 'read');
  assert.equal(pageForTab('drawing', 'read'), 'drawing');
});

test('each kind of document has its family: drawing notes with drawings, notes and minutes with the mail', () => {
  const row = (profile, genre, documentType, project = 'P') => ({ project, profile, genre, document_type: documentType });
  assert.equal(familyOf(row('norm', 'specification')), 'standards');
  assert.equal(familyOf(row('norm', 'standard', '', '')), 'standards');                       // a shared standard
  assert.equal(familyOf(row('narr', 'report', '', '')), 'reports');                            // a shared report is a report
  assert.equal(familyOf(row('draw', 'description')), 'drawings');
  assert.equal(familyOf(row('norm', 'specification', 'Documents.Types.Design.AssemblyDrawing')), 'drawings');
  assert.equal(familyOf(row('narr', 'report', 'Documents.Types.Verification.TestReport')), 'reports');
  assert.equal(familyOf(row('form', 'record', 'Documents.Types.Change.ChangeOrder')), 'changes');
  assert.equal(familyOf(row('conv', 'email')), 'messages');
  assert.equal(familyOf(row('narr', 'note', '')), 'messages');
  assert.equal(familyOf(row('conv', 'minutes', 'Documents.Types.Meeting.MeetingMinutes')), 'messages');
  assert.equal(familyOf(row('proc', 'manual')), 'manuals');
  assert.equal(familyOf(row('list', 'list')), 'manuals');
});
