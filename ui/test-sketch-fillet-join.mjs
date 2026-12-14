// Hand build item 32c: a Fillet-tool arc's ends are points like any other: Coincident joins a point to one, and a line can start on one.
// Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-sketch-fillet-join.mjs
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
  const editor = page.locator('.sketch-editor');
  await editor.waitFor();
  await page.waitForTimeout(1500);
  const box = await editor.boundingBox();
  const dots = () => editor.locator('circle.sk-point:not(.origin)').evaluateAll(cs => cs.map(c => [Number(c.getAttribute('cx')), Number(c.getAttribute('cy'))]));
  const at = ([x, y]) => [box.x + x, box.y + y];
  // a rectangle, then the Fillet tool on its top right corner
  await page.keyboard.press('r');
  await page.mouse.click(...at([500, 300])); await page.mouse.click(...at([800, 500])); await page.waitForTimeout(800);
  const corners = await dots();
  const topRight = corners.reduce((best, p) => (p[0] - p[1] > best[0] - best[1] ? p : best));
  await page.keyboard.press('o');
  await page.mouse.click(...at(topRight)); await page.waitForTimeout(300);
  await page.keyboard.press('Control+a'); await page.keyboard.type('10 mm'); await page.keyboard.press('Enter');
  await page.waitForTimeout(1500);
  const after = await dots();
  const made = after.filter(p => !corners.some(q => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.5));
  assert.equal(made.length, 3, `the fillet's two ends and centre are drawn as points (${JSON.stringify(made)})`);
  const [end] = made.sort((p, q) => q[0] - p[0]);          // the end on the right side
  // Coincident: a new point joined to the fillet end disappears into it
  await page.keyboard.press('p');
  await page.mouse.click(...at([650, 150])); await page.waitForTimeout(600);
  const withPoint = (await dots()).length;
  await page.locator('.ribbon-command', { hasText: /^Coincident/ }).first().click();
  await page.mouse.click(...at([650, 150])); await page.waitForTimeout(200);
  await page.mouse.click(...at(end)); await page.waitForTimeout(1200);
  assert.equal((await dots()).length, withPoint - 1, 'the point joined the fillet end');
  // a line from the fillet end to empty paper starts on it
  await page.keyboard.press('Escape');
  await page.keyboard.press('l');
  await page.mouse.click(...at(end)); await page.mouse.click(...at([950, 200])); await page.keyboard.press('Escape');
  await page.waitForTimeout(1200);
  assert.equal((await dots()).length, withPoint, 'the line made one new point, its far end, and reused the fillet end');
  console.log('sketch fillet join: ok');
} finally {
  await browser.close();
  studio.stop();
}
