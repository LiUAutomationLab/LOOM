// The sketch's stylesheet clean-up, design tools audit 2026-12-08: SK-038 (state colours once per theme), SK-047 (no hard-coded colours; cursors
// from the tokens), SK-048 (type, radius, z-index and elevation scales), SK-049 (one focus ring, 24 px targets), SK-090 (dead and duplicate rules).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { DEFAULT_MARKS, cursorValues } from './src/sketch/sketchCursors.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
// sketch.css and the stylesheets moved out of it with their components (audit SK-046: status line, context bar, typed values)
const css = ['sketch.css', 'sketchStatus.css', 'sketchContextBar.css', 'typedHud.css'].map(name => read(`./src/sketch/${name}`)).join('\n'), styles = read('./src/styles.css');
const rules = selector => css.split('\n').filter(line => line.startsWith(`${selector} {`) || line.startsWith(`${selector}{`));

test('SK-038: the state colours are defined once per theme, in the app theme block', () => {
  assert.ok(!/--sk-free:\s*#/.test(css) && !/--sk-bad:\s*#/.test(css), 'sketch.css no longer sets the state colours');
  for (const token of ['--sk-free', '--sk-bad', '--sk-good', '--sk-warn', '--sk-dangling', '--sk-accent', '--sk-relation']) {
    assert.equal(styles.split(`${token}: #`).length - 1, 3, `${token}: light, dark and the dark media block`);
  }
});

test('SK-047: no hex colour left in the sketch rules (the cursor fallbacks aside)', () => {
  const lines = css.split('\n').filter(line => !line.includes('url("data:'));
  const hex = lines.filter(line => /#[0-9a-fA-F]{3,6}\b/.test(line.replace(/\/\*.*?\*\//g, '')));
  assert.deepEqual(hex, []);
  assert.ok(!read('./src/sketch/SketchEditor.jsx').includes('stroke="#d33"'), 'the trim marks use the theme red');
});

test('SK-047: the cursors are drawn from the mark tokens', () => {
  const values = cursorValues({ ...DEFAULT_MARKS, point: '#123456' });
  assert.equal(Object.keys(values).length, 10);
  assert.match(decodeURIComponent(values['--sk-cursor-arrow-point']), /stroke='#123456'/);
  assert.match(values['--sk-cursor-cross-line'], / 9 9, crosshair$/);
  assert.match(css, /cursor: var\(--sk-cursor-arrow-point, url\("data:/, 'the fixed picture stays as the fallback');
  assert.match(css, /\.sk-glyph \{ cursor: var\(--sk-cursor-relation,/);
  assert.match(read('./src/sketch/SketchEditor.jsx'), /applyCursorTokens\(host\.current\)/);
});

test('SK-048: font sizes, radii, z-indexes and shadows come from scales', () => {
  const body = css.replace(/\/\*[\s\S]*?\*\//g, '');
  const sizes = [...body.matchAll(/font-size:\s*([^;}]+)/g)].map(m => m[1].trim()).filter(v => !v.startsWith('var(--sk-font-'));
  assert.deepEqual(sizes, ['9.5px'], 'only the chip count, which is sized with the drawn chip');
  const radii = [...body.matchAll(/border-radius:\s*([^;}]+)/g)].map(m => m[1].trim()).filter(v => !v.startsWith('var(--sk-radius-'));
  assert.deepEqual([...new Set(radii)], ['50%']);
  const z = [...body.matchAll(/z-index:\s*([^;}]+)/g)].map(m => m[1].trim()).filter(v => !/var\(--sk-z-/.test(v));
  assert.deepEqual([...new Set(z)], ['3'], 'only the section view panel of the 3D view (not a sketch layer)');
  assert.ok(!/box-shadow:\s*0 /.test(body), 'every shadow is an elevation token');
  assert.match(css, /--sk-font-s: 11px; --sk-font-m: 12px; --sk-font-l: 13px;/);
  assert.match(rules('.sk-prompt')[0], /box-shadow: var\(--sk-shadow-2\)/, 'the value box has a shadow now');
});

test('SK-049: one focus ring, and the small buttons are 24 px', () => {
  assert.match(css, /\.sketch-editor :is\(button, input, select, textarea, \[role="radio"\], \[tabindex="0"\]\):focus-visible,/);
  assert.match(css, /\.sk-prompt \.sk-help-q \{[^}]*width: 24px; height: 24px;/);
  for (const selector of ['.sk-kind button', '.sk-rel-filters button', '.sk-pick-row button', '.sk-chip-list button']) assert.match(rules(selector)[0], /min-height: 24px/, selector);
  const box = read('./src/valueBox.css');
  assert.match(box, /\.value-box \.sk-step button \{ flex: 1; width: 24px; min-height: 12px;/);
});

test('SK-090: dead and duplicate rules are gone, the findings list has a style', () => {
  for (const dead of ['.sk-top', '.sk-toggle', '.sk-icon', '.sk-tool-options', '.sk-step-field']) assert.ok(!css.includes(dead), `${dead} is still there`);
  assert.equal(rules('.sk-corner').length, 1);
  assert.equal(css.split('.sk-dim > g {').length - 1, 1);
  assert.equal(css.split('.sketch-editor[data-dragging="on"]').length - 1, 1);
  assert.equal(css.split('.sk-problem, .sk-note {').length - 1, 1);
  assert.equal(rules('.sk-loupe').length, 1);
  assert.match(css, /\.sk-inspect-findings \{/);
});
