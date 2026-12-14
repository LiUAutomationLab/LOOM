// Hand build item 37: a click a few pixels from a corner of the body seen through the sketch plane lands exactly on it. Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt, a 175 x 100 mm block on the XY plane):  node test-body-snap.mjs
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
  await page.waitForTimeout(2000);
  // the block's corner at (+87.5, +50) mm, on screen
  const corner = await page.evaluate(() => {
    const g = document.querySelector('.sketch-editor svg g[transform^="matrix"]'), [a, , , d, e, f] = g.getAttribute('transform').match(/-?[\d.e+-]+/g).map(Number);
    const box = document.querySelector('.sketch-editor svg').getBoundingClientRect();
    return [box.left + e + a * 0.0875, box.top + f + d * 0.05];
  });
  await page.keyboard.press('p');
  await page.mouse.move(corner[0] + 5, corner[1] + 4);
  await page.waitForTimeout(300);
  assert.equal(await page.locator('.sk-body-snap').count(), 1, 'the corner is marked under the pointer');
  await page.mouse.click(corner[0] + 5, corner[1] + 4);
  await page.waitForTimeout(800);
  await page.keyboard.press('Escape');
  await page.mouse.click(corner[0], corner[1]);                          // select the new point
  await page.waitForTimeout(500);
  assert.equal(await page.getByLabel('Across (mm)').inputValue(), '87.5');
  assert.equal(await page.getByLabel('Up (mm)').inputValue(), '50');
  console.log('body snap: ok');
} finally {
  await browser.close();
  studio.stop();
}
