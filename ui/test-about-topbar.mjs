// About LOOM sits in the top bar beside Learn, on every screen; the Start screen no longer has its own (2026-12-09)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('About is in the top bar, not on the Start screen', () => {
  const app = readFileSync(new URL('./src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /about-toggle" onClick=\{\(\) => setAboutTab\('about'\)\}[^\n]*aria-label=(?:"About LOOM"|\{t\('About LOOM'\)\})/);   // shown in the interface language since 2026-12-18
  assert.ok(app.indexOf('about-toggle') < app.indexOf('learn-toggle'), 'just before the Learn cap');
  assert.doesNotMatch(app, /onAbout=/, 'the Start screen is not given its own About button');
});
test('About names what Mehdi and Oscar do', () => {
  const about = readFileSync(new URL('./src/AboutDialog.jsx', import.meta.url), 'utf8');
  assert.match(about, /const PEOPLE = \[\['Mehdi Tarkian', 'MT language'\], \['Oscar Ikechukwu', 'LOOM developer'\]\];/);
});
