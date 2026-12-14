// Hand build items 39 and 33: in Angle plane, "XY" typed in the Plane box is the origin XY plane, and Enter there moves to the next row
// instead of inserting the plane with the default axis and angle unseen. Enter in the last row inserts it. Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-enter-moves-on.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(base);
  await openModel(page, 'User Library/Repro/Repro.mt');   // search finds it: the Projects list shows only the most recent few
  const tree = page.locator('.browser-tree');
  await tree.getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('tab', { name: 'Sketch' }).click();
  const anglePlane = page.getByRole('button', { name: /^Angle plane/ }).first();
  if (await anglePlane.isVisible()) await anglePlane.click();
  else { await page.locator('.ribbon-more', { hasText: /^Sketch/ }).click(); await page.getByRole('menuitem', { name: /^Angle plane/ }).click(); }   // in the Sketch panel's more list when the ribbon is narrow
  const form = page.locator('.module-form');
  const plane = form.getByLabel('plane expression');
  await form.locator('[data-step="plane"]').waitFor();
  if (!(await plane.isVisible())) await form.locator('[data-step="plane"] button.step-head').click();
  await plane.waitFor();
  await plane.fill('XY');
  await plane.press('Enter');
  await page.waitForTimeout(800);
  assert.ok(await form.isVisible(), 'Enter in the Plane row does not insert the plane');
  const focused = await page.evaluate(() => document.activeElement?.closest('[data-step]')?.dataset.step);
  assert.notEqual(focused, 'plane', 'Enter moved on to the next row');
  await page.waitForTimeout(1500);
  assert.doesNotMatch(await form.innerText(), /Unknown MT symbol/, 'XY is the origin XY plane');
  // item 50: Enter in Union's Tool row goes on to Tools (a step of its own now), not to OK
  await form.getByRole('button', { name: 'Cancel' }).click();
  await form.waitFor({ state: 'detached' });
  await page.mouse.click(700, 700);
  await page.keyboard.press('u');
  await form.getByText('Boolean Union').waitFor();
  await form.locator('[data-step="tools"]').waitFor();
  const target = form.getByLabel('target expression');               // a target, so the Union is ready to apply
  if (!(await target.isVisible())) await form.locator('[data-step="target"] button.step-head').click();
  await target.fill('extrude1.solid');
  const tool = form.getByLabel('tool expression');
  if (!(await tool.isVisible())) await form.locator('[data-step="tool"] button.step-head').click();
  await tool.fill('extrude1.solid');                                  // both filled: the Union could be applied
  await tool.press('Enter');
  await page.waitForTimeout(500);
  assert.ok(await form.isVisible(), 'Enter in Tool does not apply the Union');
  assert.equal(await page.evaluate(() => document.activeElement?.closest('[data-step]')?.dataset.step), 'tools', 'Enter in Tool moves to Tools');
  console.log('enter moves on: ok');
} finally {
  await browser.close();
  studio.stop();
}
