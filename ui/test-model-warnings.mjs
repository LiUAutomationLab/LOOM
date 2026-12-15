import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { notYetTold } from './src/workspaceMessages.js';
const read = file => readFileSync(new URL(file, import.meta.url), 'utf8');

test('a model\'s errors and warnings come as one notice line, and the red card over the view is gone (2026-12-13)', () => {
  const workspace = read('./src/LibraryWorkspace.jsx'), css = read('./src/styles.css'), app = read('./src/App.jsx');
  assert.match(workspace, /<ModelWarnings active=\{active\}/);
  assert.doesNotMatch(workspace + css, /workspace-warnings[" ]/);
  assert.match(app, /'problems\.open'\) window\.dispatchEvent\(new Event\('mt-open-problems'\)\)/);
});

test('the code view says its error on one line of its status bar', () => {
  const source = read('./src/ModelSource.jsx'), css = read('./src/styles.css');
  const bar = source.slice(source.indexOf('className="source-statusbar"'));
  assert.match(bar, /className="source-diagnostics" role="alert"/);
  assert.equal(source.split('className="source-diagnostics"').length, 2, 'said once');
  assert.match(css, /\.source-statusbar > \.source-diagnostics \{[^}]*height: 18px[^}]*text-overflow: ellipsis/);
});

test('a component\'s class name column is as wide as the longest name, so the state stands right after it', () => {
  assert.match(read('./src/BrowserTree.jsx'), /'--part-words': `\$\{partWords\}ch`/);
  assert.match(read('./src/styles.css'), /has\(> \.browser-part-state\) > small \{ flex: 0 0 min\(var\(--part-words/);
});

test('a broken model with nothing to draw does not print a 0 beside the view', () => {
  assert.match(read('./src/ThreeWireframe.jsx'), /\{untold && \(renderData\.points\.size > 0 \|\| renderData\.meshes\?\.length > 0\) && </);
});

test('New MT file: kind first, the name without .mt, one accent', () => {
  const app = read('./src/App.jsx'), css = read('./src/styles.css');
  const box = app.slice(app.indexOf('modal new-mt-dialog'));
  assert.ok(box.indexOf('dlg-tiles') < box.indexOf('New MT filename'));
  assert.match(box, /value=\{newFileName\.replace\(\/\\\.mt\$\/i, ''\)\}/);
  assert.doesNotMatch(css.split('\n').filter(line => line.startsWith('.new-mt-dialog')).join('\n'), /#e07a5f/);
});

test('broken code keeps the last good model on screen, and the status bar only claims it when it is there', async () => {
  const { lastBuiltPreview } = await import('./src/previewOutputs.js');
  const { hasSolids, pendingWords } = await import('./src/pendingWords.js');
  const wireframe = { meshes: [{ id: 'a' }] }, workspace = { entry: { source_path: 'B.mt' }, source: 'MT B {}', geometry: { wireframe }, recipe: {}, wireframe };
  assert.equal(lastBuiltPreview({ workspace, sourcePath: 'B.mt' }).wireframe, wireframe);
  assert.equal(lastBuiltPreview({ workspace, sourcePath: 'C.mt' }), null, 'never another file\'s model');
  assert.equal(lastBuiltPreview({ workspace: null, sourcePath: 'B.mt' }), null);
  assert.equal(hasSolids({ wireframe }), true);
  assert.equal(hasSolids({ wireframe: { meshes: [] } }), false);
  assert.equal(pendingWords({ error: true, seen: true, built: true }), 'The code has an error: last valid model shown');
  assert.equal(pendingWords({ error: true, seen: true, built: false }), 'The code has an error: nothing to show yet');
  assert.equal(pendingWords({ error: true, seen: false, built: true }), 'The code has an error');
  assert.equal(pendingWords({ seen: true, built: true }), 'Edit not built yet: last valid model shown');
  const view = read('./src/ThreeWireframe.jsx');
  assert.doesNotMatch(view, /setEvaluated\(null\)/);
});

test('a dialog\'s resize edge lights as a 2px line, not as its whole grab area', () => {
  const css = read('./src/styles.css');
  assert.doesNotMatch(css, /\.dialog-resize:hover \{[^}]*background/);
  for (const edge of ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw']) assert.match(css, new RegExp(`\\.dialog-resize\\[data-edge="${edge}"\\]::before \\{[^}]*2px`));
});

test('a saved file with a code error opens on its code; a narrow window keeps the search box in its row', () => {
  assert.match(read('./src/LibraryWorkspace.jsx'), /document\.compilation_error && document\.source === document\.saved_source && mode === 'three'\) onShowSource/);
  const css = read('./src/styles.css').replaceAll('\r', '');
  const shifted = css.lastIndexOf('\n.topbar-views { top: 50%; bottom: auto; transform: translate(-50%, -50%); }'), narrow = css.lastIndexOf('.topbar-views { position: static; transform: none;');
  assert.ok(shifted > 0 && shifted < narrow, 'the narrow rule comes after the one that shifts it');
});

test('the view\'s corner leaves out what the notice already says, and keeps a message only the view has', () => {
  const warning = 'block: sizeZ is not given, so this Box gets 1000 mm';
  assert.equal(notYetTold([warning], [warning]), '');
  assert.equal(notYetTold([warning, 'b: the sketch is over-defined'], [warning]), 'b: the sketch is over-defined');
  assert.equal(notYetTold(['The Studio did not answer'], [warning]), 'The Studio did not answer');
  assert.equal(notYetTold(['a', 'b'], []), 'a; b');
  assert.match(read('./src/LibraryWorkspace.jsx'), /told = \[validationError, document\.node_edit_error, \.\.\.\(document\.warnings \|\| \[\]\)\]/);
  assert.match(read('./src/LibraryWorkspace.jsx'), /told=\{told\} designId/);
  // an empty view does not repeat the notice either, and its text stands beside the docked Browser, not behind it
  assert.match(read('./src/ThreeWireframe.jsx'), /\{untold \? <KernelError as="span" joined text=\{untold\} \/> : message && <span>The reason is under Problems\.<\/span>\}/);
  assert.match(read('./src/styles.css'), /\.browser-tree:not\(\.browser-right\):not\(\.browser-free\)\) > \.three-empty \{[^}]*padding-left: calc\(var\(--browser-width/);
});
