import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// Pass 28: the analyses (mass, section, thickness ...) read the saved file while the 3D view shows the draft, and said nothing: Assign material then Mass
// properties answered "no material". The panel now says it, and the workspace tells it when the model has unsaved changes.
const panel = readFileSync(new URL('./src/AnalysisPanel.jsx', import.meta.url), 'utf8'), workspace = readFileSync(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8');
test('the analysis panel warns that it reads the saved file', () => {
  assert.match(panel, /AnalysisPanel\(\{[^}]*unsaved/);
  assert.match(panel, /unsaved && draft == null && <p[^>]*analysis-unsaved/);
  assert.match(panel, /Saved file only: save first to include your changes/);
});
test('the workspace passes the unsaved state', () => {
  assert.match(workspace, /<AnalysisPanel [^>]*unsaved=\{dirty\}/);
});
test('the draft on screen is sent to the analyses, so they answer for what the 3D view shows', () => {
  assert.match(panel, /AnalysisPanel\(\{[^}]*draft/);
  assert.match(panel, /fetch\('\/api\/library\/analysis', \{ method: 'POST'/);
  assert.match(workspace, /draft=\{editing\.source && editing\.source !== document\.saved_source/);
});
