import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// "All modules" is a button beside Search that opens a drawer from the right edge (it used to be a ribbon tab). Run against a Studio that
// has User Library/Table/SimpleTable.mt:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-all-modules-drawer.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('All modules: a button beside Search opens a drawer that slides in from the right', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.ribbon-all').waitFor();
    const button = page.locator('.ribbon-all'), drawer = page.locator('.ribbon-drawer');

    // not a tab any more, and next to Search
    const tabs = await page.locator('.ribbon-tabs [role="tab"]').allInnerTexts();
    assert.ok(tabs.length > 0 && !tabs.some(text => /all modules/i.test(text)), `tabs: ${tabs}`);
    assert.equal(await button.evaluate(element => element.nextElementSibling?.classList.contains('ribbon-search')), true);
    assert.equal(await button.getAttribute('aria-expanded'), 'false');
    assert.equal(await drawer.count(), 0);

    // it slides in from the right edge: the left edge starts at the window's edge and moves left to rest 440 px wide against it
    const lefts = await page.evaluate(() => new Promise(resolve => {
      const seen = [], began = performance.now();
      document.querySelector('.ribbon-all').click();
      const step = () => {
        const element = document.querySelector('.ribbon-drawer');
        if (element) seen.push(Math.round(element.getBoundingClientRect().left));
        if (performance.now() - began < 450) requestAnimationFrame(step); else resolve(seen);
      };
      step();
    }));
    assert.ok(lefts.length > 4, `samples: ${lefts}`);
    assert.ok(lefts[0] > 1300, `starts off the right edge: ${lefts[0]}`);
    assert.ok(lefts.every((value, index) => index === 0 || value <= lefts[index - 1]), `only moves left: ${lefts}`);
    const rest = await drawer.boundingBox();
    assert.equal(Math.round(rest.x + rest.width), 1500);
    assert.equal(Math.round(rest.width), 440);
    assert.equal(await button.getAttribute('aria-expanded'), 'true');
    assert.equal(await drawer.getAttribute('role'), 'dialog');

    // the library: groups and module buttons, the filter has the focus
    assert.match(await drawer.locator('.ribbon-drawer-head small').innerText(), /^\d+ in the library$/);
    assert.ok(await drawer.locator('.ribbon-groups [role="tab"]').count() >= 10);
    assert.ok(await drawer.locator('.ribbon-drawer-grid .ribbon-button').count() > 5);
    assert.equal(await page.evaluate(() => document.activeElement === document.querySelector('.ribbon-drawer input')), true);

    // the filter searches every group; clearing it brings the groups back
    await drawer.getByLabel('Filter modules').fill('plate');
    const found = await drawer.locator('.ribbon-drawer-grid .ribbon-button span').allInnerTexts();
    assert.ok(found.includes('Planar Quad Plate') && found.includes('Base Plate'), `found: ${found}`);
    assert.equal(await drawer.locator('.ribbon-groups').count(), 0);
    await drawer.getByLabel('Filter modules').fill('zzzzzz');
    assert.match(await drawer.locator('.ribbon-drawer-empty').innerText(), /No module matches/);
    await drawer.getByLabel('Filter modules').fill('');
    assert.equal(await drawer.locator('.ribbon-groups').count(), 1);

    // Escape slides it out and gives the focus back to the button
    await page.keyboard.press('Escape');
    await drawer.waitFor({ state: 'detached' });
    assert.equal(await page.evaluate(() => document.activeElement === document.querySelector('.ribbon-all')), true);
    assert.equal(await button.getAttribute('aria-expanded'), 'false');

    // a click anywhere else closes it; the button toggles it
    await button.click();
    await drawer.waitFor();
    await page.locator('.three-viewport canvas').click({ position: { x: 300, y: 300 } });
    await drawer.waitFor({ state: 'detached' });
    await button.click();
    await drawer.waitFor();
    await button.click();
    await drawer.waitFor({ state: 'detached' });

    // choosing a module closes the drawer and opens the Insert form, as the tab's buttons did
    await button.click();
    await drawer.getByRole('button', { name: 'Box', exact: true }).click();
    await drawer.waitFor({ state: 'detached' });
    await page.locator('.module-form').waitFor();
    assert.match(await page.locator('#module-form-title').innerText(), /Insert\s+Box/);
    await page.locator('.module-form').getByRole('button', { name: 'Cancel' }).click();

    // the "All modules…" line at the foot of a panel's More menu opens it too
    await page.locator('.ribbon-more').first().click();
    await page.locator('.ribbon-more-menu').getByRole('button', { name: 'All modules…' }).click();
    await drawer.waitFor();
    assert.equal(await page.locator('.ribbon-more-menu').count(), 0);
    await page.keyboard.press('Escape');
    await drawer.waitFor({ state: 'detached' });

    // every workspace has the button, except Optimise (which never had the tab)
    const choose = async name => {
      await page.locator('.ribbon-space-button').click();
      await page.locator('.ribbon-space-menu').getByRole('menuitemradio', { name: new RegExp(`^${name}`) }).click();
    };
    for (const name of ['Production', 'Review', 'Documents', 'Agentic']) {   // Make became Production when Design took the modelling tabs (b4f5279b)
      await choose(name);
      await button.waitFor();
      assert.equal(await drawer.count(), 0, name);
      await button.click();
      await drawer.waitFor();
      await button.click();
      await drawer.waitFor({ state: 'detached' });
    }
    await choose('Optimise');
    await page.waitForTimeout(600);
    assert.equal(await button.count(), 0);
  } finally {
    await browser.close();
  }
});

test('All modules: in a narrow window the drawer fits and the page does not scroll sideways', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 800 } });
    await page.goto(base);
    await page.locator('.library-toggle').click();   // below 680 px the library starts closed: the top bar's Library button opens it
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.ribbon-all').waitFor({ state: 'attached' });
    await page.evaluate(() => document.querySelector('.ribbon-all').click());
    await page.locator('.ribbon-drawer').waitFor();
    await page.waitForTimeout(400);
    const box = await page.locator('.ribbon-drawer').boundingBox();
    assert.ok(box.x >= 0 && box.x + box.width <= 390, JSON.stringify(box));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  } finally {
    await browser.close();
  }
});

test('All modules: with the Learn panel open the drawer rests beside it, and the tour has a button for it', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1700, height: 950 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.ribbon-all').waitFor();
    await page.locator('.learn-toggle').click();
    await page.locator('.learn-panel').waitFor();
    await page.locator('.learn-panel').getByText('A tour of LOOM').first().click();
    const button = page.locator('.learn-panel').getByRole('button', { name: 'Show All modules' });
    await button.scrollIntoViewIfNeeded();
    // the tour says how to find the drawer, and its button opens it
    assert.match(await page.locator('.learn-panel').innerText(), /All modules.*drawer.*right edge/s);
    await button.click();
    const drawer = page.locator('.ribbon-drawer');
    await drawer.waitFor();
    await page.waitForTimeout(400);
    const [shelf, learn] = [await drawer.boundingBox(), await page.locator('.learn-panel').boundingBox()];
    assert.ok(shelf.x + shelf.width <= learn.x + 1, `the drawer ends at ${shelf.x + shelf.width}, the tutorial starts at ${learn.x}`);
    assert.ok(learn.width > 200);
    // reading or clicking in the tutorial does not close it; Escape does
    await page.locator('.learn-panel').click({ position: { x: 60, y: 200 } });
    await page.waitForTimeout(300);
    assert.equal(await drawer.count(), 1);
    await page.keyboard.press('Escape');
    await drawer.waitFor({ state: 'detached' });
  } finally {
    await browser.close();
  }
});
