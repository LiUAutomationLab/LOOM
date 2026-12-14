// 2026-12-09 (user report): clicking a face on StorageBox selected only `plastic` (the Assign material that makes the output) in the Browser,
// not `block`, the step that made the face. The 3D view now sends the clicked face's maker to the Browser once faceMakers.js knows it.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { faceIndexOf } from './src/faceMakers.js';

test('the view sends the clicked face maker to the Browser, only for that pick', () => {
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /const \[clickedFace, setClickedFace\] = useState\(''\)/);
  assert.match(view, /row\.kind === 'face' && row\.meshId && row\.face >= 0/);
  assert.match(view, /!selectedObjectIds\.includes\(meshId\)/);   // the face must be on the body that is selected
  assert.match(view, /const maker = makerOfFace\(meshId, Number\(face\)\)\?\.module;/);
  assert.match(view, /maker && faceSent\.current === asked/);       // a later pick wins
  assert.match(view, /\}, \[sceneKey, clickedFace\]\);/);
});

test('faceIndexOf finds the face of a triangle', () => {
  assert.equal(faceIndexOf([2, 4, 6], 0), 0);
  assert.equal(faceIndexOf([2, 4, 6], 3), 1);
  assert.equal(faceIndexOf([2, 4, 6], 6), -1);
});
