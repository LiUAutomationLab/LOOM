// A file opened from disk stays linked to its original: a save writes it too (originalFiles.js), unless something else changed it.
import assert from 'node:assert/strict';
import test from 'node:test';
import { link, linkOf, links, supported, unlink, writeBack, writtenNotice } from './src/originalFiles.js';

// a stand-in for a FileSystemFileHandle
function fake(text, { permission = 'granted', failWrite = false } = {}) {
  let data = text, modified = 1000;
  return {
    name: 'plate.mt',
    async queryPermission() { return permission; }, async requestPermission() { return permission; },
    async getFile() { const content = data, lastModified = modified; return { lastModified, name: 'plate.mt', async text() { return content; } }; },
    async createWritable() { if (failWrite) throw new Error('disk full'); let buffer = ''; return { async write(part) { buffer += part; }, async close() { data = buffer; modified += 1; } }; },
    changeElsewhere(next) { data = next; modified += 10; },
    get data() { return data; },
  };
}
const open = async (path, handle) => link(path, handle, await handle.getFile());

test('there is no handle API in a plain page: the file is opened as a copy', () => assert.equal(supported(), false));

test('a save writes the original, keeping its line endings, and the next save still can', async () => {
  const handle = fake('MT Plate {\r\n}\r\n');
  assert.equal(await open('User Library/Plate/Plate.mt', handle), 'plate.mt');
  assert.deepEqual(await writeBack('User Library/Plate/Plate.mt', 'MT Plate {\n  descriptor { }\n}\n'), { status: 'written', name: 'plate.mt' });
  assert.equal(handle.data, 'MT Plate {\r\n  descriptor { }\r\n}\r\n');   // the original used CRLF
  assert.equal((await writeBack('User Library/Plate/Plate.mt', 'MT Plate { second }\n')).status, 'written');   // its own write is not "changed elsewhere"
  assert.equal(handle.data, 'MT Plate { second }\r\n');
  assert.match(writtenNotice({ status: 'written', name: 'plate.mt' }), /original plate\.mt updated/);
});

test('an original changed outside the Studio is left alone and the link is dropped', async () => {
  const handle = fake('MT Plate { one }\n');
  await open('User Library/Plate/Plate.mt', handle);
  handle.changeElsewhere('MT Plate { edited in another program }\n');
  const result = await writeBack('User Library/Plate/Plate.mt', 'MT Plate { mine }\n');
  assert.deepEqual(result, { status: 'changed', name: 'plate.mt' });
  assert.equal(handle.data, 'MT Plate { edited in another program }\n');   // not overwritten
  assert.equal(await linkOf('User Library/Plate/Plate.mt'), null);
  assert.equal((await writeBack('User Library/Plate/Plate.mt', 'x')).status, 'none');
  assert.match(writtenNotice(result), /left as it is and is no longer linked/);
});

test('a touched but identical original is not a conflict', async () => {
  const handle = fake('MT Plate { same }\n');
  await open('User Library/Plate/Same.mt', handle);
  handle.changeElsewhere('MT Plate { same }\n');   // saved again by another program with the same text: the time moved, the words did not
  assert.equal((await writeBack('User Library/Plate/Same.mt', 'MT Plate { same }\n')).status, 'written');
});

test('a refused permission writes nothing and says so; a failing disk is reported', async () => {
  const refused = fake('a\n', { permission: 'denied' });
  await open('User Library/Plate/Refused.mt', refused);
  const denied = await writeBack('User Library/Plate/Refused.mt', 'b\n');
  assert.equal(denied.status, 'denied'); assert.equal(refused.data, 'a\n');
  assert.match(writtenNotice(denied), /did not allow writing/);
  const broken = fake('a\n', { failWrite: true });
  await open('User Library/Plate/Broken.mt', broken);
  const failed = await writeBack('User Library/Plate/Broken.mt', 'b\n');
  assert.equal(failed.status, 'failed'); assert.match(writtenNotice(failed), /could not be written: disk full/);
});

test('unlinking, and the list of what is linked', async () => {
  const handle = fake('a\n');
  await open('User Library/Plate/Listed.mt', handle);
  assert.ok((await links()).has('User Library/Plate/Listed.mt'));
  await unlink('User Library/Plate/Listed.mt');
  assert.ok(!(await links()).has('User Library/Plate/Listed.mt'));
  assert.equal((await writeBack('User Library/Plate/Listed.mt', 'b')).status, 'none');
  assert.equal(writtenNotice({ status: 'none' }), '');
});
