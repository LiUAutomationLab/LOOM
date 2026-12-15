import assert from 'node:assert/strict';
import test from 'node:test';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { closeButton, escapeOutside, escCloses, inSmallWindow } from './src/dialogEscape.js';

const SRC = fileURLToPath(new URL('./src', import.meta.url));
const files = dir => readdirSync(dir).flatMap(name => { const path = join(dir, name); return statSync(path).isDirectory() ? files(path) : /\.jsx$/.test(name) ? [path] : []; });

// Each place that draws a small window, and the code of that window (up to the next one).
const windows = () => files(SRC).flatMap(path => {
  const text = readFileSync(path, 'utf8'), at = [...text.matchAll(/className=(?:"|\{`)modal-backdrop(?![^"`]*module-dock)/g)].map(match => match.index);
  return at.map((index, n) => ({ file: relative(SRC, path).replaceAll('\\', '/'), code: text.slice(index, at[n + 1] ?? index + 9000), before: text.slice(0, index) }));
});

test('every small window closes on Esc', () => {
  const rows = windows();
  assert.ok(rows.length > 25, `${rows.length} windows found`);
  const deaf = rows.filter(row => !/onKeyDown=\{escCloses\}|escCloses\(e|key === 'Escape'/.test(row.code)
    && !/addEventListener\('keydown'/.test(row.before.slice(-9000)) && !/key === 'Escape'/.test(row.before.slice(-4000)));
  assert.deepEqual(deaf.map(row => row.file), []);
});

test('every small window has a button that Esc can press', () => {
  const none = windows().filter(row => !/(title|aria-label)=(?:"|\{[^}]*')Close|>\s*(Cancel|Close|Done|Open assembly)\s*<|>Open \{[^}]*'assembly' : 'part'\}<|palette-backdrop|'Cancel'/.test(row.code));
  assert.deepEqual(none.map(row => row.file), []);
});

const button = (text, { label = '', disabled = false } = {}) => ({ textContent: text, disabled, pressed: 0, click() { this.pressed += 1; }, getAttribute: name => (name === 'aria-label' ? label : '') });
const dialog = (buttons, foot = []) => ({ clicked: 0, click() { this.clicked += 1; }, querySelectorAll: what => (what === 'button' ? [...buttons, ...foot] : foot), contains(node) { return node?.inside === this; } });
const press = (target, key = 'Escape') => ({ key, target, defaultPrevented: false, stopped: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() { this.stopped = true; }, stopImmediatePropagation() { this.stopped = true; } });

test('Esc outside the topmost window presses its Cancel, and nothing behind hears it', () => {
  const below = button('Cancel'), cancel = button('Cancel'), ok = button('Insert');
  const doc = { querySelectorAll: () => [dialog([], [below]), dialog([ok], [cancel])] };
  const event = press({});
  assert.equal(escapeOutside(event, doc), true);
  assert.deepEqual([cancel.pressed, below.pressed, ok.pressed, event.stopped], [1, 0, 0, true]);
  assert.equal(escapeOutside(press({}, 'Enter'), doc), false);
  assert.equal(escapeOutside(press({}), { querySelectorAll: () => [] }), false);
});

test('a window that is busy stays open, and Esc inside a window is left to it', () => {
  const cancel = button('Cancel', { disabled: true }), busy = dialog([], [cancel]);
  assert.equal(escapeOutside(press({}), { querySelectorAll: () => [busy] }), true);
  assert.equal(cancel.pressed, 0);
  assert.equal(escapeOutside(press({ inside: busy }), { querySelectorAll: () => [busy] }), false);
});

test('escCloses presses the close button of its window; the enlarged picture has none and is clicked', () => {
  const shut = button('', { label: 'Close' });
  escCloses({ ...press({}), currentTarget: dialog([button('Insert'), shut]) });
  assert.equal(shut.pressed, 1);
  const picture = dialog([]);
  assert.equal(closeButton(picture), null);
  escapeOutside(press({}), { querySelectorAll: () => [picture] });
  assert.equal(picture.clicked, 1);
});

test('the editors leave a key pressed inside a small window to that window', () => {
  const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
  assert.match(read('sketch/sketchKeyHandler.js'), /event\.type !== 'keydown' \|\| typing \|\| inSmallWindow\(event\.target\)\) return;/);
  assert.match(read('sketch3d/Sketch3DEditor.jsx'), /inSmallWindow\(event\.target\)\) return;/);
  assert.match(read('PartWorkPanel.jsx'), /'Escape' && !inSmallWindow\(event\.target\)/);
  assert.equal(inSmallWindow({ closest: list => (list.includes('.modal-backdrop') ? {} : null) }), true);
  assert.equal(inSmallWindow(null), false);
});
