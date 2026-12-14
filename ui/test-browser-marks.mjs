import assert from 'node:assert/strict';
import test from 'node:test';
import { favouriteItem, tagItems, addBinderEntry, binderEntry, binderLabel, favouriteRows, isFavourite, openableLink, parseTags, removeBinderEntry, renameFavourite, renameTagged, tagCounts, tagsOf, toggleFavourite, withTags } from './src/browserMarks.js';
import { filterModules, moduleMatches } from './src/browserFilter.js';
import { findMatches, findStatus, goTo, stepFind } from './src/browserFind.js';

const box = name => ({ name, class: 'Geometry.Solids.Box' });
const hole = name => ({ name, class: 'Geometry.Operations.HoleSolid' });

test('a star toggles on and off, and the Favorites rows list what still exists, in starred order', () => {
  const one = toggleFavourite([], 'module', 'b'), two = toggleFavourite(one, 'body', 'k1'), three = toggleFavourite(two, 'module', 'a');
  assert.deepEqual(three, ['module:b', 'body:k1', 'module:a']);
  assert.equal(isFavourite(three, 'module', 'a'), true);
  assert.deepEqual(toggleFavourite(three, 'module', 'b'), ['body:k1', 'module:a']);
  const rows = favouriteRows([...three, 'module:gone', 'body:gone'], [box('a'), box('b')], [{ key: 'k1', label: 'Plate' }]);
  assert.deepEqual(rows.map(row => [row.kind, row.name, row.label]), [['module', 'b', 'b'], ['body', 'k1', 'Plate'], ['module', 'a', 'a']]);
  assert.deepEqual(renameFavourite(three, 'a', 'a2'), ['module:b', 'body:k1', 'module:a2']);
});

test('typed tags become single words without repeats, and the tag map follows edits and renames', () => {
  assert.deepEqual(parseTags('draft, Ref  "x"|y draft'), ['draft', 'Ref', 'xy'], 'quotes and bars are dropped, repeats too');
  assert.deepEqual(parseTags('   '), []);
  assert.equal(parseTags('a'.repeat(60))[0].length, 40);
  const tags = withTags(withTags({}, 'a', ['draft', 'ref']), 'b', ['draft']);
  assert.deepEqual(tagsOf(tags, 'a'), ['draft', 'ref']);
  assert.deepEqual(tagsOf(tags, 'zzz'), []);
  assert.deepEqual(withTags(tags, 'b', []), { a: ['draft', 'ref'] }, 'an empty list removes the entry');
  assert.deepEqual(renameTagged(tags, 'a', 'c'), { b: ['draft'], c: ['draft', 'ref'] });
  assert.deepEqual(tagCounts(tags), [{ tag: 'draft', count: 2 }, { tag: 'ref', count: 1 }]);
});

test('the tree filter finds a feature by a tag it carries, and tag: only looks at tags', () => {
  const modules = [box('base'), hole('pin'), box('lid')], tags = { pin: ['Draft'], lid: ['final'], base: ['draft-old'] };
  assert.deepEqual(filterModules(modules, { query: 'draft', tags }).map(module => module.name), ['base', 'pin']);
  assert.deepEqual(filterModules(modules, { query: 'tag:draft', tags }).map(module => module.name), ['base', 'pin']);
  assert.deepEqual(filterModules(modules, { query: 'tag:final hole', tags }).map(module => module.name), [], 'every word still has to match');
  assert.deepEqual(filterModules(modules, { query: 'tag:pin', tags }).map(module => module.name), [], 'a name is not a tag');
  assert.equal(moduleMatches(box('pin'), 'pin'), true, 'no tags given: names still match');
});

test('binder entries are checked as typed, added and removed', () => {
  assert.deepEqual(binderEntry('note', '  Check   margin \n here ').entry, { kind: 'note', title: 'Check margin here', target: '' });
  assert.match(binderEntry('note', '   ').error, /Write/);
  assert.match(binderEntry('link', 'Spec', 'ftp://x').error, /http/);
  assert.match(binderEntry('file', 'Drawing', '').error, /path/);
  assert.match(binderEntry('video', 'x', 'y').error, /note, link or file/);
  const link = binderEntry('link', 'Spec', 'https://example.com/a').entry, file = binderEntry('file', 'Drawing', 'C:/docs/d.pdf').entry;
  const list = addBinderEntry(addBinderEntry([], link), file);
  assert.deepEqual(removeBinderEntry(list, 0), [file]);
  assert.equal(openableLink(link), true);
  assert.equal(openableLink(file), false);
  assert.equal(binderLabel(file), 'Drawing · C:/docs/d.pdf');
});

test('the menu rows toggle the star and offer tags, and clearing tags is a row of its own', () => {
  const add = favouriteItem(['module:a'], 'module', 'b'), remove = favouriteItem(['module:a'], 'module', 'a');
  assert.equal(add.label, 'Add to Favorites');
  assert.deepEqual(add.run.params.favourites, ['module:a', 'module:b']);
  assert.equal(remove.label, 'Remove from Favorites');
  assert.deepEqual(remove.run.params.favourites, []);
  assert.deepEqual(tagItems('a', {}).map(item => item.label), ['Tag…']);
  const tagged = tagItems('a', { a: ['x'], b: ['y'] });
  assert.deepEqual(tagged.map(item => item.label), ['Tags…', 'Remove tags']);
  assert.deepEqual(tagged[1].run.params.tags, { b: ['y'] });
});

test('Find steps forward and back through matches and wraps round', () => {
  const rows = [box('base'), hole('hole_a'), box('lid'), hole('hole_b'), { ...box('plate'), tags: ['hole-ish'] }];
  const found = findMatches(rows, 'hole');
  assert.deepEqual(found, ['hole_a', 'hole_b', 'plate']);
  assert.deepEqual(findMatches(rows, '  '), []);
  assert.deepEqual(findMatches([{ name: 'plate', class: 'Geometry.Solids.Box', bindings: { sizeZ: 'inputs.thickness' } }, { name: 'rib' }], 'thickness'), ['plate']);   // what is written inside a row
  assert.equal(stepFind(found, '', 1), 'hole_a', 'from nothing: the first');
  assert.equal(stepFind(found, '', -1), 'plate', 'backwards from nothing: the last');
  assert.equal(stepFind(found, 'hole_b', 1), 'plate');
  assert.equal(stepFind(found, 'plate', 1), 'hole_a', 'wraps');
  assert.equal(stepFind(found, 'hole_a', -1), 'plate', 'wraps back');
  assert.equal(stepFind([], 'x', 1), null);
  assert.equal(findStatus(found, 'hole_b', 'hole'), '2 of 3');
  assert.equal(findStatus([], '', 'zzz'), 'No match');
  assert.equal(findStatus(found, '', ''), '');
});

test('Go To takes a name exactly, or the only name that starts with or holds the text', () => {
  const rows = [box('Base'), hole('hole_a'), hole('hole_b'), box('lid_top')];
  assert.equal(goTo(rows, 'base'), 'Base');
  assert.equal(goTo(rows, 'lid'), 'lid_top');
  assert.equal(goTo(rows, 'top'), 'lid_top');
  assert.equal(goTo(rows, 'hole'), null, 'two start with it: ambiguous');
  assert.equal(goTo(rows, 'hole_b'), 'hole_b');
  assert.equal(goTo(rows, 'nothing'), null);
  assert.equal(goTo(rows, ''), null);
});
