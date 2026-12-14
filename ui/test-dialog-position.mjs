import assert from 'node:assert/strict';
import test from 'node:test';
import { clampOffset, draggedOffset, readOffset, readSize, resizedBox, saveOffset, saveSize, sizeLimits } from './src/dialogPosition.js';

const store = (initial = {}) => { const data = { ...initial }; return { getItem: key => (key in data ? data[key] : null), setItem: (key, value) => { data[key] = String(value); }, removeItem: key => { delete data[key]; }, data }; };
const home = { left: 300, top: 100, width: 560, height: 400 }, viewport = { width: 1200, height: 800 };

test('a drag moves the dialog by how far the pointer moved', () => {
  assert.deepEqual(draggedOffset({ x: 10, y: -5 }, { x: 100, y: 100 }, { x: 160, y: 80 }), { x: 70, y: -25 });
});

test('a dialog inside the window is left where it is', () => {
  assert.deepEqual(clampOffset({ x: 40, y: 60 }, home, viewport), { x: 40, y: 60 });
});

test('a dialog cannot be dragged off any edge: a grabbable part stays visible', () => {
  assert.deepEqual(clampOffset({ x: -5000, y: -5000 }, home, viewport), { x: 80 - 860, y: -100 });
  assert.deepEqual(clampOffset({ x: 5000, y: 5000 }, home, viewport), { x: 1200 - 80 - 300, y: 800 - 40 - 100 });
});

test('a window smaller than the dialog still gives a valid offset', () => {
  const tiny = clampOffset({ x: 900, y: 900 }, { left: 0, top: 0, width: 560, height: 400 }, { width: 100, height: 30 });
  assert.ok(Number.isFinite(tiny.x) && Number.isFinite(tiny.y));
});

test('a position is remembered by dialog name, and the centre is not stored', () => {
  const storage = store();
  saveOffset(storage, 'Insert', { x: 12, y: -30 });
  assert.deepEqual(readOffset(storage, 'Insert'), { x: 12, y: -30 });
  assert.equal(readOffset(storage, 'Other'), null);
  saveOffset(storage, 'Insert', { x: 0, y: 0 });
  assert.equal(readOffset(storage, 'Insert'), null);
});

test('stored junk and a missing store give no position', () => {
  assert.equal(readOffset(store({ 'mt-dialog-A': 'not json' }), 'A'), null);
  assert.equal(readOffset(store({ 'mt-dialog-A': '{"x":"1","y":2}' }), 'A'), null);
  assert.equal(readOffset(undefined, 'A'), null);
});

const box = { width: 500, height: 400, x: 0, y: 0 }, limits = { minWidth: 300, minHeight: 200, maxWidth: 1000, maxHeight: 700 };

test('dragging the right edge grows the dialog to the right: the left side stays where it was', () => {
  const next = resizedBox(box, 'e', { x: 100, y: 0 }, limits);
  assert.deepEqual(next, { width: 600, height: 400, x: 50, y: 0 });   // centred: half the growth moves the centre, so the left edge is fixed
});

test('dragging the left edge grows it to the left; the right side stays', () => {
  assert.deepEqual(resizedBox(box, 'w', { x: -100, y: 0 }, limits), { width: 600, height: 400, x: -50, y: 0 });
});

test('top and bottom edges work the same way, and a corner does both', () => {
  assert.deepEqual(resizedBox(box, 's', { x: 0, y: 60 }, limits), { width: 500, height: 460, x: 0, y: 30 });
  assert.deepEqual(resizedBox(box, 'n', { x: 0, y: -60 }, limits), { width: 500, height: 460, x: 0, y: -30 });
  assert.deepEqual(resizedBox(box, 'se', { x: 40, y: 40 }, limits), { width: 540, height: 440, x: 20, y: 20 });
});

test('a dialog cannot be made smaller than something usable or bigger than the window, and the fixed side still holds', () => {
  assert.deepEqual(resizedBox(box, 'e', { x: -900, y: 0 }, limits), { width: 300, height: 400, x: -100, y: 0 });
  assert.deepEqual(resizedBox(box, 'w', { x: -900, y: 0 }, limits), { width: 1000, height: 400, x: -250, y: 0 });
  assert.equal(resizedBox(box, 's', { x: 0, y: 5000 }, limits).height, 700);
});

test('limits follow the window and stay valid in a tiny one', () => {
  assert.deepEqual(sizeLimits({ width: 1200, height: 800 }), { minWidth: 300, minHeight: 200, maxWidth: 1176, maxHeight: 776 });
  const tiny = sizeLimits({ width: 200, height: 150 });
  assert.ok(tiny.minWidth <= tiny.maxWidth + 1 && tiny.minHeight <= tiny.maxHeight + 1);
});

test('a size is remembered by dialog name and cleared with null; junk gives none', () => {
  const storage = store();
  saveSize(storage, 'Insert', { width: 640, height: 480 });
  assert.deepEqual(readSize(storage, 'Insert'), { width: 640, height: 480 });
  assert.equal(readSize(storage, 'Other'), null);
  saveSize(storage, 'Insert', null);
  assert.equal(readSize(storage, 'Insert'), null);
  assert.equal(readSize(store({ 'mt-dialog-size-A': '{"width":0,"height":5}' }), 'A'), null);
  assert.equal(readSize(undefined, 'A'), null);
});
