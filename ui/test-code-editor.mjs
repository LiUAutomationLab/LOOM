import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Run against a Studio that has User Library/Table/SimpleTable.mt:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-code-editor.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Code view: MT colours, edits reach the model, errors are marked, completion lists modules, undo restores', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 900 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.lens-switch').getByRole('button', { name: 'Code', exact: true }).click();
    await page.locator('.cm-editor').waitFor();
    // colours
    for (const cls of ['cm-mt-section', 'cm-mt-keyword', 'cm-mt-type', 'cm-mt-string', 'cm-mt-number', 'cm-mt-comment']) assert.ok(await page.locator(`.cm-line .${cls}`).count() > 0, cls);
    // the mirror textarea carries the same text, and filling it edits the model
    const mirror = page.getByRole('textbox', { name: 'Current model MT source' });
    const original = await mirror.inputValue();
    assert.match(original, /^MT Table \{/);
    assert.equal(await page.locator('.cm-line').first().innerText(), original.split('\n')[0]);
    // an error in the source is marked on its line
    await page.locator('.cm-line').nth(1).click();
    await page.keyboard.press('End');
    await page.keyboard.type(' @@');
    await page.locator('.source-diagnostics').waitFor();
    assert.match(await page.locator('.source-diagnostics').innerText(), /\(line 2\)/);
    assert.equal(await page.locator('.cm-lintRange').count(), 1);
    // undo uses the model's history and clears the error
    await page.keyboard.press('Control+z'); await page.keyboard.press('Control+z'); await page.keyboard.press('Control+z');
    await page.locator('.source-diagnostics').waitFor({ state: 'detached' });
    assert.equal(await mirror.inputValue(), original);
    // completion after `module`
    await page.locator('.cm-line').nth(21).click();
    await page.keyboard.type('    module Geometry.Solids.Ex');
    await page.locator('.cm-tooltip-autocomplete li').first().waitFor();
    assert.ok((await page.locator('.cm-tooltip-autocomplete li').allInnerTexts()).some(text => text.includes('Geometry.Solids.ExtrudedProfile')));
    await page.keyboard.press('Escape');
    for (let i = 0; i < 40; i++) await page.keyboard.press('Control+z');
    assert.equal(await mirror.inputValue(), original);
  } finally {
    await browser.close();
  }
});
