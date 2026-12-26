import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// The open-model tab strip with more tabs than room: arrows at each hidden end, a slim glowing line to drag, the wheel, and the chosen tab kept in
// sight, and the tabs never run under the view switch (Nodes, 3D, Code, ...). Run against a Studio whose library has the User Library models:
//   STUDIO_URL=http://127.0.0.1:3097/ node test-tab-strip-browser.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const MODELS = ['B2SimpleTruss/B2SimpleTruss', 'B3SlopedRoof/B3SlopedRoof', 'B4DiagonalPanels/B4DiagonalPanels', 'B5WovenCurves/B5WovenCurves', 'Bicycle/Bicycle', 'Bicycle/Parts/Made/AccessoriesCockpit',
  'Bicycle/Parts/Made/AccessoriesFork', 'Bicycle/Parts/Made/AccessoriesFrame'].map(name => `User Library/${name}.mt`);   // eight: the most tabs the Studio keeps open

async function open(browser, tabs, viewport = { width: 1100, height: 700 }) {
  const context = await browser.newContext({ viewport });
  await context.addInitScript(([saved]) => { try { if (!window.localStorage.getItem('mt-studio.tabs.v1')) window.localStorage.setItem('mt-studio.tabs.v1', saved); } catch { /* blocked */ } }, [JSON.stringify({ tabs, active: tabs[0] })]);
  const page = await context.newPage();
  await page.goto(base);
  await page.locator('.doc-tabs-shell').waitFor();
  await page.waitForFunction(count => document.querySelectorAll('.doc-tab').length === count, tabs.length);   // the saved tabs are put back once the library has loaded
  await page.waitForTimeout(300);
  return { context, page };
}
const state = page => page.evaluate(() => {
  const strip = document.querySelector('.doc-tabs'), box = element => { const r = element?.getBoundingClientRect(); return r && { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height }; };
  return { scrollLeft: strip.scrollLeft, room: strip.scrollWidth - strip.clientWidth, left: !document.querySelector('.doc-tabs-arrow.left').hidden, right: !document.querySelector('.doc-tabs-arrow.right').hidden,
    track: box(document.querySelector('.doc-tabs-track')), thumb: box(document.querySelector('.doc-tabs-thumb')), strip: box(strip), views: box(document.querySelector('.topbar-actions')), plus: box(document.querySelector('.doc-tab-new')),
    active: document.querySelector('.doc-tab.active .doc-tab-label span')?.textContent };
});

// clear of the view switch: on a row of their own above it (where the tabs are now), or ending before it starts
const clearOf = (box, views) => box.bottom <= views.top + 1 || box.right <= views.left + 1;

test('every tab fits: no arrows and no line', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser, MODELS.slice(0, 1));
    const s = await state(page);
    assert.equal(s.left || s.right, false);
    assert.equal(s.thumb, undefined, 'no thumb');
    assert.equal(await page.locator('.doc-tabs-track').isVisible(), false);
    await context.close();
  } finally { await browser.close(); }
});

test('more tabs than room: arrows, a glowing line that can be dragged, the wheel, and the tabs stay clear of the view switch', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser, MODELS, { width: 1000, height: 700 });
    let s = await state(page);
    assert.ok(s.room > 100, `there is something to scroll (${s.room})`);
    assert.equal(s.left, false, 'at the start: no left arrow');
    assert.equal(s.right, true, 'and a right arrow');
    assert.ok(clearOf(s.strip, s.views), `the tabs (${JSON.stringify(s.strip)}) are clear of the view switch (${JSON.stringify(s.views)})`);
    assert.ok(clearOf(s.plus, s.views), 'the + is not under the view switch either');
    assert.ok(s.thumb.width >= 28 && s.thumb.width < s.track.width, 'a thumb shorter than its track');
    assert.ok(s.thumb.height <= 6, 'a slim line');
    const glow = await page.locator('.doc-tabs-thumb').evaluate(element => getComputedStyle(element).boxShadow);
    assert.notEqual(glow, 'none', 'it glows');

    // the right arrow moves the tabs, and the left one appears
    await page.locator('.doc-tabs-arrow.right').click();
    await page.waitForFunction(() => document.querySelector('.doc-tabs').scrollLeft > 50);
    await page.waitForFunction(() => !document.querySelector('.doc-tabs-arrow.left').hidden);   // the arrow follows the scroll a moment later
    s = await state(page);
    assert.equal(s.left, true);

    // dragging the line to the far end shows the last tab and hides the right arrow
    const thumb = (await state(page)).thumb, track = (await state(page)).track, y = thumb.top ?? (await page.locator('.doc-tabs-thumb').boundingBox()).y + 1;
    const startX = thumb.left + thumb.width / 2;
    await page.mouse.move(startX, y); await page.mouse.down(); await page.mouse.move(track.right + 40, y, { steps: 8 }); await page.mouse.up();
    s = await state(page);
    assert.ok(s.room - s.scrollLeft < 2, 'dragged to the end');
    assert.equal(s.right, false, 'no right arrow at the end');
    assert.ok(s.thumb.right <= s.track.right + 1 && s.thumb.right >= s.track.right - 2, 'the thumb is at the end of its line');
    const last = await page.locator('.doc-tab').last().boundingBox();
    assert.ok(last.x + last.width <= s.strip.right + 1, 'the last tab is fully in view');

    // dragging back to the start
    const box2 = await page.locator('.doc-tabs-thumb').boundingBox();
    await page.mouse.move(box2.x + box2.width / 2, box2.y + 1); await page.mouse.down(); await page.mouse.move(s.track.left - 60, box2.y + 1, { steps: 8 }); await page.mouse.up();
    s = await state(page);
    assert.ok(s.scrollLeft < 2, 'dragged back to the start');

    // the wheel over the tabs scrolls them sideways
    await page.mouse.move((s.strip.left + s.strip.right) / 2, (s.strip.top + s.strip.bottom) / 2 - 3);
    await page.mouse.wheel(0, 240);
    await page.waitForFunction(() => document.querySelector('.doc-tabs').scrollLeft > 100);

    // clicking the line jumps there
    s = await state(page);
    await page.mouse.click(s.track.left + 4, (await page.locator('.doc-tabs-track').boundingBox()).y + 5);
    await page.waitForFunction(() => document.querySelector('.doc-tabs').scrollLeft < 40);

    // choosing a tab that is out of sight brings it into view: close tabs until only the far ones remain is slow, so click the last one after scrolling
    await page.locator('.doc-tabs-arrow.right').click();
    await page.waitForFunction(() => document.querySelector('.doc-tabs').scrollLeft > 50);
    const target = page.locator('.doc-tab').nth(6).getByRole('tab');
    await target.click();
    s = await state(page);
    const clicked = await page.locator('.doc-tab').nth(6).boundingBox();
    assert.ok(clicked.x >= s.strip.left - 1 && clicked.x + clicked.width <= s.strip.right + 1, 'the tab you chose is fully in view');
    await context.close();
  } finally { await browser.close(); }
});

test('narrower window: the arrows still keep the tabs clear of the view switch', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await open(browser, MODELS, { width: 900, height: 700 });
    const s = await state(page);
    assert.ok(clearOf(s.strip, s.views), `strip ${JSON.stringify(s.strip)} vs views ${JSON.stringify(s.views)}`);
    assert.equal(s.right, true);
    await context.close();
  } finally { await browser.close(); }
});
