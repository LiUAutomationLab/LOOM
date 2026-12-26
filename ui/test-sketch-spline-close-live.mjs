// Sketch pass 9: a spline closed by clicking its first point is one closed curve (its last point is its first), a profile, not a loop with
// two loose ends. Starts its own throwaway Studio (needs ui/dist built). Run: cd ui && node test-sketch-spline-close-live.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Table/Parts/Made/OakTableTop.mt');
  await page.waitForTimeout(3000);
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor(); await page.waitForTimeout(1500);
  const box = await page.locator('.sketch-editor').boundingBox(), cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  await page.getByRole('button', { name: /^Spline/ }).first().click(); await page.waitForTimeout(300);
  const ring = [[cx, cy - 60], [cx + 70, cy - 10], [cx + 40, cy + 60], [cx - 40, cy + 50]];
  for (const [x, y] of ring) { await page.mouse.move(x + 2, y + 1); await page.mouse.click(x, y); await page.waitForTimeout(250); }
  await page.mouse.move(cx + 2, cy - 58); await page.mouse.click(cx, cy - 60); await page.waitForTimeout(1200);
  assert.equal(await page.locator('.sketch-editor path.sk-edge').count(), 1, 'one spline');
  assert.equal(await page.locator('.sketch-editor circle.sk-point').count() - 1, 4, 'four points of it (the origin aside): the last click closed it, it did not add a fifth');
  const status = await page.locator('.sketch-editor').innerText();
  assert.doesNotMatch(status, /Open profile|loose end/i, 'a closed profile');
  console.log('spline close: ok');
} finally {
  await browser.close();
  studio.stop();
}
