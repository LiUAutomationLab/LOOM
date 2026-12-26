// A Parameters change (crankLen: it stays inside the bike's bounds, so the view is not fitted again) of the retired Bicycle in a real browser, with the edit replies leaving out what the browser holds (studio_delta): the 3D view
// and the Parameters row follow each change, no reply is asked for again whole (a DeltaMiss), and going back to the first value draws the
// very picture the model was opened with. Starts its own throwaway Studio (needs ui/dist built). Run: cd ui && node test-edit-delta-live.mjs
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const studio = process.env.STUDIO_URL ? { base: process.env.STUDIO_URL, stop() {} } : await startStudio();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errors = [], replies = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('response', async response => {
    const url = response.url();
    if (/\/api\/library\/workspace\?/.test(url)) {     // an open: built, or the saved reply (its Server-Timing names the naming step)
      const timing = response.headers()['server-timing'] || '';
      replies.push({ route: /\bname\b/.test(timing) ? 'open (saved)' : 'open (built)', delta: true, bytes: Number(response.headers()['x-mt-length']) || 0 });
      return;
    }
    if (!/\/api\/library\/(edit|configuration|evaluate)$/.test(url)) return;
    const delta = response.request().headers()['x-mt-delta'];
    const body = await response.body().catch(() => Buffer.alloc(0));
    replies.push({ route: url.split('/library/')[1], delta: Boolean(delta), bytes: body.length });
    if (process.env.SHOTS) (await import('node:fs')).writeFileSync(`${process.env.SHOTS}/reply-${replies.length}.json`, body);
  });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Bicycle/Bicycle.mt');
  const input = page.getByRole('spinbutton', { name: /^Parameter crankLen$/ });
  await input.waitFor({ timeout: 180000 });
  const viewport = page.locator('.three-viewport');
  await viewport.waitFor({ timeout: 180000 });
  // opened again in a new page: the saved reply (workspace_cache), whose records the server reads behind it (studio_delta.warm), so the
  // first edit after it sends moved solids as moved too
  for (let attempt = 0; attempt < 6; attempt += 1) {     // the reply is saved after it is sent: until then an open builds it again
    await page.locator('.three-stats .spin').waitFor({ state: 'detached', timeout: 180000 }).catch(() => {});
    await page.waitForTimeout(2000);
    await page.reload();
    await openModel(page, 'User Library/Bicycle/Bicycle.mt');
    await input.waitFor({ timeout: 180000 });
    await viewport.waitFor({ timeout: 180000 });
    if (replies.filter(reply => reply.route.startsWith('open')).at(-1)?.route === 'open (saved)') break;
  }
  const settled = async () => {
    await page.locator('.three-stats .spin').waitFor({ state: 'detached', timeout: 180000 }).catch(() => {});
    await page.waitForTimeout(1500);
  };
  const shots = process.env.SHOTS;     // a folder to keep each picture in, to look at
  let shot = 0;
  // the drawing alone: the panels and the history strip over it say what was rebuilt last, which differs from one edit to the next
  await page.addStyleTag({ content: 'body.mt-canvas-only * { visibility: hidden !important; } body.mt-canvas-only .three-viewport canvas { visibility: visible !important; }' });
  const picture = async () => {
    await page.evaluate(() => document.body.classList.add('mt-canvas-only'));
    const image = await page.screenshot({ clip: await viewport.boundingBox() });
    await page.evaluate(() => document.body.classList.remove('mt-canvas-only'));
    if (shots) (await import('node:fs')).writeFileSync(`${shots}/shot-${shot++}.png`, image);
    return createHash('sha256').update(image).digest('hex');
  };
  await settled();
  const stats = async () => page.locator('.three-stats').innerText().catch(() => '');
  const opened = await picture(), openedStats = await stats();
  const change = async value => {
    const [reply] = await Promise.all([
      page.waitForResponse(response => /\/api\/library\/(configuration|edit)$/.test(response.url()), { timeout: 180000 }),
      input.fill(value).then(() => input.press('Enter')),
    ]);
    assert.equal(reply.status(), 200);
    let now = opened;
    for (let attempt = 0; attempt < 60; attempt += 1) { await settled(); now = await picture(); if (now !== last) break; }
    return now;
  };
  let last = opened;
  const shorter = await change('165'); assert.notEqual(shorter, last, 'a shorter crank redraws the bicycle'); last = shorter;
  assert.match(await input.inputValue(), /^165/);
  const shortest = await change('150'); assert.notEqual(shortest, last, 'and again'); last = shortest;
  const back = await change('172.5');
  assert.equal(await input.inputValue().then(value => value.replace(/\.0+$/, '')), '172.5');
  assert.equal(back, opened, 'back at the first value, the very picture the model was opened with');
  assert.equal(await stats(), openedStats, 'the same solids, points and triangles counted');
  const asked = replies.filter(reply => reply.route !== 'evaluate' && !reply.route.startsWith('open'));
  assert.ok(replies.some(reply => reply.route === 'open (saved)'), 'the second open is the saved reply');
  console.log(replies.map(reply => `${reply.route}${reply.delta ? '' : ' (whole)'} ${(reply.bytes / 1e6).toFixed(2)} MB`).join('\n'));
  assert.ok(asked.length >= 3 && asked.every(reply => reply.delta), 'every edit reply named what the browser holds; none asked for again whole');
  assert.ok(asked.every(reply => reply.bytes < 8e6), 'no edit reply carries the whole model');
  assert.deepEqual(errors, []);
  console.log('edit delta live: ok');
} finally {
  await browser.close();
  studio.stop();
}
