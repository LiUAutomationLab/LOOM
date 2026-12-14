import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// The status bar's "Newer code is available" chip. The server's answers are replaced here, so this does not depend on any file being stale. Run against a Studio:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-stale-notice.mjs
const base = process.env.STUDIO_URL || 'http://127.0.0.1:3031/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const COMMAND = 'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\Apps\\MT_Studio\\cadagent\\studio.ps1" update -Port 3081';

async function open(browser, answer) {
  const context = await browser.newContext({ viewport: { width: 1500, height: 950 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await context.newPage();
  let reply = answer;
  const asked = [];
  await page.route('**/api/freshness', route => {
    asked.push(Date.now());
    if (reply === 'down') route.abort(); else route.fulfill({ contentType: 'application/json', body: JSON.stringify(typeof reply === 'function' ? reply() : reply) });
  });
  await page.goto(base);
  await page.locator('.status-bar').waitFor();
  return { page, asked, set: value => { reply = value; } };
}
const current = page => page.evaluate(() => /assets\/index-[\w-]+\.js/.exec(document.querySelector('script[type="module"][src*="/assets/index-"]')?.getAttribute('src') || '')?.[0] || null);
const wake = page => page.evaluate(() => window.dispatchEvent(new Event('focus')));      // what coming back to the window does: ask now, not in half a minute

test('nothing is behind: no chip, and the question was asked', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const stub = await open(browser, { server_stale: false, changed_count: 0, changed_files: [], ui_bundle: null, update_command: COMMAND });
    await stub.page.waitForTimeout(800);
    assert.ok(stub.asked.length >= 1, 'the window asks when it opens');
    assert.equal(await stub.page.locator('.status-fresh').count(), 0);
  } finally { await browser.close(); }
});

test('server code changed: a chip, the files named, the command copied, and it can be hidden until something changes', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const stale = { server_stale: true, changed_count: 3, changed_files: ['kernel/geometry_kernel.py', 'studio/studio_server.py'], ui_bundle: null, update_command: COMMAND };
    const { page, set } = await open(browser, stale);
    const chip = page.locator('.status-fresh-chip');
    await chip.waitFor();
    assert.equal((await chip.innerText()).trim(), 'Newer code is available: restart');
    assert.equal(await chip.getAttribute('aria-expanded'), 'false');
    assert.equal(await page.locator('.status-fresh-pop').count(), 0);

    await chip.click();
    const pop = page.locator('.status-fresh-pop');
    await pop.waitFor();
    assert.equal(await chip.getAttribute('aria-expanded'), 'true');
    const text = await pop.innerText();
    assert.match(text, /3 code files have changed since this server started \(kernel\/geometry_kernel\.py, studio\/studio_server\.py and 1 more\)/);
    assert.match(text, /Restart the Studio to use them/);
    assert.equal(await pop.locator('code').innerText(), COMMAND);
    assert.equal(await pop.getByRole('button', { name: 'Reload this page' }).count(), 0, 'the interface is current: no reload button');
    // the popover sits above the status bar, inside the window, and is what is on top there (the page's own panels must not cover it)
    const box = await pop.boundingBox(), bar = await page.locator('.status-bar').boundingBox();
    assert.ok(box.y + box.height <= bar.y + 1 && box.x >= 0 && box.x + box.width <= 1500, JSON.stringify({ box, bar }));
    const onTop = await page.evaluate(() => [[0.04, 0.04], [0.96, 0.04], [0.5, 0.5], [0.04, 0.96], [0.96, 0.96]].map(([fx, fy]) => { const r = document.querySelector('.status-fresh-pop').getBoundingClientRect(); return Boolean(document.elementFromPoint(r.left + r.width * fx, r.top + r.height * fy)?.closest('.status-fresh-pop')); }));
    assert.deepEqual(onTop, [true, true, true, true, true], 'something else is painted over the popover (Oscar floats near its lower left corner)');

    await pop.getByRole('button', { name: 'Copy update command' }).click();
    await pop.getByText(/Copied/).waitFor();
    assert.equal(await page.evaluate(() => navigator.clipboard.readText()), COMMAND);

    await page.keyboard.press('Escape');
    await pop.waitFor({ state: 'detached' });
    await chip.click();
    await page.locator('.status-bar').click({ position: { x: 20, y: 8 } });           // a click elsewhere closes it too
    await pop.waitFor({ state: 'detached' });

    // hidden until what is behind changes
    await chip.click();
    await pop.getByRole('button', { name: 'Hide until it changes' }).click();
    await page.locator('.status-fresh').waitFor({ state: 'detached' });
    await wake(page);
    await page.waitForTimeout(500);
    assert.equal(await page.locator('.status-fresh').count(), 0, 'the same answer does not bring it back');
    set({ ...stale, changed_count: 4, changed_files: ['kernel/geometry_kernel.py', 'studio/studio_server.py', 'x.py'] });
    await wake(page);
    await chip.waitFor();
  } finally { await browser.close(); }
});

test('only the interface was rebuilt: the chip says reload, and a click on it reloads the page', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { page } = await open(browser, { server_stale: false, changed_count: 0, changed_files: [], ui_bundle: 'assets/index-NEWER99.js', update_command: COMMAND });
    const chip = page.locator('.status-fresh-chip');
    await chip.waitFor();
    assert.equal((await chip.innerText()).trim(), 'New interface is available: reload');
    await page.evaluate(() => { window.__beforeReload = true; });
    await Promise.all([page.waitForEvent('load'), chip.click()]);
    assert.equal(await page.evaluate(() => window.__beforeReload), undefined, 'the page loaded again');
    assert.equal(await page.locator('.status-fresh-pop').count(), 0, 'no popover in between');
  } finally { await browser.close(); }
});

test('both at once: restart first, then reload', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { page } = await open(browser, { server_stale: true, changed_count: 1, changed_files: ['a.py'], ui_bundle: 'assets/index-NEWER99.js', update_command: COMMAND });
    await page.locator('.status-fresh-chip').click();
    const pop = page.locator('.status-fresh-pop');
    await pop.waitFor();
    assert.equal((await page.locator('.status-fresh-chip').innerText()).trim(), 'Newer code is available: restart');
    assert.match(await pop.innerText(), /reload this page after the restart/);
    await pop.getByRole('button', { name: 'Copy update command' }).waitFor();
    await pop.getByRole('button', { name: 'Reload this page' }).waitFor();
  } finally { await browser.close(); }
});

test('a checkout without the update script still says to restart', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { page } = await open(browser, { server_stale: true, changed_count: 1, changed_files: ['a.py'], ui_bundle: null, update_command: null });
    await page.locator('.status-fresh-chip').click();
    const pop = page.locator('.status-fresh-pop');
    await pop.waitFor();
    assert.equal(await pop.locator('code').count(), 0);
    assert.match(await pop.innerText(), /Stop the Studio and start it again/);
  } finally { await browser.close(); }
});

test('the server being away shows nothing and breaks nothing; it is asked again when the window wakes', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const errors = [];
    const { page, set, asked } = await open(browser, 'down');
    page.on('pageerror', error => errors.push(error.message));
    await wake(page);
    await page.waitForTimeout(500);
    assert.equal(await page.locator('.status-fresh').count(), 0);
    set({ server_stale: true, changed_count: 1, changed_files: ['a.py'], ui_bundle: null, update_command: null });
    const before = asked.length;
    await wake(page);
    await page.locator('.status-fresh-chip').waitFor();
    assert.ok(asked.length > before);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
});

test('the real server: this window is not behind itself', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1500, height: 950 } });
    const page = await context.newPage();
    await page.goto(base);
    await page.locator('.status-bar').waitFor();
    const answer = await page.evaluate(async () => (await fetch('/api/freshness')).json());
    assert.equal(typeof answer.server_stale, 'boolean');
    assert.deepEqual(Object.keys(answer).sort(), ['changed_count', 'changed_files', 'server_stale', 'ui_bundle', 'update_command']);
    assert.equal(answer.ui_bundle, await current(page), 'the page was loaded from the bundle the server now serves');
  } finally { await browser.close(); }
});

test('the page survives the answer turning from fresh to stale while it is open (the chip appears without the page going blank)', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const fresh = { server_stale: false, changed_count: 0, changed_files: [], ui_bundle: null, update_command: COMMAND };
    const stale = { server_stale: true, changed_count: 2, changed_files: ['a.py', 'b.py'], ui_bundle: null, update_command: COMMAND };
    const stub = await open(browser, fresh);
    const errors = [];
    stub.page.on('pageerror', error => errors.push(error.message));
    await stub.page.waitForTimeout(500);
    stub.set(stale);
    await wake(stub.page);
    await stub.page.locator('.status-fresh').waitFor();
    assert.equal(await stub.page.locator('.status-bar').count(), 1, 'the page is still there');
    assert.ok(await stub.page.locator('.topbar').count() >= 1, 'and so is the top bar');
    assert.deepEqual(errors, [], 'no React error (310: more hooks than before)');
    await stub.page.locator('.status-fresh-chip').click();   // and its own panel opens too
    await stub.page.locator('.status-fresh-pop').waitFor();
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
});
