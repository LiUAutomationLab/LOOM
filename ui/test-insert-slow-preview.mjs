// Hand build item 48 (36 again): with a slow server, OK pressed while the preview of a changed distance is still on its way must insert,
// and the next insert dialog must build on the model with it. The server's module.insert and edit answers are held back to make it slow.
// Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-insert-slow-preview.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const slow = 2000;
// Waits until the model is no longer marked as updating (the preview or the insert has been built). A fixed sleep of slow * 2 + 2 s
// was the flake: on a fresh Studio the first build can take longer, and the check ran while it was still on its way. A model that
// never settles still fails, after 30 s.
const settled = async (page, what) => {
  await page.waitForFunction(() => !document.body.classList.contains('mt-model-updating'), null, { timeout: 30000 })
    .catch(() => { throw new Error(`${what}: the model was still marked as updating after 30 s`); });
};
try {
  for (const okAfter of [100, 900, 2400]) {      // OK before the new preview is sent, while it is in flight, while its build runs
    const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
    await page.route('**/api/library/**', async route => {
      if (/"command":"module.insert"/.test(route.request().postData() || '') || /library\/edit/.test(route.request().url())) await new Promise(resolve => setTimeout(resolve, slow));
      await route.continue();
    });
    // the helper stays on: at its own place it steps out of the way of the dialog's OK (it used to cover it)
    await page.goto(base);
    await openModel(page, 'User Library/Repro/Repro.mt');   // search finds it: the Projects list shows only the most recent few
    const tree = page.locator('.browser-tree');
    await tree.getByText('sketch2').waitFor({ timeout: 60000 });
    await page.mouse.click(700, 700);
    await page.keyboard.press('e');
    const distance = page.getByRole('textbox', { name: 'distance expression' });
    await distance.waitFor();
    await distance.fill('20'); await page.keyboard.press('Tab');
    await page.waitForTimeout(slow);                                    // the 20 mm preview is on its way (held back for slow ms)
    await settled(page, 'settled: the numbers are current');
    await distance.fill('5'); await page.keyboard.press('Tab');
    await page.waitForTimeout(okAfter);
    // item 49: from the change until its preview is built, the model's numbers are marked as the old value's
    assert.equal(await page.evaluate(() => document.body.classList.contains('mt-model-updating')), true, 'the old numbers are marked while the preview is built');
    await page.locator('.module-form button', { hasText: /^OK$/ }).click();
    await page.locator('.module-form').waitFor({ state: 'detached', timeout: 20000 });
    await page.waitForTimeout(slow);
    await settled(page, `OK ${okAfter} ms after typing: the insert is built`);
    await page.mouse.click(700, 700);
    await page.keyboard.press('u');
    await page.locator('.module-form').getByText('Boolean Union').waitFor();
    await page.waitForTimeout(slow + 2500);
    assert.doesNotMatch(await page.locator('.module-form').innerText(), /No module named/, `OK ${okAfter} ms after typing: Union builds on the extrude`);
    assert.ok(await tree.getByText('extrude2', { exact: true }).isVisible(), `OK ${okAfter} ms after typing: extrude2 stays`);
    await page.close();
  }
  console.log('insert with a slow preview: ok');
} finally {
  await browser.close();
  await studio.stop();
}
