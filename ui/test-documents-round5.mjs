// Round 5 of the Documents audit (docs/audits/DOCUMENTS_AUDIT_2026-12-18.md): the page's own words in the document's language (DOC-048),
// a report written as a norm printed as a report (DOC-044), the tab of the library and requirements pages (DOC-063), the new types (DOC-084)
// and the same "This document" group on every document tab (DOC-062).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pageWords } from './src/documents/pageWords.js';
import { paperOf, requirementText } from './src/documents/pageKinds.js';
import { tabOf } from './src/documents/docsTabs.js';
import { NEW_TYPES } from './src/documents/newDocument.js';
import { COMMAND_TABS } from './src/commandMap.js';

test('the page words follow the language the page is shown in', () => {
  const sv = pageWords('sv-SE'), en = pageWords('en'), de = pageWords('de');
  assert.equal(sv('table'), 'Tabell'); assert.equal(en('table'), 'Table');
  assert.equal(de('table'), 'Table');   // a language with no words falls back to English
  assert.equal(sv.status('draft'), 'Utkast'); assert.equal(sv.status('in-review'), 'Under granskning');
  assert.equal(sv.date('2026-04-28T09:10:00+02:00'), '28 april 2026, 09:10');
  assert.equal(en.date('2026-04-28'), '28 April 2026');
});

test('a requirement reads in the page language', () => {
  const unit = { title: 'Massa', modality: 'shall', check: { op: '<=', limit: 6, unit: 'g' } };
  assert.equal(requirementText(unit, 'Massa', pageWords('sv')), 'Massa: ska vara högst 6 g.');
  assert.equal(requirementText(unit), 'Massa: shall be at most 6 g.');
});

test('a report written as a norm is printed as a report', () => {
  assert.equal(paperOf({ profile: 'norm', genre: 'report' }), 'report');
  assert.equal(paperOf({ profile: 'norm', genre: 'specification' }), 'standard');
});

test('the library and requirements pages show under a tab that has their buttons', () => {
  assert.equal(tabOf('library', 'messages'), 'doc_all');
  assert.equal(tabOf('requirements', 'drawings'), 'doc_all');
  assert.equal(tabOf('requirements', 'standards'), 'doc_standards');
});

test('the new types can be started', () => {
  const ids = NEW_TYPES.map(row => row.id);
  for (const id of ['testplan', 'inspection', 'review', 'fmea', 'datasheet']) assert.ok(ids.includes(id), id);
});

test('every document tab has the same This document group', () => {
  const tabs = COMMAND_TABS.filter(tab => /^doc_(all|standards|reports|changes|messages|manuals)$/.test(tab.id));
  assert.equal(tabs.length, 6);
  for (const tab of tabs) {
    const group = tab.panels.find(panel => panel.label === 'This document');
    assert.ok(group, tab.id);
    assert.deepEqual(group.commands.map(command => command.action), ['docs:read:next', 'docs:library:search', 'docs:read:print', 'docs:read:export', 'docs:read:revise'], tab.id);
  }
});

// Sizes in mm or inch (DOC-090): lengths only, what is shown only
import { shownSize, shownText } from './src/documents/sizes.js';
test('a length is shown in the chosen unit, anything else as written', () => {
  assert.deepEqual(shownSize(25.4, 'mm', 'in'), ['1', 'in']);
  assert.deepEqual(shownSize(2, 'in', 'mm'), ['50.8', 'mm']);
  assert.deepEqual(shownSize(5, 'N', 'in'), [5, 'N']);
  assert.deepEqual(shownSize(5, 'mm', ''), [5, 'mm']);
  assert.equal(shownText({ value: 12.7, unit: 'mm', text: '12.7 mm' }, 'in'), '0.5 in');
  assert.equal(shownText({ text: 'Steel' }, 'in'), 'Steel');
  const unit = { title: 'Wall', modality: 'shall', check: { op: '>=', limit: 2, unit: 'mm' } };
  assert.equal(requirementText(unit, 'Wall', pageWords('en'), (value, units) => shownSize(value, units, 'in')), 'Wall: shall be at least 0.07874 in.');   // four figures: a tolerance keeps its size (R2-U09)
  assert.deepEqual(shownSize(0.01, 'mm', 'in'), ['0.0003937', 'in']);   // never rounded to 0
  assert.deepEqual(shownSize(3, 'um', 'mm'), ['0.003', 'mm']);
});
