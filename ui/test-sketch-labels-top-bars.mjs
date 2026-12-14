// A dimension's value placed up under the top bars (the status chip, the tool's options, the Cancel/Finish corner) is moved out from under
// them, in a wide drawing and in a narrow one where the chip drops below the corner (data-crowded). The editor measures the bars as covers
// for placeLabels, as it does the Inspect panel. Starts its own throwaway Studio with the Repro test model:  node test-sketch-labels-top-bars.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  for (const width of [1400, 820]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    await page.goto(studio.base);
    await openModel(page, 'User Library/Repro/Repro.mt');
    await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
    await page.getByRole('button', { name: /^New sketch/ }).first().click();
    await page.getByRole('button', { name: /XY/ }).first().click();
    const editor = page.locator('.sketch-editor');
    await editor.waitFor();
    await page.waitForTimeout(1500);
    const box = await editor.boundingBox();
    const at = (x, y) => [box.x + x, box.y + y];
    const snap = page.getByRole('checkbox', { name: 'Snap to grid' });
    if (await snap.isChecked().catch(() => false)) await snap.uncheck();
    const bars = () => editor.evaluate(el => { const b = el.getBoundingClientRect(); return [...el.querySelectorAll(':scope > .sk-chip, :scope > .sk-corner')].map(n => n.getBoundingClientRect()).filter(r => r.width > 0).map(r => ({ left: r.left - b.left, top: r.top - b.top, right: r.right - b.left, bottom: r.bottom - b.top })); });
    const crowded = await editor.getAttribute('data-crowded');
    const lowest = Math.max(...(await bars()).map(r => r.bottom));
    // a line just below the bars, centred under the status chip (it lets clicks through), and its length's value placed up on the chip
    const chip = await editor.locator(':scope > .sk-chip:not(.sk-tool-options):not(.sk-palette-note)').evaluate((n, x0) => { const r = n.getBoundingClientRect(); return { x: (r.left + r.right) / 2 - x0, y: (r.top + r.bottom) / 2 }; }, box.x);
    const tree = await page.locator('.browser-tree').evaluate((n, x0) => n.getBoundingClientRect().right - x0, box.x).catch(() => 0);   // the Browser card floats over the drawing's left
    const y = lowest + 40, left = Math.max(chip.x - 100, tree + 30), right = Math.min(chip.x + 100, box.width - 20);
    await page.keyboard.press('l');
    await page.mouse.click(...at(left, y)); await page.mouse.click(...at(right, y)); await page.keyboard.press('Escape'); await page.waitForTimeout(600);
    await page.keyboard.press('d');
    await page.mouse.click(...at((left + right) / 2, y)); await page.waitForTimeout(300);
    await page.mouse.click(...at((left + right) / 2, chip.y - box.y)); await page.waitForTimeout(300);
    await page.getByRole('textbox', { name: 'Dimension' }).waitFor();
    await page.keyboard.press('Enter'); await page.waitForTimeout(1200);
    await page.keyboard.press('Escape'); await page.waitForTimeout(400);
    const labels = await editor.evaluate(el => { const b = el.getBoundingClientRect(); return [...el.querySelectorAll('.sk-dim text')].map(n => n.getBoundingClientRect()).map(r => ({ left: r.left - b.left, top: r.top - b.top, right: r.right - b.left, bottom: r.bottom - b.top })); });
    assert.ok(labels.length >= 1, `width ${width}: the dimension is drawn`);
    const now = await bars();
    for (const label of labels) for (const bar of now) {
      const covered = label.right > bar.left && label.left < bar.right && label.bottom > bar.top && label.top < bar.bottom;
      assert.ok(!covered, `width ${width}${crowded ? ' (crowded)' : ''}: a value ${JSON.stringify(label)} is under a top bar ${JSON.stringify(bar)}`);
    }
    console.log(`width ${width}${crowded ? ' (crowded)' : ''}: ${labels.length} value(s) clear of ${now.length} top bars`);
    await page.close();
  }
  console.log('labels clear of the top bars: ok');
} finally {
  await browser.close();
  await studio.stop();
}
