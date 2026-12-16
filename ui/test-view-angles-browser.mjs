import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Spin and tilt: the small round view button goes to isometric and opens a strip (spin) and an arc (tilt) that follow the camera and can turn it.
// Run against a Studio that has User Library/Table/SimpleTable.mt:   STUDIO_URL=http://127.0.0.1:3100/ node test-view-angles-browser.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const MODEL = 'User Library/Table/SimpleTable.mt';

const read = async (page, which) => Number((await page.locator(`[data-readout="${which}"]`).textContent()).replace('°', ''));
const waitFor = (page, which, test) => page.waitForFunction(([name, source]) => { const el = document.querySelector(`[data-readout="${name}"]`); return el && new Function('v', `return (${source})(v)`)(Number(el.textContent.replace('°', ''))); }, [which, test.toString()], { timeout: 8000 });

async function open(browser) {
  const context = await browser.newContext({ viewport: { width: 1400, height: 900 } });
  await context.addInitScript(([saved]) => { try { if (!window.localStorage.getItem('mt-studio.tabs.v1')) window.localStorage.setItem('mt-studio.tabs.v1', saved); } catch { /* blocked */ } }, [JSON.stringify({ tabs: [MODEL], active: MODEL })]);
  const page = await context.newPage();
  await page.goto(base);
  await page.locator('.three-gizmo .gizmo-home').waitFor({ timeout: 60000 });
  await page.locator('.three-scene canvas').first().waitFor();
  await page.waitForTimeout(1500);
  return { context, page };
}

test('the view button goes to isometric and opens the spin and tilt control, which follows the camera', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser);
    assert.equal(await page.locator('.view-angles').count(), 0, 'closed until the button is pressed');
    assert.equal(await page.locator('.three-gizmo .gizmo-z, .three-gizmo .gizmo-y, .three-gizmo .gizmo-x').count(), 0, 'the Z, Y and X buttons are gone (the ball has them)');
    await page.locator('.three-gizmo .gizmo-home').click();
    await page.locator('.view-angles').waitFor();
    assert.equal(await page.locator('.gizmo-home').getAttribute('aria-expanded'), 'true');
    await waitFor(page, 'spin', v => v === 45);
    await waitFor(page, 'tilt', v => v > 30 && v < 36);   // isometric: spin 45, tilt about 33

    // the camera moves when the model is orbited with the mouse, and the readouts follow
    const scene = await page.locator('.three-scene canvas').first().boundingBox();
    const [x, y] = [scene.x + scene.width * 0.45, scene.y + scene.height * 0.5];
    await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 140, y, { steps: 10 }); await page.mouse.up();
    await waitFor(page, 'spin', v => Math.abs(v - 45) > 20);
    await context.close();
  } finally { await browser.close(); }
});

test('keys, stops and drags turn the model', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser);
    await page.locator('.three-gizmo .gizmo-home').click();
    await page.locator('.view-angles').waitFor();
    await waitFor(page, 'spin', v => v === 45);
    // arrow keys: spin steps by 45 degrees, tilt by stop
    await page.locator('[aria-label="Spin"]').focus();
    await page.keyboard.press('ArrowRight');
    await waitFor(page, 'spin', v => v === 90);
    await page.keyboard.press('ArrowLeft'); await page.keyboard.press('ArrowLeft');
    await waitFor(page, 'spin', v => v === 0);
    await page.locator('[aria-label="Tilt"]').focus();
    await page.keyboard.press('ArrowUp');
    await waitFor(page, 'tilt', v => v === 35 || v === 60);   // the next stop up: isometric reads about 32-35 degrees, so that is 35 or 60
    // a click on a tilt stop
    await page.locator('circle[data-tilt="90"]').click();
    await waitFor(page, 'tilt', v => v === 90);
    await page.locator('circle[data-tilt="0"]').click();
    await waitFor(page, 'tilt', v => v === 0);
    // dragging the tape follows the pointer: right turns the model back
    const tape = await page.locator('.va-tape-hit').boundingBox();
    const [cx, cy] = [tape.x + tape.width / 2, tape.y + tape.height / 2];
    const before = await read(page, 'spin');
    await page.mouse.move(cx, cy); await page.mouse.down(); await page.mouse.move(cx + 45, cy, { steps: 6 }); await page.mouse.up();   // 45 px is 50 degrees
    // the start value goes into the check's text: a closure variable does not reach the page (spin after a plan-view stop can be anything)
    await waitFor(page, 'spin', new Function('v', `return Math.abs(((v - ${before} + 540) % 360) - 180) > 40;`));
    const after = await read(page, 'spin');
    assert.notEqual(after, before, 'the tape moved the model');
    // dragging the tilt bead down the arc (it hangs below the button: plan view is straight under it)
    const bead = await page.locator('.va-bead-hit').boundingBox();
    const arc = await page.locator('.va-arc').boundingBox();
    await page.mouse.move(bead.x + bead.width / 2, bead.y + bead.height / 2); await page.mouse.down();
    await page.mouse.move(arc.x + arc.width, arc.y + arc.height - 4, { steps: 8 }); await page.mouse.up();   // the bottom end of the arc
    await waitFor(page, 'tilt', v => v >= 85);
    await context.close();
  } finally { await browser.close(); }
});

test('Escape puts it away, so does pressing the button again at isometric, and the button opens it again', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser);
    await page.locator('.three-gizmo .gizmo-home').click();
    await page.locator('.view-angles').waitFor();
    await page.keyboard.press('Escape');
    await page.locator('.view-angles').waitFor({ state: 'detached' });
    await page.locator('.three-gizmo .gizmo-home').click();
    await page.locator('.view-angles').waitFor();
    await waitFor(page, 'spin', v => v === 45);
    await page.waitForTimeout(700);
    await page.locator('.three-gizmo .gizmo-home').click();   // already at isometric: closes
    await page.locator('.view-angles').waitFor({ state: 'detached' });
    await context.close();
  } finally { await browser.close(); }
});

test('it stays open while the model is orbited with the mouse', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser);
    await page.locator('.three-gizmo .gizmo-home').click();
    await page.locator('.view-angles').waitFor();
    const scene = await page.locator('.three-scene canvas').first().boundingBox();
    await page.mouse.move(scene.x + scene.width * 0.4, scene.y + scene.height * 0.4); await page.mouse.down(); await page.mouse.move(scene.x + scene.width * 0.4 + 120, scene.y + scene.height * 0.4, { steps: 8 }); await page.mouse.up();
    assert.equal(await page.locator('.view-angles').count(), 1, 'a press on the model does not put it away');
    await context.close();
  } finally { await browser.close(); }
});

test('the perspective number is dragged, clicked flat and back, and kept; spin and tilt stay where they are', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser);
    await page.locator('.three-gizmo .gizmo-home').click();
    await waitFor(page, 'spin', v => v === 45);
    await page.waitForTimeout(700);
    const number = page.locator('[data-readout="lens"]'), shown = () => number.textContent(), view = async () => [await read(page, 'spin'), await read(page, 'tilt')];
    const kept = () => page.evaluate(() => { const { values } = JSON.parse(localStorage.getItem('mt-studio.settings.v1')); return [values['graphics.projection'] ?? 'perspective', values['graphics.fov'] ?? 45]; });
    const before = await view(), box = await page.locator('.va-lens-box').boundingBox(), x = box.x + 18, y = box.y + box.height / 2;
    const drag = async up => { await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x, y - up, { steps: 5 }); await page.mouse.up(); };
    assert.equal(await shown(), '45°');
    await drag(200); assert.equal(await shown(), '120°'); assert.deepEqual(await kept(), ['perspective', 120]);
    await page.mouse.click(x, y); assert.equal(await shown(), 'Flat'); assert.deepEqual(await kept(), ['orthographic', 120]);
    await page.mouse.click(x, y); assert.equal(await shown(), '120°', 'back to the angle from before');
    await drag(-300); assert.equal(await shown(), 'Flat');
    await page.locator('[aria-label="Perspective angle"]').focus();
    await page.keyboard.press('ArrowUp'); assert.equal(await shown(), '20°');
    await page.keyboard.press('ArrowUp'); assert.equal(await shown(), '25°'); assert.deepEqual(await kept(), ['perspective', 25]);
    await page.waitForTimeout(300);
    assert.deepEqual(await view(), before);
    await context.close();
  } finally { await browser.close(); }
});
