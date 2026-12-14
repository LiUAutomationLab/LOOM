// Every open file shares one request per class list, and a library change asks again once for all of them.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createLibraryLists } from './src/libraryLists.js';

function setup(fail = new Set()) {
  const asked = [], target = new EventTarget();
  const fetchList = command => { asked.push(command); return fail.has(command) ? Promise.reject(new Error('down')) : Promise.resolve([`${command}#${asked.length}`]); };
  return { asked, target, lists: createLibraryLists(fetchList, target) };
}

test('two open files share one catalog and one symbols request', async () => {
  const { asked, lists } = setup(), seen = [];
  lists.subscribe(next => seen.push(next)); lists.subscribe(next => seen.push(next));
  assert.deepEqual(asked, ['module.catalog', 'module.symbols']);
  assert.equal(seen[0], seen[1]);
  assert.deepEqual(await seen[1].catalog, ['module.catalog#1']);
});

test('a library change loads once for every open file', () => {
  const { asked, target, lists } = setup(), seen = [];
  lists.subscribe(next => seen.push(next)); lists.subscribe(next => seen.push(next));
  target.dispatchEvent(new Event('mt-library-changed'));
  assert.equal(asked.length, 4);
  assert.equal(seen.length, 4);
  assert.equal(seen[2], seen[3]);
  assert.notEqual(seen[0], seen[2]);
});

test('closed files stop hearing, and stale lists are dropped when none is open', () => {
  const { asked, target, lists } = setup(), seen = [];
  const stop = lists.subscribe(next => seen.push(next));
  stop();
  target.dispatchEvent(new Event('mt-library-changed'));
  assert.equal(asked.length, 2);   // nobody to show them to
  lists.subscribe(next => seen.push(next));
  assert.equal(asked.length, 4);   // the next file to open loads the new lists
  assert.equal(seen.length, 2);
});

test('a failed request is not kept', async () => {
  const { asked, lists } = setup(new Set(['module.symbols'])), seen = [];
  lists.subscribe(next => seen.push(next));
  await assert.rejects(seen[0].symbols);
  await new Promise(resolve => setTimeout(resolve, 0));
  lists.subscribe(next => seen.push(next));
  assert.equal(asked.length, 4);
});
