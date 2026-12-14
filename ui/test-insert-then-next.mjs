// Hand build item 36: a feature confirmed with OK must stay when the next insert dialog opens straight after it. Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt, a block, sketch2 a pocket outline, no cut yet):  node test-insert-then-next.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  // the helper stays on: at its own place it steps out of the way of the dialog's OK (it used to cover it)
  await page.goto(base);
  await openModel(page, 'User Library/Repro/Repro.mt');   // search finds it: the Projects list shows only the most recent few
  const features = page.locator('.browser-tree');
  await features.getByText('sketch2').waitFor({ timeout: 60000 });
  await page.mouse.click(700, 700);                                     // the 3D view has the keys
  await page.keyboard.press('d');                                       // Extrude Cut
  const distance = page.getByRole('textbox', { name: 'distance expression' });
  await distance.waitFor();
  await distance.fill('30');
  await page.keyboard.press('Tab');
  await page.locator('.module-form button', { hasText: /^OK$/ }).click();    // OK at once, while the preview of 30 is still on its way
  await page.waitForTimeout(2000);
  await page.getByRole('tab', { name: 'Reference' }).click();
  await page.getByRole('button', { name: /^Offset plane/ }).click();
  await page.locator('.module-form').getByText('Offset Plane').waitFor();
  await page.waitForTimeout(3000);                                      // its preview has been built
  const form = await page.locator('.module-form').innerText();
  assert.doesNotMatch(form, /No module named cut1/, 'the next dialog builds on the model with the cut');
  assert.ok(await features.getByText('cut1', { exact: true }).isVisible(), 'cut1 is still in the Browser');
  await page.locator('.module-form button', { hasText: /^Cancel$/ }).click();
  await page.waitForTimeout(2000);
  assert.ok(await features.getByText('cut1', { exact: true }).isVisible(), 'Cancel on the next dialog keeps the cut');
  // the same with Extrude (E) taken at its defaults, OK, a pause, then Union (U): OK must insert, not move to another row (it did, and
  // the Union then took the extrude's unconfirmed preview back: "No module named 'extrude2'")
  await page.mouse.click(700, 700);
  await page.keyboard.press('e');
  await page.locator('.module-form').getByText('Extrude Closed Profile').waitFor();
  await page.waitForTimeout(2000);
  await page.locator('.module-form button', { hasText: /^OK$/ }).click();
  await page.locator('.module-form').waitFor({ state: 'detached' });
  await page.waitForTimeout(3000);
  await page.mouse.click(700, 700);
  await page.keyboard.press('u');
  await page.locator('.module-form').getByText('Boolean Union').waitFor();
  await page.waitForTimeout(3000);
  assert.doesNotMatch(await page.locator('.module-form').innerText(), /No module named/, 'Union builds on the model with the extrude');
  assert.ok(await features.getByText('extrude2', { exact: true }).isVisible(), 'extrude2 is still in the Browser');
  console.log('insert then next dialog: ok');
} finally {
  await browser.close();
  studio.stop();
}
