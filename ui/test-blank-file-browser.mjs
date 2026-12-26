// New, the plus button and Home in a real window: one Untitled, used again while empty, Untitled 2 beside unsaved work, and a real file once it is
// said what it is. Starts its own Studio (needs ui/dist built). Run: cd ui && node test-blank-file-browser.mjs [folder for screenshots]
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { startStudio } from './test-helpers.mjs';

const shots = process.argv[2] && fs.existsSync(process.argv[2]) ? process.argv[2] : '';
const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const user = (...parts) => path.join(studio.library, 'User Library', ...parts);
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 2 });
  page.setDefaultTimeout(60_000);
  const problems = [];
  page.on('pageerror', error => problems.push(error.message));
  const tabs = () => page.locator('.doc-tab-label > span').allTextContents();
  const bar = page.locator('.blank-file-bar'), plus = page.locator('.doc-tab-new');
  const onTab = name => page.locator('.doc-tab.active', { hasText: new RegExp(`^${name}$`) }).waitFor();
  await page.goto(studio.base);
  await page.locator('.start-action.primary').click();      // Home: no dialog
  await bar.waitFor(); await onTab('Untitled');
  assert.equal(await page.getByRole('dialog').count(), 0);
  assert.ok(fs.existsSync(user('Untitled', 'Untitled.mt')));
  if (shots) { await page.waitForTimeout(3000); await page.screenshot({ path: path.join(shots, 'blank-file.png') }); }

  await plus.click();      // still empty: used again
  await page.waitForTimeout(1500);
  assert.deepEqual(await tabs(), ['Untitled']);
  assert.ok(!fs.existsSync(user('Untitled2')));

  await page.locator('.library-model-workspace').first().waitFor();      // an edit that is not saved is content
  await page.getByRole('tab', { name: 'Code', exact: true }).or(page.getByRole('button', { name: 'Code', exact: true })).first().click();
  const code = page.locator('.cm-content:visible').first();
  await code.click(); await page.keyboard.press('Control+End'); await page.keyboard.press('Enter'); await page.keyboard.type('// my note');
  await page.locator('.doc-tab.active .doc-tab-dot').waitFor();
  await plus.click(); await onTab('Untitled 2');
  assert.ok(fs.existsSync(user('Untitled2', 'Untitled2.mt')));

  await page.evaluate(path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path, created: true } })), 'User Library/Table/TableAssembly.mt');      // opened from a project: that project is filled in
  await onTab('TableAssembly');
  await page.locator('.doc-tab-label', { hasText: /^Untitled 2$/ }).click({ button: 'middle' });
  await page.waitForFunction(async () => !(await (await fetch('/api/library')).json()).entries.some(row => row.source_path.includes('Untitled2/')));
  await plus.click(); await onTab('Untitled 2');
  await bar.getByRole('button', { name: 'Part', exact: true }).click();
  assert.equal(await page.getByLabel('MT file project').inputValue(), 'Table');
  await page.getByLabel('New MT filename').fill('Hub');
  if (shots) await page.screenshot({ path: path.join(shots, 'blank-file-choose.png') });
  await page.getByRole('button', { name: 'Create part' }).click();
  await onTab('Hub');
  assert.ok(!fs.existsSync(user('Untitled2')));
  assert.equal(await bar.count(), 0);

  await page.locator('.doc-tab-label', { hasText: /^Untitled$/ }).click();      // with unsaved content: saved first, and it comes along
  await bar.getByRole('button', { name: 'Assembly', exact: true }).click();
  assert.ok(await page.locator('.dlg-tile', { hasText: 'Document' }).isDisabled());
  await page.getByLabel('New MT filename').fill('Rack');
  await page.getByRole('button', { name: 'Create assembly' }).click();
  await onTab('Rack');
  const rack = fs.readFileSync(user('Rack', 'Rack.mt'), 'utf8');
  assert.match(rack, /^MT Rack \{/); assert.match(rack, /role Assembly/); assert.match(rack, /\/\/ my note/);
  assert.ok(!fs.existsSync(user('Untitled')));

  await plus.click(); await onTab('Untitled');      // a document
  await bar.getByRole('button', { name: 'Document', exact: true }).click();
  assert.equal(await page.getByLabel('MT file project').inputValue(), 'Rack', 'a project made a moment ago is filled in too');
  await page.getByLabel('New MT filename').fill('RackSpec');
  await page.getByRole('button', { name: 'Create document' }).click();
  await page.waitForFunction(() => !document.querySelector('.new-mt-dialog'));
  assert.ok(fs.existsSync(user('Rack', 'Documents', 'RackSpec.mt')) && !fs.existsSync(user('Untitled')));
  await page.waitForTimeout(4000);
  if (shots) await page.screenshot({ path: path.join(shots, 'blank-file-document.png') });
  assert.match(await page.locator('body').innerText(), /A new document/, 'the document is on screen');
  assert.equal(await page.evaluate(() => localStorage.getItem('mt-docs.path')), 'User Library/Rack/Documents/RackSpec.mt');
  assert.deepEqual(problems, []);
  console.log('blank file in the browser: ok');
} catch (error) {
  if (shots) for (const page of browser.contexts().flatMap(context => context.pages())) await page.screenshot({ path: path.join(shots, 'blank-file-failed.png') }).catch(() => {});
  throw error;
} finally { await browser.close(); await studio.stop(); }
