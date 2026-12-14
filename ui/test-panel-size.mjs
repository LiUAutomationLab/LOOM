import assert from 'node:assert/strict';
import test from 'node:test';
import { clampSize, draggedSize, keyedSize, limitFor, readSize, saveSize } from './src/panelSize.js';

const store = (initial = {}) => { const data = { ...initial }; return { getItem: key => (key in data ? data[key] : null), setItem: (key, value) => { data[key] = String(value); }, data }; };

test('a width stays between the limits and is a whole number', () => {
  assert.equal(clampSize(100, 260, 640), 260);
  assert.equal(clampSize(900, 260, 640), 640);
  assert.equal(clampSize(300.6, 260, 640), 301);
});

test('dragging the left edge of a right-hand panel to the left makes it wider', () => {
  assert.equal(draggedSize(340, 800, 700, -1, 260, 640), 440);
  assert.equal(draggedSize(340, 800, 900, -1, 260, 640), 260);   // dragged right: narrower, stops at the minimum
  assert.equal(draggedSize(340, 800, 0, -1, 260, 640), 640);     // dragged far left: stops at the maximum
});

test('dragging the right edge of a left-hand panel to the right makes it wider', () => {
  assert.equal(draggedSize(230, 230, 300, 1, 180, 520), 300);
  assert.equal(draggedSize(230, 230, 100, 1, 180, 520), 180);
});

test('arrow keys move the edge, shift moves it further, End jumps to the limit, other keys do nothing', () => {
  assert.equal(keyedSize(340, 'ArrowLeft', -1, 260, 640), 356);    // left edge of a right panel: left grows it
  assert.equal(keyedSize(340, 'ArrowRight', -1, 260, 640), 324);
  assert.equal(keyedSize(340, 'ArrowLeft', -1, 260, 640, true), 404);
  assert.equal(keyedSize(230, 'ArrowRight', 1, 180, 520), 246);
  assert.equal(keyedSize(340, 'End', -1, 260, 640), 260);
  assert.equal(keyedSize(340, 'a', -1, 260, 640), null);
});

test('a remembered width is used only when it is usable', () => {
  assert.equal(readSize(store({ k: '420' }), 'k', 340, 260, 640), 420);
  assert.equal(readSize(store(), 'k', 340, 260, 640), 340);
  assert.equal(readSize(store({ k: 'wide' }), 'k', 340, 260, 640), 340);
  assert.equal(readSize(store({ k: '9000' }), 'k', 340, 260, 640), 340);
  assert.equal(readSize(store({ k: '' }), 'k', 340, 260, 640), 340);
  assert.equal(readSize({ getItem() { throw new Error('blocked'); } }, 'k', 340, 260, 640), 340);
});

test('saving survives storage that refuses', () => {
  const ok = store(); saveSize(ok, 'k', 400); assert.equal(ok.data.k, '400');
  assert.doesNotThrow(() => saveSize({ setItem() { throw new Error('full'); } }, 'k', 400));
  assert.doesNotThrow(() => saveSize(undefined, 'k', 400));
});

test('a panel never takes more than its share of a small window', () => {
  assert.equal(limitFor(640, 1600), 640);
  assert.equal(limitFor(640, 800), 480);
});
