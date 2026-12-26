// Sketch pass 7: Ctrl+S with a sketch open saves the sketch too (SolidWorks saves the sketch you are in). It had saved only the model, so a
// reload lost a new sketch that was not finished yet. The editor stays open, and Finish afterwards updates that sketch rather than adding it
// again. Starts its own throwaway Studio (needs ui/dist built). Run: cd ui && node test-sketch-save-open-live.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const file = path.join(studio.library, 'User Library', 'Table', 'Parts', 'Made', 'OakTableTop.mt');
const sketches = () => (fs.readFileSync(file, 'utf8').match(/module Geometry\.Sketches\.Sketch /g) || []).length;
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Table/Parts/Made/OakTableTop.mt');
  await page.waitForTimeout(4000);
  const before = sketches();
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor(); await page.waitForTimeout(1500);
  const box = await page.locator('.sketch-editor').boundingBox(), cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  await page.getByRole('button', { name: /^Rectangle/ }).first().click(); await page.waitForTimeout(200);
  await page.mouse.click(cx - 80, cy - 50); await page.waitForTimeout(200); await page.mouse.click(cx + 80, cy + 50); await page.waitForTimeout(1200);
  await page.keyboard.press('Escape');
  await page.keyboard.press('Control+s');
  for (let i = 0; i < 60 && sketches() === before; i++) await page.waitForTimeout(250);
  assert.equal(sketches(), before + 1, 'Ctrl+S wrote the open sketch into the file');
  assert.equal(await page.locator('.sketch-editor').count(), 1, 'the sketch stays open');
  await page.getByRole('button', { name: /^Finish/ }).last().click();
  await page.locator('.sketch-editor').waitFor({ state: 'hidden', timeout: 20000 });
  await page.waitForTimeout(2000);
  await page.keyboard.press('Control+s'); await page.waitForTimeout(3000);
  assert.equal(sketches(), before + 1, 'Finish updated the saved sketch, it did not add a second one');
  console.log('sketch save while open: ok');
} finally {
  await browser.close();
  studio.stop();
}
