// Hand build item 10: with the Dimension tool, a point under (or right beside) a dimension's value label is picked as the point; only a click
// on the label away from any point picks the label. Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-sketch-dimension-under-label.mjs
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
  const at = ([x, y]) => [box.x + x, box.y + y];
  const dots = () => editor.locator('circle.sk-point:not(.origin)').evaluateAll(cs => cs.map(c => [Number(c.getAttribute('cx')), Number(c.getAttribute('cy'))]));
  const snap = page.getByRole('checkbox', { name: 'Snap to grid' });      // off (the default since 2026-11-21), so the clicks below land where they are aimed
  if (await snap.isChecked().catch(() => false)) await snap.uncheck();
  // a rectangle, and its top side dimensioned: the value label sits just above the side
  await page.keyboard.press('r');
  await page.mouse.click(...at([600, 400])); await page.mouse.click(...at([760, 600])); await page.waitForTimeout(800);
  const corners = await dots();
  const top = corners.filter(p => p[1] < 500).sort((p, q) => p[0] - q[0]), bottom = corners.filter(p => p[1] > 500).sort((p, q) => p[0] - q[0]);
  assert.equal(top.length, 2);
  await page.keyboard.press('d');
  await page.mouse.click(...at([(top[0][0] + top[1][0]) / 2, top[0][1]])); await page.waitForTimeout(300);
  await page.mouse.click(...at([(top[0][0] + top[1][0]) / 2, top[0][1] - 18])); await page.waitForTimeout(300);   // a second click places the value (since dimensions carry a placement), just above the side
  const width = Number((await page.getByRole('textbox', { name: 'Dimension' }).inputValue()).replace(/[^0-9.]/g, ''));
  await page.keyboard.press('Enter'); await page.waitForTimeout(1200);
  const scale = width / (top[1][0] - top[0][0]);          // mm per px
  const label = await editor.locator('.sk-dim text').first().evaluate(t => { const r = t.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
  // a point right under the label (a step's corner, as in 1.3)
  await page.keyboard.press('p');
  const under = [label[0] - box.x, label[1] - box.y];
  await page.mouse.click(...at(under)); await page.waitForTimeout(800);
  const placed = (await dots()).find(p => Math.hypot(p[0] - under[0], p[1] - under[1]) < 13);
  assert.ok(placed, 'the point was placed under the label');
  // Dimension: the point under the label, then the bottom left corner: the box measures that pair
  await page.keyboard.press('d');
  await page.mouse.click(...at(placed)); await page.waitForTimeout(300);
  assert.equal(await editor.locator('.sk-dim.selected').count(), 0, 'the click picked the point, not the label');
  await page.mouse.click(...at(bottom[0])); await page.waitForTimeout(300);
  await page.mouse.click(...at([(placed[0] + bottom[0][0]) / 2 - 40, (placed[1] + bottom[0][1]) / 2])); await page.waitForTimeout(300);   // and a click places the value
  const dimension = page.getByRole('textbox', { name: 'Dimension' });
  await dimension.waitFor();
  await page.getByRole('radio', { name: 'Aligned' }).click();
  const measured = Number((await dimension.inputValue()).replace(/[^0-9.]/g, ''));
  const expected = Math.hypot(placed[0] - bottom[0][0], placed[1] - bottom[0][1]) * scale;
  assert.ok(Math.abs(measured - expected) < 0.02 * expected + 0.5, `the box measures the point under the label to the corner: ${measured} mm, expected about ${expected.toFixed(2)} mm`);
  await page.keyboard.press('Escape');
  console.log('dimension under a label: ok');
} finally {
  await browser.close();
  studio.stop();
}
