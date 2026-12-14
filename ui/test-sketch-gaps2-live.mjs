// The second gap round, in the browser with real mouse events (headless Chrome, page.mouse): pattern Up to reference by a pick, Vary sketch by a picked
// named dimension, the loupe that holds still for a click without Ctrl, Corner trim keeping the cut part as construction, the radius / diameter and angle
// override on drag and the R / Ø labels. Needs ui/dist built: cd ui && npx vite build. Run: cd ui && node --test --test-concurrency=1 test-sketch-gaps2-live.mjs
import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

let studio, browser;
before(async () => {
  studio = await startStudio();
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
});
after(async () => { await browser?.close(); studio?.stop(); });

async function fresh(settings = {}) {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.addInitScript(values => { try { localStorage.setItem('mt-studio.settings.v1', JSON.stringify({ values })); } catch { /* none */ } }, settings);
  await page.goto(studio.base);
  await openModel(page, 'User Library/Repro/Repro.mt');
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor();
  await page.waitForTimeout(1500);
  const api = {
    page,
    edges: () => page.locator('.sketch-editor path.sk-edge').count(),
    construction: () => page.locator('.sketch-editor path.sk-edge.construction').count(),
    text: () => page.locator('.sketch-editor').innerText(),
    line: async (x0, y0, x1, y1) => { await page.keyboard.press('l'); await page.mouse.click(x0, y0); await page.waitForTimeout(120); await page.mouse.click(x1, y1); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(150); },
  };
  return api;
}

test('pattern Up to reference: click the point instead of typing its name; Esc backs out of the pick', async () => {
  const { page, edges } = await fresh();
  try {
    await page.keyboard.press('p'); await page.mouse.click(980, 600); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.waitForTimeout(150);
    await page.keyboard.press('l'); await page.mouse.click(600, 600); await page.waitForTimeout(120); await page.mouse.click(600, 540); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
    await page.keyboard.press('Control+a'); await page.waitForTimeout(250);
    await page.keyboard.press('q'); await page.waitForTimeout(400);
    const field = page.getByLabel(/Pattern: copies/);
    await field.waitFor({ timeout: 4000 });
    await page.getByRole('button', { name: 'Pick reference' }).click();
    assert.equal(await page.getByRole('status').filter({ hasText: 'Click the point or line the copies run up to' }).count(), 1, 'a status line says what to click');
    await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    assert.equal(await page.getByRole('status').filter({ hasText: 'Click the point or line the copies run up to' }).count(), 0, 'Esc backs out of the pick');
    assert.equal(await field.count(), 1, 'but the pattern box stays open');
    await page.getByRole('button', { name: 'Pick reference' }).click();
    await page.mouse.click(980, 600); await page.waitForTimeout(500);
    const text = await field.inputValue();
    assert.match(text, /^to p\w*, 20$/, 'the box now reads "to <point>, 20"');
    assert.ok(await page.locator('.sk-orb').count() >= 1, 'copies run toward the point');
    await field.press('Enter'); await page.waitForTimeout(900);
    assert.ok(await edges() >= 3, 'the copies were made');
  } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
});

test('Vary sketch by a picked named dimension', async () => {
  const { page, edges, text, line } = await fresh();
  try {
    await line(600, 400, 800, 400);
    await page.keyboard.press('d');
    await page.mouse.click(700, 400); await page.waitForTimeout(250); await page.mouse.click(700, 360); await page.waitForTimeout(400);
    const box = page.locator('input[aria-label="Dimension"]');
    await box.waitFor({ timeout: 4000 });
    await box.fill('w = 40 mm'); await box.press('Enter'); await page.waitForTimeout(1000);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
    assert.match(await text(), /w = 40 mm|40 mm/);
    await page.keyboard.press('Control+a'); await page.waitForTimeout(250);
    await page.keyboard.press('q'); await page.waitForTimeout(400);
    const field = page.getByLabel(/Pattern: copies/);
    await field.waitFor({ timeout: 4000 });
    await field.fill('3, 12, 12'); await page.waitForTimeout(150);
    await page.getByRole('button', { name: 'Pick dimension to vary' }).click();
    const value = page.locator('.sk-dim text').first();
    await value.click(); await page.waitForTimeout(400);
    assert.match(await field.inputValue(), /^3, 12, 12 vary \w+ 5$/, 'the dimension name went into the text');
    await field.press('Enter'); await page.waitForTimeout(1200);
    assert.equal(await edges(), 3, 'two copies');
    const after = await text();
    assert.match(after, /45 mm/); assert.match(after, /50 mm/);
  } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
});

test('the loupe holds still after a rest and a plain click inside it picks the magnified point', async () => {
  const { page, line } = await fresh();
  try {
    await line(600, 400, 900, 400);
    await page.keyboard.press('Shift+G');
    await page.mouse.move(655, 420); await page.waitForTimeout(200);
    await page.mouse.move(650, 420); await page.waitForTimeout(500);
    const box = await page.locator('.sk-loupe').boundingBox();
    assert.ok(box, 'the loupe is up');
    const picked = () => page.locator('.sketch-editor svg.sk-canvas:not(.sk-loupe-svg) path.sk-edge.selected').count();
    assert.equal(await picked(), 0);
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 8 }); await page.waitForTimeout(300);
    const held = await page.locator('.sk-loupe').boundingBox();
    assert.ok(Math.abs(held.x - box.x) < 1 && Math.abs(held.y - box.y) < 1, 'the loupe stayed where it was with no key down');
    // the loupe rests at 650,420 and shows the sketch 3 times larger: the line at y=400 is 20 px above that, 60 px above the loupe's middle
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2 - 60, { steps: 3 }); await page.mouse.down(); await page.mouse.up(); await page.waitForTimeout(300);
    assert.equal(await picked(), 1, 'a plain click in the loupe picked the line it shows (the real sketch has nothing under the loupe)');
    await page.keyboard.press('Escape'); await page.waitForTimeout(150);
    // away from it the loupe follows the pointer again, and a click outside it is the usual click
    await page.mouse.move(900, 700, { steps: 6 }); await page.waitForTimeout(500);
    const moved = await page.locator('.sk-loupe').boundingBox();
    assert.ok(Math.abs(moved.x - box.x) > 50, 'it follows the pointer once more');
    await page.keyboard.press('Shift+G');
    await page.mouse.click(750, 400); await page.waitForTimeout(250);
    assert.equal(await picked(), 1, 'a click outside the loupe selects as usual');
  } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
});

test('Corner trim keeps the cut halves as construction', async () => {
  const { page, edges, construction, line } = await fresh();
  try {
    await line(600, 400, 900, 400); await line(700, 340, 700, 460);
    await page.keyboard.press('u'); await page.waitForTimeout(200);
    await page.getByRole('radio', { name: 'Corner', exact: true }).click();
    await page.getByLabel('Keep trimmed entities as construction geometry').check();
    await page.mouse.click(630, 400); await page.waitForTimeout(300); await page.mouse.click(700, 360); await page.waitForTimeout(900);
    assert.equal(await construction(), 2, 'the cut half of each line stays as construction');
    assert.equal(await edges(), 4);
    await page.keyboard.press('Control+z'); await page.waitForTimeout(600);
    assert.equal(await construction(), 0, 'undo takes it back');
    assert.equal(await edges(), 2);
  } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
});

test('override on drag: an arc radius and the angle between lines follow the dragged end', async () => {
  const { page, text } = await fresh({ 'sketch.overrideDimsOnDrag': true });
  try {
    // an arc by centre: centre, start, end
    await page.keyboard.press('a');
    await page.getByRole('radio', { name: 'Centre' }).click();
    await page.mouse.click(600, 600); await page.waitForTimeout(150); await page.mouse.click(700, 600); await page.waitForTimeout(150); await page.mouse.click(600, 500); await page.waitForTimeout(400);
    await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    await page.keyboard.press('d');
    await page.mouse.click(670, 530); await page.waitForTimeout(300); await page.mouse.click(640, 560); await page.waitForTimeout(400);
    const box = page.locator('input[aria-label="Dimension"]');
    await box.waitFor({ timeout: 4000 });
    await box.fill('30 mm'); await box.press('Enter'); await page.waitForTimeout(1000);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
    const before = await text();
    assert.match(before, /30 mm/, 'the radius is dimensioned');
    // the arc's start point is dragged outward: the radius value follows
    const dots = page.locator('.sketch-editor svg.sk-canvas:not(.sk-loupe-svg) circle.sk-point:not(.origin)');
    let right = null;
    for (let i = 0; i < await dots.count(); i++) { const b = await dots.nth(i).boundingBox(); if (b && (!right || b.x > right.x)) right = b; }
    assert.ok(right, 'the arc end points are drawn');
    const [px, py] = [right.x + right.width / 2, right.y + right.height / 2];
    await page.mouse.move(px, py); await page.mouse.down(); await page.mouse.move(px + 60, py, { steps: 8 }); await page.mouse.up(); await page.waitForTimeout(1200);
    const after = await text();
    assert.doesNotMatch(after, /R30 mm/, 'the radius followed the drag'); assert.match(after, /R4\d\.\d+ mm/, 'the label shows the new radius'); assert.match(after, /Override on drag: 30 mm became/);
    await page.keyboard.press('Control+z'); await page.waitForTimeout(800);
    assert.match(await text(), /R30 mm/, 'one Ctrl+Z puts it back');
  } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
});

async function dotsRight(page, pick) {
  const dots = page.locator('.sketch-editor svg.sk-canvas:not(.sk-loupe-svg) circle.sk-point:not(.origin)');
  let found = null;
  for (let i = 0; i < await dots.count(); i++) { const b = await dots.nth(i).boundingBox(); if (b && (!found || pick(b, found))) found = b; }
  return found && [found.x + found.width / 2, found.y + found.height / 2];
}

test('override on drag: the angle between two lines follows the dragged end', async () => {
  const { page, text } = await fresh({ 'sketch.overrideDimsOnDrag': true });
  try {
    await page.keyboard.press('l');
    await page.mouse.click(600, 620); await page.waitForTimeout(150); await page.mouse.click(760, 620); await page.waitForTimeout(150); await page.mouse.click(700, 520); await page.waitForTimeout(250);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    await page.keyboard.press('d');
    await page.mouse.click(680, 620); await page.waitForTimeout(250); await page.mouse.click(730, 570); await page.waitForTimeout(300); await page.mouse.click(730, 610); await page.waitForTimeout(400);
    const box = page.locator('input[aria-label="Angle between the lines"]');
    await box.waitFor({ timeout: 4000 });
    await box.fill('60 deg'); await box.press('Enter'); await page.waitForTimeout(1200);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    assert.match(await text(), /60/, 'the angle is dimensioned');
    const top = await dotsRight(page, (b, f) => b.y < f.y);
    assert.ok(top);
    await page.mouse.move(top[0], top[1]); await page.mouse.down(); await page.mouse.move(top[0] + 70, top[1] - 5, { steps: 8 }); await page.mouse.up(); await page.waitForTimeout(1200);
    const after = await text();
    assert.match(after, /Override on drag: 60 deg became/, 'the angle took the value the drag made');
    await page.keyboard.press('Control+z'); await page.waitForTimeout(800);
    assert.match(await text(), /60/, 'one Ctrl+Z puts it back');
  } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
});

for (const [name, place, sign] of [['R', [740, 640], /R40 mm/], ['diameter', [860, 640], /Ø40 mm|Ø 40 mm/]]) {
  test(`the ${name === 'R' ? 'R' : 'Ø'} sign on a distance from a point to a centre line`, async () => {
    const { page, text } = await fresh();
    try {
      await page.keyboard.press('x');
      await page.mouse.click(800, 540); await page.waitForTimeout(150); await page.mouse.click(800, 700); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
      await page.keyboard.press('p'); await page.mouse.click(700, 620); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(150);
      await page.keyboard.press('d');
      await page.mouse.click(700, 620); await page.waitForTimeout(250); await page.mouse.click(800, 680); await page.waitForTimeout(300); await page.mouse.click(place[0], place[1]); await page.waitForTimeout(400);
      const box = page.locator('input[aria-label="Dimension"]');
      await box.waitFor({ timeout: 4000 });
      await box.fill('40 mm'); await box.press('Enter'); await page.waitForTimeout(1200);
      assert.match(await text(), sign, name === 'R' ? 'a radius is labelled R' : 'a diameter is labelled with the diameter sign');
    } catch (error) { await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-${Date.now()}.png` }).catch(() => {}); throw error; } finally { await page.close(); }
  });
}
