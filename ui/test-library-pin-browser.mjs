// The Library's pin: pinned it stands beside the model and comes back after a restart; not pinned it lies over the view and a click in the view puts it away.
// Run: node test-library-pin-browser.mjs   (UI_DIST: another built interface; screenshots go to SHOTS when it is set)
import assert from 'node:assert/strict';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const studio = await startStudio(), errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: process.env.SHOTS ? 2 : 1 });
  page.on('pageerror', error => errors.push(error.message));
  const shot = async name => { if (process.env.SHOTS) await page.screenshot({ path: path.join(process.env.SHOTS, `${name}.png`) }); };
  const panel = page.locator('.library-panel'), toggle = page.locator('.library-toggle'), pin = page.getByRole('button', { name: 'Pin the Library', exact: true });
  const canvas = page.locator('.doc-pane:not([hidden]) canvas').first(), width = async () => (await canvas.boundingBox()).width;
  const open = async () => assert.equal(await panel.isVisible(), true), closed = async () => { await page.waitForTimeout(200); assert.equal(await panel.isVisible(), false); };
  const clickView = async () => { const box = await canvas.boundingBox(); await page.mouse.click(box.x + box.width * .6, box.y + box.height * .9); };
  await page.goto(studio.base);
  await closed();   // the first start is as it was: the Library is shut
  await openModel(page);
  await canvas.waitFor({ timeout: 60000 });
  await page.waitForTimeout(3000);
  await clickView(); await closed();
  const full = await width();

  await toggle.click(); await open();
  assert.equal(await pin.getAttribute('aria-pressed'), 'false');
  assert.equal(await width(), full, 'the model keeps its width under an unpinned Library');
  const ribbon = await page.locator('.ribbon:visible').first().boundingBox();
  assert.ok(Math.abs((await panel.boundingBox()).y - ribbon.y - ribbon.height) <= 2, 'the Library starts under the ribbon');
  await shot('1-unpinned');
  // searching, its menus and a drag out of it do not put it away
  await page.getByLabel('Search library').fill('SimpleTable');
  await page.waitForTimeout(300); await open();
  const entry = page.locator('.library-leaf[data-source-path$="SimpleTable.mt"]').first();
  await entry.click({ button: 'right' });
  await page.getByRole('menuitem').first().waitFor();
  await shot('2-unpinned-menu');
  const menu = await page.locator('.library-panel .scene-context-menu').boundingBox();
  const top = await page.evaluate(([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('.scene-context-menu')), [menu.x + menu.width - 12, menu.y + menu.height / 2]);
  assert.equal(top, true, 'the menu lies over the view');
  await page.getByRole('menuitem', { name: 'Rename…' }).click();
  const dialog = page.locator('.modal-backdrop');
  await dialog.waitFor();
  const box = await panel.boundingBox();
  assert.equal(await page.evaluate(([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('.modal-backdrop')), [box.x + 60, box.y + 60]), true, 'a dialog lies over the Library');
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await open();
  await entry.dragTo(canvas, { targetPosition: { x: full * .6, y: 300 } });
  await page.waitForTimeout(400); await open();
  await page.keyboard.press('Escape');
  await page.getByLabel('Search library').fill('');
  await clickView(); await closed();
  assert.equal(await width(), full);

  await toggle.click();
  await pin.focus(); await page.keyboard.press('Enter');
  assert.equal(await pin.getAttribute('aria-pressed'), 'true');
  await page.waitForTimeout(400);
  const beside = await width();
  assert.ok(beside < full - 150, 'pinned, the model stands beside the Library');
  await clickView(); await page.waitForTimeout(300); await open();
  await shot('3-pinned');
  await page.reload(); await toggle.waitFor(); await open();   // remembered
  assert.equal(await pin.getAttribute('aria-pressed'), 'true');
  await toggle.click(); await closed();   // the books button still closes it
  await toggle.click(); await pin.click();
  assert.equal(await pin.getAttribute('aria-pressed'), 'false');
  await page.reload(); await toggle.waitFor(); await closed();
  assert.deepEqual(errors, []);
  console.log('library pin: ok');
} finally { await browser.close(); await studio.stop(); }
