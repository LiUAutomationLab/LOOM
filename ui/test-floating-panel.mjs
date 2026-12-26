// Panels that float over the 3D view can be moved by their header and folded down to it (floatingPanel.jsx), and none is pinned from
// the ribbon to the status bar whatever its page holds (the Robotics panel was: a short page left a long empty card over the view).
// Run: node test-floating-panel.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const store = new Map();
globalThis.window = { innerWidth: 1200, innerHeight: 800, sessionStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) }, localStorage: { getItem: () => null, setItem() {}, removeItem() {} }, addEventListener() {}, removeEventListener() {}, dispatchEvent() {} };
globalThis.localStorage = globalThis.window.localStorage;
const { placeWithin } = await import('./src/floatingPlace.js');

test('a moved panel keeps its header inside the window', () => {
  const view = { width: 1000, height: 700 };
  assert.deepEqual(placeWithin({ x: 120.4, y: 80.6 }, 300, view), { x: 120, y: 81 });
  assert.deepEqual(placeWithin({ x: -50, y: -20 }, 300, view), { x: 0, y: 0 });
  assert.deepEqual(placeWithin({ x: 900, y: 690 }, 300, view), { x: 700, y: 660 }, 'right edge and bottom: the header stays in reach');
  assert.deepEqual(placeWithin({ x: 50, y: 50 }, 1400, view), { x: 0, y: 50 }, 'a panel wider than the window stands at its left edge');
});

const files = [];
const walk = dir => { for (const name of readdirSync(dir)) { const path = join(dir, name); if (statSync(path).isDirectory()) walk(path); else if (/\.jsx$/.test(name)) files.push(path); } };
walk('src');
const FLOATING = /className="(fold-player|analysis-panel|edit-in-context)[" ]|className=\{`(fold-player|analysis-panel|edit-in-context)[ `]/;

test('every floating panel is moved by its header and can fold', () => {
  const panels = files.filter(file => FLOATING.test(readFileSync(file, 'utf8')));
  assert.ok(panels.length >= 13, `found ${panels.length} floating panels`);
  for (const file of panels) {
    const source = readFileSync(file, 'utf8');
    assert.match(source, /useFloatingPanel\('[\w-]+'\)/, `${file}: uses useFloatingPanel`);
    assert.match(source, /ref=\{float\.ref\}/, `${file}: the panel root carries float.ref`);
    assert.match(source, /\{\.\.\.float\.grip\}/, `${file}: its header is the grip`);
    assert.match(source, /\{float\.foldButton\}/, `${file}: it has the fold button`);
    assert.doesNotMatch(source, /className="(fold-player|analysis-panel|edit-in-context)[" ]/, `${file}: the root takes float.className`);
  }
});

test('the Robotics panel is as tall as its page, not pinned to the bottom', () => {
  const css = readFileSync('src/robotics/robotics.css', 'utf8');
  const rule = css.match(/^\.fold-player\.robo-panel \{[^}]*\}/m)[0];
  assert.match(rule, /bottom: auto/);
  assert.match(rule, /max-height: calc\(100vh - var\(--robo-top, 150px\) - 96px\)/);
  assert.doesNotMatch(rule, /bottom: 44px/);
});
