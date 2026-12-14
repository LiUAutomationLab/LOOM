import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Run against a Studio that has User Library/Table/SimpleTable.mt:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-code-split.mjs
const base = process.env.STUDIO_URL || 'http://127.0.0.1:3031/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Code + 3D: both panes, linked selection both ways, live edits, keyboard divider', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1700, height: 950 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.lens-switch').getByRole('button', { name: 'Code and 3D side by side: select in one and the other follows', exact: true }).click();

    // the code and the model are on screen together, with the ribbon above the model
    await page.locator('.split-view .cm-editor').waitFor();
    await page.locator('.split-view .three-viewport canvas').waitFor();
    await page.locator('.split-view .ribbon').waitFor();
    await page.waitForFunction(() => document.querySelectorAll('.cm-line').length > 40);
    await page.locator('.cm-mt-build-dot').first().waitFor({ timeout: 60000 });   // the build's results add lines above modules: let them land before measuring
    assert.equal(await page.locator('.split-view .cm-editor:visible').count(), 1);
    const byText = text => page.locator('.cm-line', { hasText: text }).first();
    const mirror = page.locator('.source-mirror');
    const original = await mirror.inputValue();

    // code -> 3D: putting the caret in a statement selects what it built
    await byText('module Geometry.Solids.PlanarQuadPlate top;').click();
    await page.waitForFunction(() => /^top\b/i.test(document.querySelector('.pane-summary strong')?.textContent || ''));

    // 3D -> code: choosing an object moves the caret to its statement
    const option = await page.locator('select[aria-label="Selected geometry object"] option', { hasText: 'legs' }).first().getAttribute('value');
    await page.locator('select[aria-label="Selected geometry object"]').selectOption(option);
    await page.waitForFunction(() => /legs/.test(document.querySelector('.cm-activeLine')?.textContent || ''));

    // an edit in the code reaches the model beside it (the Inspector shows lengths in the document's units, mm)
    const length = page.getByLabel('Parameter tableLength', { exact: true });
    await length.waitFor();
    assert.equal(await length.inputValue(), '1600');
    await byText('parameter Length tableLength').click();
    await page.keyboard.press('End');
    for (let i = 0; i < 3; i++) await page.keyboard.press('ArrowLeft');   // just after 1.6, before " m;"
    await page.keyboard.press('Backspace'); await page.keyboard.press('Backspace'); await page.keyboard.press('Backspace');
    await page.keyboard.type('2');
    await page.waitForFunction(() => document.querySelector('input[aria-label="Parameter tableLength"]')?.value === '2000', null, { timeout: 20000 });
    for (let i = 0; i < 10; i++) await page.keyboard.press('Control+z');
    await page.waitForFunction(text => document.querySelector('.source-mirror').value === text, original);

    // the divider moves with the arrow keys and remembers its place
    const divider = page.getByRole('separator', { name: 'Resize the panes' });
    const before = Number(await divider.getAttribute('aria-valuenow'));
    await divider.focus();
    await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight');
    assert.equal(Number(await divider.getAttribute('aria-valuenow')), before + 4);
    await page.locator('.lens-switch').getByRole('button', { name: '3D', exact: true }).click();
    await page.locator('.lens-switch').getByRole('button', { name: 'Code and 3D side by side: select in one and the other follows', exact: true }).click();
    assert.equal(Number(await page.getByRole('separator', { name: 'Resize the panes' }).getAttribute('aria-valuenow')), before + 4);
    await page.getByRole('separator', { name: 'Resize the panes' }).dblclick();
    assert.equal(Number(await page.getByRole('separator', { name: 'Resize the panes' }).getAttribute('aria-valuenow')), 42);

    // the single views still work
    await page.locator('.lens-switch').getByRole('button', { name: 'Code', exact: true }).click();
    await page.locator('.cm-editor').waitFor();
    assert.equal(await page.locator('.split-view').count(), 0);
  } finally {
    await browser.close();
  }
});
