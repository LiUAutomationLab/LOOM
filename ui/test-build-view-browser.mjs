// All or Latest on the build card, in the real app: Latest keeps the card's height while steps come, and the choice is kept. The build is played by the test: no model.
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { chatIsReady, openByName, startStudio } from './test-helpers.mjs';

const long = 'The top is 40 mm thick and rests on four legs, so a thicker top must grow upwards and the cup and the box have to follow it. '.repeat(3);
const row = i => i % 4 === 0 ? [{ i, kind: 'thinking', text: long }] : i % 4 === 1 ? [{ i, kind: 'note', text: `**Step ${i}.** ${long}\n\n- one\n- two` }]
  : [{ i, kind: 'tool', tool: 'draft_apply', label: `Edit ${i}`, look: 'build', args: { name: `part${i}` }, state: 'running' }, { i, kind: 'done', state: i % 7 ? 'ok' : 'failed', result: i % 7 ? 'fine' : long, seconds: 3 }];
const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 950 } }), errors = [];
  page.setDefaultTimeout(60_000);
  page.on('pageerror', error => errors.push(error.message));
  const extra = [];      // the calls that run while the working icon is looked at
  let allowed = 2;      // how many rows the played build has made
  await page.route('**/api/harness/live/start', route => route.fulfill({ json: { id: 'played' } }));
  await page.route('**/api/harness/runs/cancel', route => route.fulfill({ json: {} }));
  await page.route('**/api/harness/live/status', route => {
    const after = route.request().postDataJSON().events_after || 0, events = Array.from({ length: allowed }, (_, i) => row(i)).flat().concat(extra);
    return route.fulfill({ json: { id: 'played', status: 'running', done: false, message: 'Thinking', steps: [], events: events.slice(after), events_next: events.length, usage: {}, model: 'test' } });
  });
  await page.goto(studio.base);
  await openByName(page, 'TableAssembly');
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(chatIsReady);
  const box = page.getByRole('textbox', { name: 'Chat message' });
  await box.fill('/live make the top thicker'); await box.press('Escape'); await box.press('Enter');
  const card = page.locator('.chat-live-build'), rows = card.locator('.mtc-timeline > li'), latest = card.getByRole('button', { name: 'Latest', exact: true }), all = card.getByRole('button', { name: 'All', exact: true });
  const upTo = async (count, shown) => { allowed = count; await page.waitForFunction(([selector, want]) => document.querySelectorAll(selector).length === want, ['.chat-live-build .mtc-timeline > li', shown]); };
  await upTo(6, 6);
  assert.equal(await all.getAttribute('aria-pressed'), 'true');      // as it was, until the person chooses
  await latest.click();
  assert.equal(await rows.count(), 3);
  const earlier = card.locator('.chat-live-earlier'), heights = new Set();
  for (const count of [7, 8, 9, 10, 11, 12, 13]) {
    allowed = count;
    await page.waitForFunction(want => document.querySelector('.chat-live-earlier')?.textContent.trim() === `${want} earlier steps`, count - 3);
    for (let i = 0; i < 4; i += 1) { heights.add(Math.round(await card.evaluate(node => node.getBoundingClientRect().height))); await page.waitForTimeout(90); }
  }
  assert.equal(heights.size, 1, `the card changed height while steps came: ${[...heights]}`);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT.replace('.png', '-latest.png') });
  assert.equal(await page.evaluate(() => localStorage.getItem('mt-chat.build-view')), 'latest');
  await earlier.click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-live-build .mtc-timeline > li').length === 13);
  await page.waitForTimeout(500);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT.replace('.png', '-all.png') });
  assert.equal(await all.getAttribute('aria-pressed'), 'true');
  // the working icon beside the status line: a round moving sign for each kind of work, with no frame or padding (a chip's class squashed it, 2026-12-24)
  const signs = {};
  for (const [kind, look] of [['think', ''], ['look', 'look'], ['build', 'build'], ['tool', 'read']]) {
    if (look) extra.push({ i: 500 + extra.length, kind: 'tool', tool: 'x', label: kind, look, args: {}, state: 'running' });
    const sign = card.locator(`.is-status .mtc-mark-${kind}`);
    await sign.waitFor();
    signs[kind] = await sign.evaluate(async node => {
      const style = getComputedStyle(node), where = () => [...node.querySelectorAll('circle')].map(dot => { const box = dot.getBoundingClientRect(); return `${box.x.toFixed(1)},${box.y.toFixed(1)}`; }).join(' ');
      const first = where(); await new Promise(done => setTimeout(done, 350));
      return { size: [node.clientWidth || node.getBoundingClientRect().width, node.getBoundingClientRect().height], border: style.borderTopWidth, padding: style.paddingLeft, moves: where() !== first };
    });
    if (process.env.SHOT) await card.locator('.is-status').screenshot({ path: process.env.SHOT.replace('.png', `-${kind}.png`) });
    if (look) extra.push({ i: 500 + extra.length - 1, kind: 'done', state: 'ok', result: 'fine', seconds: 1 });
  }
  for (const [kind, sign] of Object.entries(signs)) assert.deepEqual(sign, { size: [14, 14], border: '0px', padding: '0px', moves: true }, kind);
  await card.getByRole('button', { name: 'Stop the build' }).click();
  await latest.waitFor({ state: 'detached' });      // a finished build has no switch
  assert.deepEqual(errors, []);
  console.log('the build view in the browser: ok');
} finally { await browser.close(); await studio.stop(); }
