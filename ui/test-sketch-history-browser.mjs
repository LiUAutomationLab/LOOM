import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

// Editing a sketch rolls the model back to that sketch for as long as the editor is open; Finish and Cancel both put the roll-back bar
// back where it was (at the end, or where the user had left it). Run against a Studio serving the checked-in HandBuilt/MountingBracket
// model (STUDIO_URL, default 3031). Rewritten 2026-12-06 for the Browser of today: the sketch sits folded under the extrude made from it
// (sketch_1 under extrude_closed_profile1), and the Browser's roll-back bar says where it is in data-marker ('' = the end).
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
try {
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 } });
  const path = 'User Library/HandBuilt/MountingBracket.mt';
  await page.addInitScript(path => {
    localStorage.setItem('mt-studio.tabs.v1', JSON.stringify({ tabs: [path], active: path }));
    localStorage.setItem('mt-rollback-tip-seen', '1');
  }, path);
  await page.goto(studioForTests());
  const extrude = page.locator('.browser-module[data-module="extrude_closed_profile1"]');
  await extrude.waitFor({ timeout: 90000 });
  const bar = page.locator('.browser-rollback').first();
  const at = async () => bar.getAttribute('data-marker');
  const sketch = page.locator('.browser-module[data-module="sketch_1"]');
  assert.equal(await at(), '', 'the model opens with the bar at the end');
  for (const previous of ['', 'extrude_closed_profile1']) {
    if (previous) {
      await page.locator(`.browser-module[data-module="${previous}"]`).click({ button: 'right' });
      await page.getByText('Roll back to here', { exact: true }).click();
      await page.waitForFunction(name => document.querySelector('.browser-rollback')?.dataset.marker === name, previous);
    }
    for (const action of ['Finish', 'Cancel']) {
      if (!await sketch.isVisible()) await page.locator('.browser-nest-toggle[aria-label="Show sketch_1 under extrude_closed_profile1"]').click();
      await sketch.dblclick();
      const editor = page.locator('.sketch-editor');
      await editor.waitFor();
      await page.waitForFunction(() => document.querySelector('.browser-rollback')?.dataset.marker === 'sketch_1');
      await editor.getByRole('button', { name: new RegExp(action, 'i') }).first().click();
      await editor.waitFor({ state: 'hidden' });
      await page.waitForFunction(name => document.querySelector('.browser-rollback')?.dataset.marker === name, previous, { timeout: 15000 });
      console.log(action, 'restored', previous || 'end of history');
    }
  }
  // leave the file as it was: the bar at the end (a roll is a draft change; it is not saved)
  await page.locator('.browser-rollback-end').click().catch(() => {});
  await page.waitForFunction(() => document.querySelector('.browser-rollback')?.dataset.marker === '');
} finally {
  await browser.close();
}
