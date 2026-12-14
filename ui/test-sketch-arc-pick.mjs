// Hand build items 43 and 46: a Centre-mode arc with all three clicks on empty paper is made (it was always refused); Escape drops a
// half-drawn one; and a click on the point where a line meets the arc selects that point, not the line. Starts its own throwaway Studio with the Repro test model (tests/fixtures/removed_models/User Library/old/Repro/Repro.mt):  node test-sketch-arc-pick.mjs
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
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor();
  await page.waitForTimeout(1500);
  // item 51: the tool letters the buttons' tooltips name pick their tools (O Fillet among them)
  for (const [key, tool] of [['o', 'fillet'], ['g', 'tangent'], ['n', 'polygon'], ['b', 'slot'], ['u', 'trim'], ['d', 'dimension']]) {
    await page.keyboard.press(key);
    assert.equal(await page.locator('.sketch-editor').getAttribute('data-tool'), tool, `${key.toUpperCase()} picks ${tool}`);
  }
  await page.keyboard.press('Escape');
  const edges = () => page.locator('.sketch-editor path.sk-edge').count();
  await page.keyboard.press('a');
  await page.getByRole('radio', { name: 'Centre' }).click();
  // Escape drops a half-drawn arc
  await page.mouse.click(700, 520); await page.mouse.click(780, 470); await page.mouse.move(640, 460);
  assert.equal(await page.locator('.sk-preview').count(), 1);
  await page.keyboard.press('Escape');
  await page.mouse.move(650, 470);
  assert.equal(await page.locator('.sk-preview').count(), 0, 'Escape dropped the half-drawn arc');
  // three clicks on empty paper make an arc
  const before = await edges();
  await page.mouse.click(700, 520); await page.waitForTimeout(150);
  await page.mouse.click(780, 470); await page.waitForTimeout(150);
  await page.mouse.click(620, 465); await page.waitForTimeout(800);
  assert.equal(await edges(), before + 1, 'the arc is made');
  assert.doesNotMatch(await page.locator('.sketch-editor').innerText(), /The end must be in a different direction/);
  // a line from the arc's start; then the junction point is picked, not the line
  await page.keyboard.press('l');
  await page.mouse.click(780, 470); await page.mouse.click(860, 470); await page.keyboard.press('Escape'); await page.waitForTimeout(600);
  await page.keyboard.press('Escape');
  await page.mouse.click(820, 600); await page.waitForTimeout(300);      // select the line first, as before the bug showed it
  await page.mouse.click(820, 470); await page.waitForTimeout(300);
  await page.mouse.move(780, 470); await page.mouse.down(); await page.mouse.move(781, 471); await page.mouse.up();   // a click with a 1 px wobble
  await page.waitForTimeout(500);
  const inspect = await page.locator('body').innerText();
  assert.match(inspect, /Point p\d+/, 'the point is selected');
  assert.doesNotMatch(inspect, /Line l\d+/, 'not the line');
  console.log('sketch arc and pick: ok');
} finally {
  await browser.close();
  studio.stop();
}
