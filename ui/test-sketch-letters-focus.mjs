// Hand build item 51: a sketch tool letter (O, Fillet) works wherever focus is (the canvas, a ribbon button, a checkbox such as Snap to
// grid, a Browser button), but not inside a text box. Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-sketch-letters-focus.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;
const b = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await b.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(base);
  await openModel(page, 'User Library/Repro/Repro.mt');   // search finds it: the Projects list shows only the most recent few
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  const editor = page.locator('.sketch-editor'); await editor.waitFor(); await page.waitForTimeout(1500);
  const tool = () => editor.getAttribute('data-tool');
  const tries = {
    canvas: async () => { await page.mouse.click(700, 450); },
    ribbonButton: async () => { await page.locator('.ribbon-command', { hasText: /^Circle/ }).first().focus(); },
    checkbox: async () => { const c = page.locator('input[type="checkbox"]').first(); await c.focus(); },
    browserRow: async () => { await page.locator('.browser-tree button').first().focus(); },
  };
  for (const [name, focus] of Object.entries(tries)) {
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
    await page.keyboard.press('l');
    await focus();
    const where = await page.evaluate(() => document.activeElement?.tagName + ' ' + (document.activeElement?.type || '') + ' ' + (document.activeElement?.getAttribute('aria-label') || document.activeElement?.textContent || '').slice(0, 30));
    await page.keyboard.press('o'); await page.waitForTimeout(200);
    assert.equal(await tool(), 'fillet', `O picks Fillet with focus on ${name} (${where})`);
  }
  const box = page.locator('.sketch-editor input:not([type]), .sketch-editor input[type="text"], .sk-props input:not([type])').first();
  if (await box.count()) {
    await page.keyboard.press('Escape'); await page.keyboard.press('l');
    await box.focus(); await page.keyboard.press('o');
    assert.equal(await tool(), 'line', 'in a text box O is typed, not a tool');
  }
  console.log('sketch letters with focus anywhere: ok');
} finally {
  await b.close();
  studio.stop();
}
