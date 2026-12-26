// reveal() scrolls only the nearest scrolling box (src/reveal.js). element.scrollIntoView() also scrolls the panels around it, overflow: hidden
// ones included, and moved the whole Studio window up during a Chat build (2026-12-22): nothing in the interface may call it again.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { shift } from './src/reveal.js';

test('nearest moves only as far as needed, and not at all when it shows', () => {
  assert.equal(shift(120, 140, 100, 200), 0);
  assert.equal(shift(190, 230, 100, 200), 30);
  assert.equal(shift(80, 95, 100, 200), -20);
  assert.equal(shift(50, 300, 100, 200), 0);          // larger than the view and covering it
  assert.equal(shift(150, 400, 100, 200), 50);        // larger than the view, its top shows first
});

test('start, end and center line it up', () => {
  assert.equal(shift(300, 320, 100, 200, 'start'), 200);
  assert.equal(shift(300, 320, 100, 200, 'end'), 120);
  assert.equal(shift(300, 320, 100, 200, 'center'), 160);
});

test('no file in the interface calls element.scrollIntoView', () => {
  const found = [];
  const walk = dir => { for (const name of readdirSync(dir)) { const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path);
    else if (/\.(jsx?|mjs)$/.test(name) && name !== 'reveal.js') readFileSync(path, 'utf8').split('\n').forEach((line, at) => {
      if (/\.scrollIntoView\s*(\?\.)?\(/.test(line) && !/EditorView\.scrollIntoView/.test(line)) found.push(`${path}:${at + 1}`);
    }); } };
  walk('src');
  assert.deepEqual(found, [], 'use reveal() from src/reveal.js');
});
