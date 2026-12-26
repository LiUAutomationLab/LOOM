// Delete, Undo, several at once, the trash and Rename, in a real browser against a throwaway Studio.
// Run: PYTHON_PATH=<python> node test-library-trash-browser.mjs   (screenshots go to SHOTS when it is set)
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { startStudio } from './test-helpers.mjs';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const studio = await startStudio({ retired: false });
const user = path.join(studio.library, 'User Library');
const model = name => `MT ${name} {\n  goal "test";\n  description "test";\n}\n`;
const add = (project, tag, files) => { for (const [at, text] of Object.entries(files)) { const file = path.join(user, project, at); fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); }
  if (tag) fs.writeFileSync(path.join(user, project, 'project.json'), JSON.stringify({ tag })); };
for (const name of ['DraftA', 'DraftB', 'DraftC']) add(name, 'draft', { [`${name}.mt`]: model(name) });
add('Leftover', 'draft', { 'notes.txt': 'no model here' });
add('Lamps', 'product', { 'Desk.mt': model('Desk'), 'arms/Shade.mt': model('Shade') });
const there = name => fs.existsSync(path.join(user, name));
const until = async (check, what) => { for (let at = 0; at < 250; at += 1) { if (check()) return; await new Promise(done => setTimeout(done, 100)); } assert.fail(what); };
const errors = [];
let shown = null;
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 950 } });
  shown = page;
  page.on('pageerror', error => errors.push(error.message));
  const shot = async name => { if (process.env.SHOTS) await page.screenshot({ path: path.join(process.env.SHOTS, `${name}.png`) }); };
  await page.goto(studio.base);
  const showLibrary = async () => { if (await page.locator('.library-toggle').getAttribute('aria-pressed') !== 'true') await page.locator('.library-toggle').click(); };   // it hides itself once a model is open
  await showLibrary();
  const drafts = page.locator('[data-library-root="Drafts"]'), projects = page.locator('[data-library-root="User Library"]'), trash = page.locator('[data-library-trash]');
  const leaf = name => drafts.locator(`[data-source-path="User Library/${name}/${name}.mt"]`);
  const choose = async (row, word) => { await showLibrary(); await row.click({ button: 'right' }); await page.getByRole('menuitem', { name: word, exact: true }).click(); };
  await leaf('DraftA').waitFor();

  // one draft: no question, and Undo
  await choose(leaf('DraftA'), 'Delete file');
  await until(() => !there('DraftA'), 'the draft is deleted without a question');
  await page.getByRole('button', { name: 'Undo', exact: true }).first().waitFor();
  await shot('1-undo');
  await page.locator('[class*=notice]').getByRole('button', { name: 'Undo', exact: true }).first().dispatchEvent('click');
  await until(() => there('DraftA/DraftA.mt'), 'Undo brings it back');
  await leaf('DraftA').waitFor();

  // several at once, a folder without a model too
  await drafts.getByRole('button', { name: 'Choose several drafts' }).click();
  for (const name of ['DraftA', 'DraftB', 'Leftover']) await drafts.getByRole('checkbox', { name: `Choose ${name}` }).check();
  await drafts.getByText('3 chosen').waitFor();
  await shot('2-choose');
  await drafts.getByRole('button', { name: 'Delete', exact: true }).click();
  assert.match(await page.getByRole('dialog').textContent(), /Delete 3 drafts\?/);
  await shot('3-question');
  await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
  await until(() => !there('DraftA') && !there('DraftB') && !there('Leftover'), 'the three are gone');
  assert.ok(there('DraftC'), 'the one not chosen stays');
  await leaf('DraftB').waitFor({ state: 'detached' });

  // the trash: restore one, empty the rest
  await trash.locator('.library-folder').click();
  assert.equal(await trash.locator('[data-trash]').count(), 3);
  await shot('4-trash');
  await trash.getByRole('button', { name: 'Restore DraftB' }).click();
  await until(() => there('DraftB/DraftB.mt'), 'restored from the trash');
  await page.waitForFunction(() => document.querySelectorAll('[data-trash]').length === 2);
  await trash.getByRole('button', { name: 'Empty trash…' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Empty trash' }).click();
  await trash.waitFor({ state: 'detached' });

  // Rename: a project without a main model, a folder in it, and the open file follows
  const lamps = projects.locator('[data-folder-path="User Library/Lamps"]');
  await page.getByLabel('Search library').fill('Lamps');
  await lamps.waitFor();
  await page.getByLabel('Search library').fill('');
  if (await projects.locator('> .library-folder').getAttribute('aria-expanded') !== 'true') await projects.locator('> .library-folder').click();
  await lamps.getByRole('button', { name: 'Pin Lamps' }).click();
  await choose(lamps, 'Rename…');
  await page.getByRole('dialog').getByLabel('Name').fill('Lights');
  await shot('5-rename');
  await page.getByRole('dialog').getByRole('button', { name: 'Rename', exact: true }).click();
  await until(() => there('Lights/Desk.mt') && !there('Lamps'), 'the project has the new name');
  const lights = projects.locator('[data-folder-path="User Library/Lights"]');
  await lights.getByRole('button', { name: 'Unpin Lights' }).waitFor();      // the pin followed
  await projects.locator('[data-source-path="User Library/Lights/Desk.mt"] .library-entry').click();
  await page.locator('.library-model-workspace[data-source-path="User Library/Lights/Desk.mt"]').waitFor();
  await choose(lights, 'Rename…');
  await page.getByRole('dialog').getByLabel('Name').fill('Lanterns');
  await page.getByRole('dialog').getByRole('button', { name: 'Rename', exact: true }).click();
  await page.locator('.library-model-workspace[data-source-path="User Library/Lanterns/Desk.mt"]').waitFor();
  await choose(projects.locator('[data-folder-path="User Library/Lanterns/arms"]'), 'Rename…');
  await page.getByRole('dialog').getByLabel('Name').fill('pieces');
  await page.getByRole('dialog').getByRole('button', { name: 'Rename', exact: true }).click();
  await until(() => there('Lanterns/pieces/Shade.mt'), 'the folder has the new name');

  // a folder in a project: one question, no name to type
  await choose(projects.locator('[data-folder-path="User Library/Lanterns/pieces"]'), 'Delete folder');
  await page.getByRole('dialog').getByRole('button', { name: 'Delete folder' }).click();
  await until(() => !there('Lanterns/pieces'), 'the folder is deleted');
  await page.locator('[class*=notice]').getByRole('button', { name: 'Undo', exact: true }).first().dispatchEvent('click');
  await until(() => there('Lanterns/pieces/Shade.mt'), 'Undo brings the folder back');

  // a whole project: one question, its open file closes, Undo brings it back
  await choose(projects.locator('[data-folder-path="User Library/Lanterns"]'), 'Delete project');
  assert.match(await page.getByRole('dialog').textContent(), /Delete Lanterns\?/);
  await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
  await until(() => !there('Lanterns'), 'the project is deleted');
  await page.locator('.library-model-workspace[data-source-path="User Library/Lanterns/Desk.mt"]').waitFor({ state: 'detached' });
  await page.locator('[class*=notice]').getByRole('button', { name: 'Undo', exact: true }).first().dispatchEvent('click');
  await until(() => there('Lanterns/pieces/Shade.mt'), 'Undo brings the project back');
  await shot('6-end');
  assert.deepEqual(errors, []);
  console.log('Library: delete, Undo, several at once, trash and Rename work in the browser');
} catch (failure) {
  if (process.env.SHOTS && shown) await shown.screenshot({ path: path.join(process.env.SHOTS, 'failed.png') }).catch(() => {});
  throw failure;
} finally {
  await browser.close();
  await studio.stop();
}
