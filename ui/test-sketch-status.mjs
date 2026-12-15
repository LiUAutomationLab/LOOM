// The sketch's state in words (sketchStatus.js): design tools audit SK-037, SK-040, SK-076, SK-077, SK-078, SK-079, SK-082 (2026-12-08).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { danglingCount, danglingPart, filterBadge, openPart, sketchCounts, sketchState, unreadValue } from './src/sketch/sketchStatus.js';
import { edgesOf, openLabel, pointsOf, readSketch } from './src/sketch/sketchModel.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('SK-076: an empty sketch says Empty, not Fully defined', () => {
  assert.deepEqual(sketchState({ empty: true, solved: { solved: true, dof: 0 } }), { text: 'Empty', tone: 'empty' });
  assert.equal(sketchState({ solved: { solved: true, dof: 0 } }).text, 'Fully defined');
  assert.match(read('./src/sketch/SketchEditor.jsx'), /sketchState\(\{ solved, empty: !model\.items\.length/);
});

test('SK-078: No solution and Over defined, as SolidWorks says them', () => {
  assert.deepEqual(sketchState({ solved: { solved: false } }), { text: 'No solution', tone: 'bad' });
  assert.equal(sketchState({ solved: { solved: true, dof: 0, redundant: ['x'] }, redundantText: 'Horizontal: L1' }).text, 'Over defined: Horizontal: L1 repeats the others');
  assert.equal(sketchState({ solved: { solved: true, dof: 2 } }).text, '2 degrees free');
  assert.equal(sketchState({ solved: { solved: true, dof: 1 }, held: 1 }).text, '1 degree free (1 point held where typed, not by a relation)');
  for (const path of ['./src/sketch/SketchEditor.jsx', './src/sketch/SketchProperties.jsx']) {
    const text = read(path);
    assert.ok(!/'Relations conflict'|'over-constrained'|`Over-defined:/.test(text), `${path} still has the old words`);
  }
});

test('SK-037: an open profile keeps its state and says how many ends are open', () => {
  const solved = { solved: true, dof: 3, closed: false, path_ok: true, open_paths: 1, inspect: { loose_ends: ['p1', 'p4'] } };
  assert.equal(sketchState({ solved }).text, '3 degrees free');      // the state is not replaced
  assert.equal(openPart(solved, true, openLabel), 'open at 2 ends');
  assert.equal(openPart({ ...solved, inspect: {} }, true, openLabel), 'open path');
  assert.equal(openPart(solved, false, openLabel), '');
  const editor = read('./src/sketch/SketchEditor.jsx');
  assert.match(read('./src/sketch/SketchStatusBar.jsx'), /<span className=\{`sk-state \$\{statusTone\}`\}>\{status\}<\/span>/, 'the state is always shown');      // the chip moved out of the editor (audit SK-046)
  assert.match(editor, /\(panel === 'inspect' \|\| open\) && \(solved\?\.inspect\?\.loose_ends/, 'open ends are marked on the drawing');
  assert.match(read('./src/sketch/sketch.css'), /\.sk-open-end \{/);
});

test('SK-082: the selection filter is named in the chip', () => {
  assert.equal(filterBadge({}), '');
  assert.equal(filterBadge({ selPoints: false, selDims: false }), 'Picks: no points, no dimensions');
  assert.match(read('./src/sketch/SketchStatusBar.jsx'), /sk-state sk-filter/);      // the chip moved out of the editor (audit SK-046)
});

test('SK-077: relations that name a missing shape are counted as dangling, in their own colour', () => {
  assert.equal(danglingCount([{ status: 'ok' }, { status: 'dangling' }, { status: 'dangling' }]), 2);
  assert.equal(danglingPart(0), '');
  assert.equal(danglingPart(2), '2 dangling');
  const css = read('./src/sketch/sketch.css');
  assert.match(read('./src/styles.css'), /--sk-dangling:/);
  assert.match(css, /\.sk-state\.dangling \{ color: var\(--sk-dangling\)/);
  assert.match(css, /\.sk-rel-status\.dangling \{ color: var\(--sk-dangling\)/);
});

test('SK-040: a value that cannot be read is named and selected', () => {
  const m = readSketch(['point a 0 0', 'point b 1 0', 'line l a b', 'dim distance a b #0', 'dim dx a b #1'], ['10 mm', 'w = nonsense']);
  const out = unreadValue(m, [0.01, NaN], []);
  assert.match(out.message, /^The dimension w could not be read/);
  assert.equal(out.key, `r:${m.items.findIndex(item => item.t === 'dim' && item.value === '#1')}`);
  assert.equal(unreadValue(m, [0.01, 0.02], []), null);
  assert.match(unreadValue({ ...m, dims: ['10 mm', 'oops'] }, [0.01, NaN], []).message, /^The dimension "oops"/);
  assert.match(read('./src/sketch/SketchEditor.jsx'), /if \(unread\) \{ setProblem\(unread\.message\); if \(unread\.key\) setSelection/);
});

test('SK-079: the status bar counts the sketch while it is open', () => {
  const m = readSketch(['point a 0 0', 'point b 1 0', 'line l a b', 'dim distance a b #0'], ['10 mm']);
  const counts = sketchCounts(m, { solved: true, dof: 2 }, { edgesOf, pointsOf });
  assert.equal(counts.text, '1 shape · 2 points · 1 dimension · 2 degrees free');
  const bar = read('./src/StatusBar.jsx');
  assert.match(bar, /'mt-sketch-stats'/);
  assert.match(bar, /\{stats && name && !sketchStats && <>/, 'the 3D counts step aside');
  assert.match(read('./src/sketch/SketchEditor.jsx'), /new CustomEvent\('mt-sketch-stats', \{ detail: null \}\)/, 'and come back when the sketch closes');
});
