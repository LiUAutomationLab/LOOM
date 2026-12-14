// Sketch leftover: a dimension between two parallel lines, and from a point to a sloping line, takes one more click that places its value, and the
// place is kept (`at`), as the other dimensions are. Starts its own throwaway Studio (needs ui/dist built). Run: cd ui && node test-sketch-place-between-live.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Repro/Repro.mt');
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor();
  await page.waitForTimeout(1500);
  const line = async (x0, y0, x1, y1) => { await page.keyboard.press('l'); await page.mouse.click(x0, y0); await page.waitForTimeout(120); await page.mouse.click(x1, y1); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(250); };
  await line(700, 340, 700, 460); await line(820, 340, 820, 460);
  const box = page.locator('input[aria-label="Distance to the line"]');
  const labelAt = async text => page.locator('.sketch-editor g.sk-dim').filter({ hasText: text }).locator('rect').first().boundingBox();

  // two parallel lines: no box yet, the value follows the pointer, the click places it
  await page.keyboard.press('d');
  await page.mouse.move(700, 420); await page.mouse.click(700, 420); await page.waitForTimeout(250);
  await page.mouse.move(820, 420); await page.mouse.click(820, 420); await page.waitForTimeout(300);
  assert.equal(await box.count(), 0, 'no box before the placing click');
  await page.mouse.move(760, 300, { steps: 4 }); await page.waitForTimeout(200);
  await page.mouse.click(760, 300); await box.waitFor({ timeout: 4000 });
  await box.fill('40 mm'); await box.press('Enter'); await page.waitForTimeout(1500);
  await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(300);
  const placed = await labelAt('40 mm');
  assert.ok(placed, 'the value is drawn');
  const middle = [placed.x + placed.width / 2, placed.y + placed.height / 2];
  assert.ok(Math.abs(middle[1] - 300) < 30, `drawn at the placing click, not between the lines' middles (y ${middle[1]})`);
  console.log(`between: value at ${middle.map(Math.round)}`);

  // dragged: it stays where it is let go (one undo)
  await page.keyboard.press('Escape');
  await page.mouse.move(middle[0], middle[1]); await page.mouse.down(); await page.mouse.move(middle[0] + 10, middle[1] + 200, { steps: 6 }); await page.mouse.up(); await page.waitForTimeout(800);
  const dragged = await labelAt('40 mm');
  assert.ok(Math.abs(dragged.y + dragged.height / 2 - (middle[1] + 200)) < 20, `dragged to ${dragged.y}`);

  // a point to a sloping line: the same placing click
  await line(900, 300, 1000, 460);
  await page.keyboard.press('d');
  await page.mouse.move(820, 340); await page.mouse.click(820, 340); await page.waitForTimeout(250);
  await page.mouse.move(950, 380); await page.mouse.click(950, 380); await page.waitForTimeout(300);
  assert.equal(await box.count(), 0, 'no box before the placing click (gap)');
  await page.mouse.move(900, 250, { steps: 4 }); await page.mouse.click(900, 250); await box.waitFor({ timeout: 4000 });
  await box.press('Enter'); await page.waitForTimeout(1500);
  await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(300);
  const gaps = await page.locator('.sketch-editor g.sk-dim rect').evaluateAll(rows => rows.map(r => { const b = r.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; }));
  assert.ok(gaps.some(([x, y]) => Math.hypot(x - 900, y - 250) < 30), `a value at the placing click: ${JSON.stringify(gaps)}`);
  console.log('placed between dimensions: ok');
} finally {
  await browser.close();
  studio.stop();
}
