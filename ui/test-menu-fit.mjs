import assert from 'node:assert/strict';
import test from 'node:test';
import { menuFit, submenuFit } from './src/menuFit.js';

const win = { w: 1000, h: 768 };

test('a sub-menu that fits stays where it is', () => {
  assert.deepEqual(submenuFit({ top: 100, bottom: 400, right: 600 }, win), { dy: 0, flip: false, maxHeight: 760 });
});

test('a sub-menu opened low moves up until its last row is on the screen (Quick snaps, right-click low in the sketch)', () => {
  const fit = submenuFit({ top: 559, bottom: 1019, right: 700 }, win);
  assert.equal(fit.dy, 1019 - (768 - 4));
  assert.ok(559 - fit.dy + 460 <= 764);
});

test('a sub-menu taller than the window is capped to the window and starts at its top', () => {
  const fit = submenuFit({ top: 300, bottom: 1300, right: 700 }, win);
  assert.equal(fit.maxHeight, 760);
  assert.equal(fit.dy, 300 - 4);                       // top edge at the gap, scrolls inside
});

test('a sub-menu past the right edge opens to the left', () => {
  assert.equal(submenuFit({ top: 100, bottom: 200, right: 1100 }, win).flip, true);
});

// Audit PF-018 (2026-12-08): the face right-click menu was clipped at the top and the bottom of the window. The menu itself (not only its sub-menus) is kept on the screen.
test('a right-click menu that fits stays where the pointer put it', () => {
  assert.deepEqual(menuFit({ top: 100, bottom: 400, left: 200, right: 420 }, win), { top: null, left: null, maxHeight: null });
});

test('a right-click menu opened low or far right moves up and left until all of it shows', () => {
  const fit = menuFit({ top: 600, bottom: 900, left: 900, right: 1120 }, win);
  assert.equal(fit.top, 768 - 300 - 4);
  assert.equal(fit.left, 1000 - 220 - 4);
  assert.equal(fit.maxHeight, null);
});

test('a right-click menu taller than the window starts at its top and scrolls inside it', () => {
  assert.deepEqual(menuFit({ top: 200, bottom: 1200, left: 10, right: 230 }, win), { top: 4, left: null, maxHeight: 760 });
  assert.equal(menuFit({ top: -20, bottom: 300, left: 10, right: 230 }, win).top, 4);   // above the window: brought down
});

test('the 3D view menu uses the fit (SceneMenu.fitMenu)', async () => {
  const { readFileSync } = await import('node:fs');
  const source = readFileSync(new URL('./src/SceneMenu.jsx', import.meta.url), 'utf8');
  assert.match(source, /fit = menuFit\(box, \{ w: window\.innerWidth, h: window\.innerHeight \}\)/);
  assert.match(source, /overflowY = 'auto'/);
});

test('the sub-menu of a menu that scrolls stands on the window beside it, whole', async () => {
  const { submenuOnWindow } = await import('./src/menuFit.js');
  const menu = { left: 320, right: 537, top: 4, bottom: 696 }, row = { top: 408, bottom: 440 }, win = { w: 1100, h: 700 };
  assert.deepEqual(submenuOnWindow({ left: 533, right: 743, top: 404, bottom: 604 }, row, menu, win), { left: 539, top: 404 });
  assert.deepEqual(submenuOnWindow({ left: 533, right: 743, top: 404, bottom: 854 }, row, menu, win), { left: 539, top: 246 });      // moved up to fit
  assert.equal(submenuOnWindow({ left: 533, right: 743, top: 404, bottom: 604 }, row, { ...menu, left: 800, right: 1017 }, win).left, 588);      // no room on the right
});
