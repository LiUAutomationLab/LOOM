import test from 'node:test';
import assert from 'node:assert/strict';
import { isDwg, readDwg } from './src/sketch/dwgFiles.js';

test('a DWG is told apart by its name or its first bytes', () => {
  const bytes = text => [...text].map(letter => letter.charCodeAt(0));
  assert.ok(isDwg('Plan.DWG') && isDwg('plan.dxf', bytes('AC1032')));
  assert.ok(!isDwg('plan.dxf', bytes('  0\r\nS')) && !isDwg('', []));
});

test('a DWG comes back as DXF text, or with the words that say what to do', async () => {
  const said = (ok, body) => async () => ({ ok, json: async () => body });
  assert.equal(await readDwg({}, said(true, { text: '0\nSECTION' })), '0\nSECTION');
  await assert.rejects(readDwg({}, said(false, { error: 'LibreDWG is not on this computer' })), /not on this computer/);
});
