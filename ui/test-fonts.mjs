import assert from 'node:assert/strict';
import test from 'node:test';
import { CODE_FONTS, UI_FONTS, codeFontStack, fontOptions, uiFontStack } from './src/fontChoices.js';

test('every font has a unique id, a label, and a stack that ends on a generic family', () => {
  for (const list of [UI_FONTS, CODE_FONTS]) {
    assert.equal(new Set(list.map(item => item.id)).size, list.length);
    for (const item of list) {
      assert.ok(item.label.length > 0);
      assert.match(item.stack, /(sans-serif|monospace)$/);
    }
  }
});

test('the default font is the one that ships with the app, and an unknown id falls back to it', () => {
  assert.match(uiFontStack('plex'), /^"IBM Plex Sans"/);
  assert.equal(uiFontStack('nonsense'), uiFontStack('plex'));
  assert.equal(codeFontStack(undefined), codeFontStack('jetbrains'));
  assert.match(codeFontStack('jetbrains'), /^"JetBrains Mono"/);
  assert.match(codeFontStack('plex-mono'), /^"IBM Plex Mono"/);
});

test('the Preferences options list ids with their labels, in order', () => {
  assert.deepEqual(fontOptions(UI_FONTS)[0], ['plex', 'IBM Plex Sans (default)']);
  assert.equal(fontOptions(CODE_FONTS).length, CODE_FONTS.length);
});

test('the code size choices each pair a font size with a taller line, and the default matches the CSS default', async () => {
  const { CODE_SIZES } = await import('./src/fontChoices.js');
  for (const [size, line] of Object.values(CODE_SIZES)) assert.ok(parseFloat(line) > parseFloat(size) * 1.4);
  const css = (await import('node:fs')).readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8');
  const [size, line] = CODE_SIZES.medium;
  assert.match(css, new RegExp(`--code-size: ${size}; --code-line: ${line};`));
});

test('the CSS font variables do not refer to themselves (a loop makes the browser drop the font)', async () => {
  const css = (await import('node:fs')).readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8');
  for (const name of ['--ui-font', '--code-font']) {
    const value = css.match(new RegExp(`${name}:\s*([^;]+);`))[1];
    assert.ok(!value.includes(`var(${name})`), `${name} refers to itself: ${value}`);
  }
  assert.match(css, /IBMPlexMono-SemiBold-core\.woff"\) format\("woff"\); font-weight: 600/);
});
