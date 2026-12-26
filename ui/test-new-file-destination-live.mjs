// Sketch pass 7: the New MT file dialog asks the server where a new model goes when it opens. A destination chosen before that answer came
// back was switched back to the suggestion. The first answer is held back here on purpose; the choice must stay. Starts its own Studio
// (needs ui/dist built). Run: cd ui && node test-new-file-destination-live.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Table/TableAssembly.mt');
  await page.waitForTimeout(2000);
  let held = 0;
  await page.route('**/api/library/new-model**', async route => { if (held++ === 0) await new Promise(resolve => setTimeout(resolve, 2500)); await route.continue(); });
  await page.getByRole('button', { name: /^File/ }).first().click();
  await page.getByRole('menuitem', { name: /New MT file/ }).first().click();
  await page.locator('.blank-file-bar').getByRole('button', { name: 'Part', exact: true }).click();      // the dialog comes when the blank draft is said what it is
  const dialog = page.locator('[role=dialog]').first(), destination = dialog.locator('select').first();
  await destination.waitFor();
  assert.equal(await destination.inputValue(), 'Table', 'starts in the open model\'s project');
  await destination.selectOption({ label: 'New project…' });
  await page.waitForTimeout(4000);      // the held first answer arrives now
  assert.equal(await destination.inputValue(), '', 'the chosen destination stays');
  console.log('new file destination: ok');
} finally {
  await browser.close();
  studio.stop();
}
