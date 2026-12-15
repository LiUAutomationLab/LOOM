import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// The helpers (Oscar, Aref, Mehdi, Hamideh): the people button in the panel header picks one, the choice is kept, and each has a flat drawing where
// WebGL is not available. Run against a Studio:   STUDIO_URL=http://127.0.0.1:3095/ node test-personas-browser.mjs
// SHOTS=<folder> also saves a picture of each helper.
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const IDS = ['oscar', 'aref', 'mehdi', 'hamideh'], NAMES = ['Oscar', 'Aref', 'Mehdi', 'Hamideh'];

async function open(browser, { noWebgl = false } = {}) {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  if (noWebgl) await context.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...rest) { return /webgl/i.test(String(type)) ? null : original.call(this, type, ...rest); };
  });
  const page = await context.newPage();
  await page.goto(base);
  await page.locator('.hb-launcher').waitFor();
  return { context, page };
}

test('the people button picks the helper, the panel takes their name, and a reload keeps the choice', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser);
    await page.locator('.hb-launcher').click();
    assert.equal(await page.locator('.hb-head b').innerText(), 'Oscar', 'Oscar is the default');
    await page.locator('.hb-change').click();
    assert.deepEqual(await page.locator('.hb-people button > span:last-child').allInnerTexts(), NAMES);
    assert.equal(await page.locator('.hb-people button[aria-checked="true"]').count(), 1);
    for (const [index, name] of NAMES.entries()) {
      if (!await page.locator('.hb-people').count()) await page.locator('.hb-change').click();
      await page.locator('.hb-people button').nth(index).click();
      await page.waitForFunction(text => document.querySelector('.hb-head b')?.textContent === text, name);
      assert.equal(await page.locator('.hb-launcher').getAttribute('aria-label'), 'Hide ' + name);
      assert.match(await page.locator('.hb-voice:not(.hb-change)').getAttribute('aria-label'), new RegExp(name));
      assert.ok(await page.locator('.hb-launcher canvas').count() >= 1, `${name} is drawn in 3D`);
    }
    await page.reload();
    await page.locator('.hb-launcher').click();
    assert.equal(await page.locator('.hb-head b').innerText(), 'Hamideh', 'the last choice is kept');
    await page.locator('.hb-change').click();
    await page.locator('.hb-people button').nth(0).click();   // back to Oscar, so the next test starts from the default
    await context.close();
  } finally { await browser.close(); }
});

test('without WebGL every helper still has a face: Oscar his own flat drawing, the others a flat drawing of theirs', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser, { noWebgl: true });
    await page.locator('.hb-launcher').click();
    for (const [index, id] of IDS.entries()) {
      if (!await page.locator('.hb-people').count()) await page.locator('.hb-change').click();
      await page.locator('.hb-people button').nth(index).click();
      await page.waitForFunction(text => document.querySelector('.hb-head b')?.textContent === text, NAMES[index]);
      const launcher = page.locator('.hb-launcher');
      assert.equal(await launcher.locator('canvas').count(), 0, `${id} needs no WebGL`);
      assert.equal(await launcher.locator(id === 'oscar' ? '.emti' : `.e3-flat.e3-${id}`).count(), 1, `${id} has a flat drawing`);
      const box = await launcher.locator('svg').first().boundingBox();
      assert.ok(box && box.width > 20 && box.height > 20, `${id} is visible`);
      assert.equal(await launcher.locator('[role="img"]').getAttribute('aria-label'), `${NAMES[index]}, one of the LOOM helpers`);
      if (process.env.SHOTS) await page.locator('.hb-people').screenshot({ path: `${process.env.SHOTS}/flat-${id}.png` }).catch(() => {});
    }
    // the little drawings in the picker are the flat ones too
    if (!await page.locator('.hb-people').count()) await page.locator('.hb-change').click();
    assert.equal(await page.locator('.hb-people svg').count(), 4);
    if (process.env.SHOTS) await page.locator('.hb-people').screenshot({ path: `${process.env.SHOTS}/flat-picker.png` });
    await page.locator('.hb-people button').nth(0).click();
    await context.close();
  } finally { await browser.close(); }
});
