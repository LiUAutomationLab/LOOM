import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { askPlace } from './src/askPlace.js';

const view = { w: 1200, h: 800 }, read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('the bar sits above the menu and covers none of it', () => {
  const place = askPlace({ left: 400, top: 300, width: 220 }, 40, view);
  assert.deepEqual(place, { left: 378, top: 254, width: 264, menuTop: null, menuMax: null });
});

test('at the top of the window the menu moves down instead of being covered; at the sides the bar stays on screen', () => {
  const place = askPlace({ left: 4, top: 10, width: 220 }, 40, view);
  assert.deepEqual([place.top, place.menuTop, place.menuMax, place.left], [8, 54, 738, 8]);
  assert.equal(askPlace({ left: 976, top: 300, width: 220 }, 40, view).left, 1200 - 8 - 264);
});

test('Ask is the first row of both menus, and a component shows its state after its part', () => {
  const scene = read('./src/ThreeWireframe.jsx'), tree = read('./src/BrowserTree.jsx');
  assert.ok(scene.indexOf('Ask about this part') < scene.indexOf("'Open part in new tab'"));
  assert.ok(tree.indexOf('Ask about this part') < tree.indexOf('Activate component'));
  assert.match(tree, /<small>\{note \?\?[^\n]*<\/small>\{tag && <PartState /);
});

test('component rows share three columns: every state mark has one width, and the count stands beside the name', () => {
  const css = read('./src/styles.css'), tree = read('./src/BrowserTree.jsx');
  assert.match(css, /\.browser-part-state \{ flex: none; width: 20px/);
  assert.match(css, /has\(> \.browser-part-state\) > small \{ flex: 0 0 /);
  assert.match(tree, /className="browser-times"/);
});
