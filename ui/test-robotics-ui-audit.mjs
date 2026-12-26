// The Robotics UI audit fixes stay in (docs/audits/ROBOTICS_AUDIT_2026-12-19.md, RUI-01 to RUI-12). Run: node test-robotics-ui-audit.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const css = readFileSync('src/robotics/robotics.css', 'utf8'), styles = readFileSync('src/styles.css', 'utf8');
const panel = readFileSync('src/robotics/RoboticsPanel.jsx', 'utf8'), program = readFileSync('src/robotics/pagesProgram.jsx', 'utf8');
const browser = readFileSync('src/BrowserTree.jsx', 'utf8'), sv = readFileSync('src/i18n/sv/robotics.js', 'utf8');

test('words are not cut: program steps wrap, the safety guards have short names, ribbon labels break between words', () => {
  assert.match(css, /\.robo-step select \{ width: auto; min-width: 0; flex: 1 1 170px; \}/, 'RUI-01');
  assert.match(program, /GUARDS = \{ 'light curtain': t\('Light curtain'\)/, 'RUI-02');
  assert.match(program, /\{about && <small>\{t\(about\)\}<\/small>\}/, 'RUI-02: the long description under the list');
  assert.match(styles, /\.ribbon-command span \{ max-width: 98px; min-width: min-content; overflow-wrap: normal; \}/, 'RUI-06');
  assert.match(sv, /"ROS 2 bridge": "ROS 2\\u2011brygga"/, 'RUI-06: a hyphen that does not break');
});

test('in a short window the panel scrolls rather than squeezing a table', () => {
  assert.match(css, /\.robo-body \{[^}]*grid-auto-rows: max-content;/, 'RUI-03');
});

test('the card and a floating Browser do not cover each other', () => {
  assert.match(browser, /mine = \(free \? box\.left \+ box\.width \/ 2 < window\.innerWidth \/ 2 : side !== 'right'\)/, 'RUI-04');
  assert.match(styles, /\.browser-free \{ z-index: 8;/, 'RUI-05: above the view chips (7) and crumbs (4)');
});

test('the keyboard: Escape closes the card, arrows move between the Browser tabs, the menu key opens a row menu', () => {
  assert.match(panel, /if \(event\.key === 'Escape' && !event\.defaultPrevented && !event\.target\.closest\?\.\('select'\)\) \{ event\.stopPropagation\(\); onClose\(\); \}/, 'RUI-07');
  assert.match(browser, /\{ ArrowLeft: wsViews\[0\], Home: wsViews\[0\], ArrowRight: wsViews\[1\], End: wsViews\[1\] \}\[event\.key\]/, 'RUI-08');
  assert.match(browser, /tabIndex=\{on \? 0 : -1\}/, 'RUI-08: one tab stop for the two tabs');
  assert.match(browser, /row\.menu && \(event\.key === 'ContextMenu' \|\| \(event\.shiftKey && event\.key === 'F10'\)\)/, 'RUI-09');
});

test('a place leads to its floor, and its chip is a noun in Swedish', () => {
  assert.match(panel, /!robot\.joints\.length && \{ key: 'floor'/, 'RUI-10');
  for (const page of ['map', 'route', 'navexport']) assert.match(panel, new RegExp(`onPick: open\\('${page}'\\)`), page);
  assert.match(panel, /: robot\.joints\.length \? t\('Mechanism'\) : t\('Site'\)/, 'RUI-11');
  assert.match(sv, /"Site": "Plats"/);
});

test('small dim text reads at 4.5:1 in the light theme', () => {
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  const lum = h => { const [r, g, b] = hex(h); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const light = styles.match(/:root \{\s*--sc-panel: (#[0-9a-f]{6});[^}]*?--sc-header: (#[0-9a-f]{6});[^}]*?--sc-dim: (#[0-9a-f]{6});/);
  assert.ok(light, 'the light theme block');
  for (const bg of [light[1], light[2]]) assert.ok((lum(bg) + 0.05) / (lum(light[3]) + 0.05) >= 4.5, `dim on ${bg}`);
  assert.match(styles, /\.browser-kind-chip \{[^}]*color: var\(--sc-dim, #8a8f98\);/, 'the kind chip uses it');
});

test("the card ends above the helper launcher at the view's foot", () => {
  assert.match(css, /max-height: calc\(100vh - var\(--robo-top, 150px\) - 96px\);/, 'RUI-13');
});
