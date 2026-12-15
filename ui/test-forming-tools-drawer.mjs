import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Sheet > Create > Tool catalogue opens the forming tools drawer; picking a tool opens its feature with the tool set. Run against a Studio
// (on a scratch library) that has User Library/CadTools/SheetMetalTrayDemo.mt:
//   STUDIO_URL=http://127.0.0.1:3097/ node test-forming-tools-drawer.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Forming tools: the drawer lists the catalogue by kind, searches, and a pick opens the feature with that tool', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('SheetMetalTray');
    await page.getByTitle(/User Library[\\/]CadTools[\\/]SheetMetalTrayDemo\.mt$/).first().click();
    await page.locator('.ribbon-all').waitFor();
    const sheetTab = page.locator('.ribbon-tabs [role="tab"]', { hasText: /^Sheet$/ });
    await page.waitForTimeout(1500);   // a sheet model brings the Sheet tab forward by itself; clicking the tab in front folds the ribbon
    if (await sheetTab.getAttribute('aria-selected') !== 'true') await sheetTab.click();

    // the button is in the Create panel's list
    await page.locator('.ribbon button[title*="more create commands" i], .ribbon button[aria-label*="more create commands" i]').first().click();
    await page.getByRole('menuitem', { name: /^Tool catalogue/ }).click();
    const drawer = page.locator('.forming-tools-drawer');
    await drawer.waitFor();
    assert.match(await drawer.locator('.ribbon-drawer-head small').innerText(), /^20 in the catalogue$/);
    assert.deepEqual(await drawer.locator('h3').allInnerTexts(), ['Embosses', 'Extruded flanges', 'Lances', 'Louvres', 'Ribs']);
    assert.equal(await page.evaluate(() => document.activeElement === document.querySelector('.forming-tools-drawer input')), true);

    // search: name, then nothing, then back
    await drawer.getByLabel('Search forming tools').fill('m4');
    assert.deepEqual(await drawer.locator('.forming-tools-name').allInnerTexts(), ['Counter-sink emboss M4', 'Extruded hole M4']);
    await drawer.getByLabel('Search forming tools').fill('zzzz');
    assert.match(await drawer.locator('.ribbon-drawer-empty').innerText(), /No tool matches/);
    await drawer.getByLabel('Search forming tools').fill('extruded m4');
    assert.match(await drawer.locator('li small').first().innerText(), /^hole 3\.3, collar 3 high$/);

    // a pick closes the drawer and opens the feature with the tool chosen
    await drawer.locator('li button').first().click();
    await drawer.waitFor({ state: 'detached' });
    await page.locator('.module-form').waitFor();
    assert.match(await page.locator('#module-form-title').innerText(), /Forming Tool Catalogue/);
    assert.equal(await page.locator('.module-form select').first().inputValue(), '"Extruded hole M4"');
    await page.locator('.module-form').getByRole('button', { name: 'Cancel' }).click();

    // Escape closes it
    await page.locator('.ribbon button[title*="more create commands" i], .ribbon button[aria-label*="more create commands" i]').first().click();
    await page.getByRole('menuitem', { name: /^Tool catalogue/ }).click();
    await drawer.waitFor();
    await page.keyboard.press('Escape');
    await drawer.waitFor({ state: 'detached' });
  } finally {
    await browser.close();
  }
});
