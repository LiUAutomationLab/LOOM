// The orbs of a feature pattern, in the browser (F-m): on the Mounting bracket, the Feature pattern panel shows an orb at every instance in the 3D view; a click on one
// writes it into Skip and the preview rebuilds; a second click brings it back. Starts its own throwaway Studio (needs ui/dist built: cd ui && npx vite build).
// Run: cd ui && node test-feature-pattern-orbs-live.mjs   (SHOTS=<folder> saves screenshots)
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/HandBuilt/MountingBracket.mt');
  await page.locator('.browser-tree').getByText('hole_wizard2').waitFor({ timeout: 60000 });
  await page.waitForTimeout(2500);
  await page.getByRole('tab', { name: 'Solid', exact: true }).click().catch(() => page.getByText('Solid', { exact: true }).first().click());
  await page.waitForTimeout(500);
  await page.getByRole('button', { name: /^Linear pattern/ }).first().click({ timeout: 8000 });
  const panel = page.locator('.module-form');
  await panel.waitFor({ timeout: 10000 });
  await page.waitForTimeout(1500);
  const orbs = () => page.locator('.pattern-orb');
  assert.equal(await orbs().count(), 3, 'three orbs for count 3');
  await panel.getByText('More', { exact: true }).click();
  const skipField = panel.locator('input[aria-label="Skip"], input[placeholder*="skip" i]').first();
  const shot = name => process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/orbs-${name}.png` }) : null;
  await shot('1-three');
  await orbs().nth(1).click(); await page.waitForTimeout(1500);
  await shot('2-skipped');
  assert.equal(await page.locator('.pattern-orb.skipped').count(), 1, 'the clicked orb is crossed');
  assert.match(await panel.innerText(), /\[1\]/, 'the Skip field holds [1]');
  await shot('2-skipped');
  await orbs().nth(0).click({ force: true }); await page.waitForTimeout(500);
  assert.equal(await page.locator('.pattern-orb.skipped').count(), 1, 'the original cannot be skipped');
  await orbs().nth(2).click(); await page.waitForTimeout(800);
  assert.equal(await page.locator('.pattern-orb.skipped').count(), 2);
  await orbs().nth(1).click(); await page.waitForTimeout(800);
  assert.equal(await page.locator('.pattern-orb.skipped').count(), 1, 'a second click brings it back');
  assert.match(await panel.innerText(), /\[2\]/);
  await shot('3-back');
  await panel.getByRole('button', { name: 'Cancel' }).click(); await page.waitForTimeout(500);
  assert.equal(await orbs().count(), 0, 'the orbs go with the panel');
  console.log('feature pattern orbs: ok');
} finally { await browser.close(); await studio.stop(); }
