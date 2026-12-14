// Hand build item 41: Ctrl+A in a point's Across box selects the old value, also right after selecting another point, so typing replaces
// it (it gave 3032 for 32). Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-sketch-field-select.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(base);
  await openModel(page, 'User Library/Repro/Repro.mt');   // search finds it: the Projects list shows only the most recent few
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor();
  await page.waitForTimeout(1500);
  await page.keyboard.press('p');                                          // two points
  await page.mouse.click(650, 450); await page.waitForTimeout(400);
  await page.mouse.click(780, 520); await page.waitForTimeout(800);
  await page.keyboard.press('Escape');                                     // Select
  for (const [x, y] of [[650, 450], [780, 520]]) {
    await page.mouse.click(x, y);                                          // select the point, then straight into its Across box
    const across = page.getByLabel('Across (mm)');
    await across.click();
    await page.keyboard.press('Control+a');
    await page.keyboard.type('32');
    assert.equal(await across.inputValue(), '32', 'Ctrl+A selected the whole old value');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1200);
  }
  // item 44: Across, Tab, Up, Enter is one position: nothing is solved on the Tab, and both values are reached
  const solves = [];
  page.on('request', request => { if (request.url().includes('/api/sketch/solve')) solves.push(Date.now()); });
  // the second point is still selected
  const across = page.getByLabel('Across (mm)'), up = page.getByLabel('Up (mm)');
  await across.click(); await page.keyboard.press('Control+a'); await page.keyboard.type('12');
  await page.keyboard.press('Tab'); await page.waitForTimeout(600);
  assert.equal(solves.length, 0, 'Tab to Up does not apply Across alone');
  await page.keyboard.press('Control+a'); await page.keyboard.type('21'); await page.keyboard.press('Enter');
  await page.waitForTimeout(1200);
  assert.equal(solves.length, 1, 'one solve for the pair');
  assert.equal(await across.inputValue(), '12'); assert.equal(await up.inputValue(), '21');
  console.log('sketch field select: ok');
} finally {
  await browser.close();
  studio.stop();
}
