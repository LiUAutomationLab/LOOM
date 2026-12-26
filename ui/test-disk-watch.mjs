import assert from 'node:assert/strict';
import test from 'node:test';

globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.window = globalThis.window || { dispatchEvent() {}, addEventListener() {}, removeEventListener() {} };
const { AGAIN_MS, compareDisk, keepWithDisk, watchDisk } = await import('./src/diskWatch.js');
const fresh = () => ({ library: undefined, maybe: new Map(), told: new Map() });

test('the first answer is only remembered; a different list is told of', () => {
  const seen = fresh();
  assert.equal(compareDisk(seen, { library: 'a' }, () => null).library, false);
  assert.equal(compareDisk(seen, { library: 'a' }, () => null).library, false);
  assert.equal(compareDisk(seen, { library: 'b' }, () => null).library, true);
});

test('an open file is told of after two looks that agree, and once per version', () => {
  const seen = fresh(), look = (hash, mine) => compareDisk(seen, { library: 'a', files: { 'A.mt': hash } }, () => mine);
  assert.deepEqual(look('1', '1').files, []);
  const first = look('2', '1');
  assert.deepEqual([first.files, first.again], [[], true]);
  assert.deepEqual(look('2', '1').files, [{ path: 'A.mt', hash: '2' }]);
  assert.deepEqual(look('2', '1').files, [], 'told already (unsaved changes kept the old text)');
  look('3', '1');
  assert.deepEqual(look('3', '1').files, [{ path: 'A.mt', hash: '3' }]);
});

test('a save on its way, a model still building and a deleted file are not changes', () => {
  const seen = fresh(), look = (hash, mine) => compareDisk(seen, { library: 'a', files: { 'A.mt': hash } }, () => mine).files;
  look('2', '1');
  assert.deepEqual(look('2', '2'), [], 'the save was answered between the two looks');
  assert.deepEqual([look('3', null), look('3', null)], [[], []]);
  assert.deepEqual([look(null, '2'), look(null, '2')], [[], []]);
});

test('the watch asks for the open files, looks again soon after a difference, and stops', async () => {
  const told = [], asked = [], timers = [];
  let library = 'a', hash = '1';
  const env = { document: { visibilityState: 'visible', addEventListener() {}, removeEventListener() {} }, addEventListener() {}, removeEventListener() {},
    dispatchEvent: event => told.push([event.type, event.detail.path]), setTimeout: (run, wait) => { timers.push({ run, wait }); return timers.length; }, clearTimeout() {} };
  const drop = keepWithDisk('User Library/A/A.mt', () => '1');
  const stop = watchDisk({ env, ask: async url => { asked.push(url); return { library, files: { 'User Library/A/A.mt': hash } }; } });
  const settle = () => new Promise(resolve => setTimeout(resolve, 0));
  await settle();
  assert.match(asked[0], /^\/api\/library\/changes\?open=User\+Library%2FA%2FA\.mt$/);
  library = 'b'; hash = '2';
  timers.at(-1).run(); await settle();
  assert.deepEqual(told, [['mt-library-changed', undefined]]);
  assert.equal(timers.at(-1).wait, AGAIN_MS);
  timers.at(-1).run(); await settle();
  assert.deepEqual(told.at(-1), ['mt-file-changed-on-disk', 'User Library/A/A.mt']);
  env.document.visibilityState = 'hidden';
  const count = asked.length;
  timers.at(-1).run(); await settle();
  assert.equal(asked.length, count, 'nothing is asked while the page is hidden');
  stop(); drop();
});
