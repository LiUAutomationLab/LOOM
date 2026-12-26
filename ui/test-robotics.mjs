// The Robotics workspace (commandMap.js, robotics/pages.js): every ribbon button opens a page that exists, every page is reachable from
// the ribbon, and each page says what the open model must have. Run: node test-robotics.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const map = readFileSync('src/commandMap.js', 'utf8');
const pagesSource = readFileSync('src/robotics/pages.js', 'utf8');
const pages = Object.fromEntries([...pagesSource.matchAll(/^  (\w+): \{ title: '([^']+)', tab: '(\w+)', needs: '(\w+)'/gm)].map(m => [m[1], { title: m[2], tab: m[3], needs: m[4] }]));
const actions = [...map.matchAll(/action: 'robot:([\w-]+)(?::[\w:-]+)?'/g)].map(m => m[1]);

test('every Robotics button opens a page that exists', () => {
  assert.ok(actions.length >= 40, `${actions.length} robot actions`);
  const unknown = [...new Set(actions)].filter(page => !pages[page] && page !== 'example');   // robot:example:<name> opens a library model (App.jsx, command 'example:')
  assert.deepEqual(unknown, [], 'buttons whose page is missing fall back to the overview');
});

test('every page can be reached from the ribbon', () => {
  const reached = new Set(actions);
  assert.deepEqual(Object.keys(pages).filter(page => !reached.has(page)), []);
});

test('each page says what the model must have', () => {
  for (const [page, { needs }] of Object.entries(pages)) assert.ok(['arm', 'joints', 'parts', 'none'].includes(needs), `${page}: ${needs}`);
});

test('Robotics words that clash with other workspaces have keys of their own', () => {
  const titles = Object.values(pages).map(p => p.title);
  assert.ok(titles.includes('Jog joints') && titles.includes('Floor route'), 'not the sheet-metal Jog or the production Route');
  assert.doesNotMatch(map, /label: 'Jog', icon: 'Move3d'/);
});
