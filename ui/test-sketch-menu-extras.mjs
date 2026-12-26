// Design tools audit 2026-12-08: the sketch's right-click menu (SK-042), Enter repeats the last tool (SK-084), double-click selects a chain
// (SK-081), and the short words of the notes and hints (SK-043, SK-045, SK-050).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { contextItems, pushRecent } from './src/sketch/sketchMenus.js';
import { enterAction } from './src/sketch/sketchInput.js';
import * as hints from './src/sketch/sketchHints.js';
import { readSource } from './testSource.mjs';

const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const editor = read('./src/sketch/SketchEditor.jsx'), keys = read('./src/sketch/sketchKeyHandler.js');      // the key handler (audit SK-046)
const line = (name, a, b) => ({ name, t: 'line', a, b });

test('SK-042: an icon row on top, Recent commands and Properties', () => {
  const items = contextItems({ target: { kind: 'edge', name: 'l1' }, edges: [line('l1', 'p1', 'p2')], dimension: true, recent: [{ name: 'circle', label: 'Circle' }, { name: 'line', label: 'Line' }] });
  const row = items[0];
  assert.equal(row.id, 'quick-row');
  assert.deepEqual(row.row.map(item => item.id), ['rel:horizontal', 'rel:vertical', 'q-dimension', 'q-construction']);
  assert.deepEqual(row.row.find(item => item.id === 'q-dimension').run, { type: 'action', name: 'dimension' });
  const recent = items.find(item => item.id === 'recent');
  assert.deepEqual(recent.children.map(child => child.run), [{ type: 'action', name: 'tool', arg: 'circle' }, { type: 'action', name: 'tool', arg: 'line' }]);
  assert.deepEqual(items.find(item => item.id === 'properties').run, { type: 'action', name: 'properties' });
  assert.equal(contextItems({ tool: 'line' }).some(item => item.id === 'quick-row' || item.id === 'properties'), false, 'empty paper: neither');
  assert.match(read('./src/SceneMenu.jsx'), /if \(item\.row\) return <div key=\{item\.id\} className="menu-icon-row"/);
  for (const name of ["run.name === 'tool'", "run.name === 'dimension'", "run.name === 'properties'"]) assert.ok(read('./src/sketch/sketchPointer.js').includes(name), name);      // moved out of the editor (audit SK-046)
});

test('SK-084: Enter repeats the last drawing tool when the option is on', () => {
  assert.deepEqual(pushRecent(pushRecent(pushRecent([], 'line'), 'select'), 'circle'), ['circle', 'line']);
  assert.deepEqual(pushRecent(['circle', 'line'], 'line'), ['line', 'circle']);
  assert.equal(enterAction({ tool: 'select', repeatTool: 'circle' }), 'repeat-tool');
  assert.equal(enterAction({ tool: 'select', repeatTool: null }), 'none', 'off: Enter never repeats');
  assert.equal(enterAction({ tool: 'select', repeatTool: 'circle', prompt: {} }), 'none', 'a value box keeps its Enter');
  assert.equal(enterAction({ tool: 'line', draft: { start: {} }, repeatTool: 'circle' }), 'end-chain');
  assert.match(read('./src/settings.js'), /define\('sketch\.enterRepeats', 'Sketch editing', 'Enter repeats the last drawing tool', 'toggle', false/);
  assert.match(keys, /else if \(action === 'repeat-tool'\) setTool\(recentTools\.current\[0\]\)/);
});

test('SK-081: a double-click on an edge with Select takes its chain', () => {
  assert.match(editor, /onDoubleClick=\{event => \{ if \(tool === 'spline'\) finishSpline\(false\); else if \(tool === 'select'\) selectChainAt\(event\); \}\}/);
  assert.match(editor, /const selectChainAt = event => \{[\s\S]{0,900}chainOf\(edgesOf\(live\.current\.model\), edge\.name, live\.current\.model\.made\?\.parts\)/);
});

test('SK-050: notes and hints are short; the long words stay in a tooltip', () => {
  for (const text of [hints.DIMENSION_FIRST, hints.LEFT_DRAWING, hints.ARC_IN_LINE, hints.ZERO_SIZE.rect, hints.ZERO_SIZE.circle, hints.PATTERN_UNREAD, hints.TYPED_KEYS, hints.REFERENCE_OFFER, hints.UNDO_ASK, hints.FACE_EDGES_ADDED(12)])
    assert.ok(text.length <= 80, `${text.length}: ${text}`);
  for (const row of Object.values(hints.PLACE_HINTS)) { assert.ok(row.text.length <= 62, row.text); assert.ok(row.more.length > row.text.length); }
  assert.ok(!/const (DIMENSION_FIRST|LEFT_DRAWING|ZERO_SIZE) =/.test(editor), 'the old long constants are gone');
  assert.match(read('./src/sketch/TypedHud.jsx'), /<small title=\{TYPED_KEYS_MORE\}>\{TYPED_KEYS\}<\/small>/);      // the typed values moved out of the editor (audit SK-046)
  assert.match(editor, /role="status" title=\{REFERENCE_MORE\}>\{REFERENCE_OFFER\}/);
});

test('SK-045: the pan sentence is said in the first sketch only, and the hint keeps its full words behind a ?', () => {
  const store = new Map(), storage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, value) };
  assert.equal(hints.firstSketch(storage), true);
  assert.equal(hints.firstSketch(storage), false);
  assert.equal(hints.statusHint('Click a point', { pan: true }).text, `Click a point ${hints.PAN_HINT}`);
  assert.equal(hints.statusHint('Click a point', { pan: false }).text, 'Click a point');
  assert.equal(hints.statusHint('Click a point', { pan: true, drafting: true }).text, 'Click a point');
  assert.match(hints.statusHint('Short', { more: 'Long words' }).title, /^Long words\nPan:/);
  assert.ok(!editor.includes("{!draft && ' Pan: drag"), 'not added to every hint any more');
  assert.match(read('./src/sketch/SketchStatusBar.jsx'), /className="sk-hint-more" aria-label="More about this step"/);      // the status line moved out of the editor (audit SK-046)
});

test('SK-043: Ctrl+Z at the start of the sketch asks before it leaves', () => {
  assert.equal(hints.undoAtStart({ unchanged: true, now: 10000, askedAt: 0 }), 'ask');
  assert.equal(hints.undoAtStart({ unchanged: true, now: 10000, askedAt: 8000 }), 'leave');
  assert.equal(hints.undoAtStart({ unchanged: true, now: 20000, askedAt: 8000 }), 'ask', 'asked too long ago: ask again');
  assert.equal(hints.undoAtStart({ unchanged: false, now: 10000, askedAt: 9000 }), 'stay');
  assert.equal(hints.undoAtStart({ unchanged: true, repeat: true, now: 10000, askedAt: 9000 }), 'stay', 'a held key never leaves');
  assert.match(editor, /else if \(step === 'ask'\) \{ undoAsked\.current = Date\.now\(\); setInferred\(UNDO_ASK\); \}/);
});

test('SK-085: the finish bar says Save version, with an icon and what it does', () => {
  const bar = read('./src/sketch/SketchStatusBar.jsx');      // the corner bar moved out of the editor (audit SK-046)
  assert.ok(!editor.includes('>Checkpoint sketch<') && !bar.includes('>Checkpoint sketch<'));
  assert.ok(bar.includes('title="Save a version of the project; keep editing" aria-label="Save version"'));
  assert.ok(bar.includes('<History size={15} />Save version</button>'));
});
