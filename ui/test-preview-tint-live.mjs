// Preview tint on an edited extrude (sketch pass 3/4: could not be watched with the pane hidden): a longer extrude previews as added material,
// a shorter one as taken away. Starts its own throwaway Studio (needs ui/dist built). Run: cd ui && node test-preview-tint-live.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Repro/Repro.mt');
  await page.locator('.browser-tree').getByText('extrude1').waitFor({ timeout: 60000 });
  await page.waitForTimeout(2000);
  await page.locator('.browser-tree').getByText('extrude1').dblclick();
  const form = page.locator('.module-form');
  await form.waitFor({ timeout: 10000 });
  const distance = form.locator('input').filter({ has: page.locator('xpath=self::*[contains(@value, "20")]') }).first();
  const field = (await distance.count()) ? distance : form.getByLabel(/distance/i).first();
  const note = page.locator('.preview-tint-note');
  const noteText = async () => { for (let i = 0; i < 60; i += 1) { const text = (await note.isVisible()) ? await note.innerText() : ''; if (/adds|takes away/.test(text)) return text; await page.waitForTimeout(250); } return ''; };
  await field.fill('35 mm'); await field.press('Tab');
  const longer = await noteText();
  console.log(`35 mm: ${longer}`);
  assert.match(longer, /adds/); assert.doesNotMatch(longer, /takes away/);
  await field.fill('8 mm'); await field.press('Tab'); await page.waitForTimeout(500);
  let shorter = ''; for (let i = 0; i < 60 && !/takes away/.test(shorter); i += 1) { shorter = await noteText(); await page.waitForTimeout(250); }
  console.log(`8 mm: ${shorter}`);
  assert.match(shorter, /takes away/); assert.doesNotMatch(shorter, /adds/);
  console.log('preview tint: ok');
} finally {
  await browser.close();
  studio.stop();
}
