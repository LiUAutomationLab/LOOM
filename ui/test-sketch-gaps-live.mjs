// The SolidWorks gap round, in the browser (docs/sketching/SOLIDWORKS_HELP_PAGES_2026-11-21.md): Trim keeps the cut part as construction, Select over
// Geometry starts a box on a shape, the magnifier, pattern orbs that skip an instance, Override dimensions on drag, picking inside the magnifier (Ctrl holds it) and a varied pattern. (Radius and angle override are unit tested only: the lines this test draws are already horizontal and vertical, so a 90 degree angle would only repeat them.) Starts its own throwaway Studio
// (needs ui/dist built: cd ui && npx vite build). Run: cd ui && node test-sketch-gaps-live.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.addInitScript(() => { try { localStorage.setItem('mt-studio.settings.v1', JSON.stringify({ values: { 'sketch.overrideDimsOnDrag': true } })); } catch { /* none */ } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Repro/Repro.mt');
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor();
  await page.waitForTimeout(1500);
  const edges = () => page.locator('.sketch-editor path.sk-edge').count();
  const construction = () => page.locator('.sketch-editor path.sk-edge.construction').count();
  const line = async (x0, y0, x1, y1) => { await page.keyboard.press('l'); await page.mouse.click(x0, y0); await page.waitForTimeout(120); await page.mouse.click(x1, y1); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(250); };
  await line(600, 400, 900, 400); await line(700, 340, 700, 460); await line(820, 340, 820, 460);
  assert.equal(await edges(), 3, 'three lines drawn');

  // 3. Override dimensions on drag: the length is dimensioned, then the end is dragged past it
  await page.keyboard.press('d');
  await page.mouse.click(650, 400); await page.waitForTimeout(250); await page.mouse.click(650, 365); await page.waitForTimeout(400);
  const box = page.locator('input[aria-label="Dimension"]');
  await box.waitFor({ timeout: 4000 });
  await box.fill('100 mm'); await box.press('Enter'); await page.waitForTimeout(1200);
  await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
  assert.match(await page.locator('.sketch-editor').innerText(), /100 mm/, 'the dimension is there');
  await page.mouse.move(900, 400); await page.mouse.down(); await page.mouse.move(960, 400, { steps: 6 }); await page.mouse.up(); await page.waitForTimeout(1500);
  const after = await page.locator('.sketch-editor').innerText();
  assert.doesNotMatch(after, /\b100 mm/, 'the dimension followed the drag');
  assert.match(after, /(1[5-9]\d|[2-9]\d\d|1[0-4]\d|10[1-9]|9\d(\.\d+)?) mm/);
  await page.keyboard.press('Control+z'); await page.waitForTimeout(800);
  assert.match(await page.locator('.sketch-editor').innerText(), /100 mm/, 'undo puts the old value back');

  // 1. Trim, keeping the cut part as construction
  await page.keyboard.press('u');
  await page.getByLabel('Keep trimmed entities as construction geometry').check();
  await page.mouse.click(760, 400); await page.waitForTimeout(900);
  assert.equal(await construction(), 1, 'the part between the two crossings stays as construction');
  assert.equal(await edges(), 5, 'two pieces, the construction line and the two verticals');
  await page.keyboard.press('Control+z'); await page.waitForTimeout(600);
  assert.equal(await construction(), 0, 'undo takes it back');
  await page.getByLabel('Keep trimmed entities as construction geometry').uncheck();
  await page.keyboard.press('Escape');

  // 6. Select over Geometry: a press on a point starts a box
  await page.keyboard.press('Shift+T');
  await page.getByText(/Select over geometry/).waitFor();
  await page.mouse.move(700, 340); await page.mouse.down(); await page.mouse.move(740, 300, { steps: 4 });
  assert.equal(await page.locator('rect.sk-marquee').count(), 1, 'a box starts on the point');
  await page.mouse.up(); await page.waitForTimeout(200);
  await page.keyboard.press('Shift+T');
  assert.equal(await page.getByText(/Select over geometry/).count(), 0);

  // 5. Magnifier
  await page.keyboard.press('Shift+G');
  await page.mouse.move(650, 400); await page.waitForTimeout(300);
  assert.equal(await page.locator('.sk-loupe').count(), 1, 'the loupe is up');
  assert.ok(await page.locator('.sk-loupe svg g > *').count() > 3, 'it shows the drawing');
  await page.screenshot({ path: process.env.SHOT_DIR ? `${process.env.SHOT_DIR}/loupe.png` : undefined, type: 'png' }).catch(() => {});
  // 5b. Picking inside the magnifier: Ctrl holds the loupe, the pointer goes into it, and a click there picks what the loupe shows at that spot
  await page.keyboard.press('Escape'); await page.waitForTimeout(150);
  const picked = () => page.locator('.sketch-editor svg.sk-canvas:not(.sk-loupe-svg) path.sk-edge.selected').count();
  assert.equal(await picked(), 0, 'nothing is selected yet');
  await page.mouse.move(655, 400); await page.waitForTimeout(250);
  const loupeBox = await page.locator('.sk-loupe').boundingBox();
  await page.keyboard.down('Control');
  await page.mouse.move(loupeBox.x + loupeBox.width / 2, loupeBox.y + loupeBox.height / 2, { steps: 5 }); await page.waitForTimeout(250);
  const held = await page.locator('.sk-loupe').boundingBox();
  assert.ok(Math.abs(held.x - loupeBox.x) < 1 && Math.abs(held.y - loupeBox.y) < 1, 'the loupe stayed where it was while Ctrl was down');
  await page.mouse.down(); await page.mouse.up(); await page.waitForTimeout(250);
  await page.keyboard.up('Control'); await page.waitForTimeout(200);
  assert.equal(await picked(), 1, 'the click in the loupe picked the line it shows (the real sketch is empty there)');
  await page.keyboard.press('Escape'); await page.waitForTimeout(150);
  await page.keyboard.press('Shift+G');
  assert.equal(await page.locator('.sk-loupe').count(), 0);

  // 4. Pattern orbs: click one to skip it
  await page.mouse.click(700, 450); await page.waitForTimeout(200);      // select the first vertical
  await page.keyboard.press('q'); await page.waitForTimeout(300);
  assert.equal(await page.locator('.sk-orb').count(), 2, 'two copies beyond the original');
  await page.locator('.sk-orb').first().dispatchEvent('pointerdown'); await page.waitForTimeout(200);
  assert.equal(await page.locator('.sk-orb.skipped').count(), 1, 'one skipped');
  await page.getByLabel(/Pattern: copies/).press('Enter'); await page.waitForTimeout(900);
  assert.equal(await edges(), 4, 'only one copy was made');

  // 4b. Vary sketch: the text asks for each copy larger than the one before; the orbs still stand for the copies
  await page.mouse.click(820, 450); await page.waitForTimeout(200);
  await page.keyboard.press('q'); await page.waitForTimeout(300);
  const field = page.getByLabel(/Pattern: copies/);
  await field.fill('3, 20, 0 vary 4'); await page.waitForTimeout(250);
  assert.equal(await page.locator('.sk-orb').count(), 2, 'a varied pattern shows its orbs');
  await field.fill('to nowhere, 20'); await page.waitForTimeout(250);
  assert.equal(await page.locator('.sk-orb').count(), 0, 'a reference that is not there makes no pattern');
  await field.fill('3, 20, 0 vary 4'); await field.press('Enter'); await page.waitForTimeout(900);
  assert.equal(await edges(), 6, 'two varied copies were made');
  await page.keyboard.press('Control+z'); await page.waitForTimeout(500);
  assert.equal(await edges(), 4, 'one Ctrl+Z takes the pattern back');

  console.log('sketch gaps live: ok');
} finally {
  await browser.close();
  studio.stop();
}
