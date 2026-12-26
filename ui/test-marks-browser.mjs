// Marks on the 3D view in the real app: a circle, an arrow and a large circle over several parts; what the Chat's message and a /live build are sent. No model.
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { chatIsReady, openByName, startStudio } from './test-helpers.mjs';

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 950 } }), sent = {}, errors = [];
  page.setDefaultTimeout(90_000);
  page.on('pageerror', error => errors.push(error.message));
  const stopped = (name, status = 400) => route => { sent[name] = route.request().postDataJSON(); return route.fulfill({ status, json: { error: 'stopped by the test' } }); };
  await page.route('**/api/harness/live/start', stopped('live'));
  await page.route('**/api/chat/message/stream', stopped('chat'));
  await page.goto(studio.base);
  await openByName(page, 'TableAssembly');
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(chatIsReady);
  await page.waitForFunction(() => { let hit; window.dispatchEvent(new CustomEvent('mt-chat-view', { detail: { points: [], reply: value => { hit = value; } } })); return Boolean(hit); });
  // which body is under each point of the view, on a grid
  const under = await page.evaluate(() => {
    let out; const ask = points => { window.dispatchEvent(new CustomEvent('mt-chat-view', { detail: { points, reply: value => { out = value; } } })); return out; };
    const { rect } = ask([]), points = [];
    for (let y = rect.top + 90; y < rect.top + rect.height - 110; y += 6) for (let x = rect.left + 260; x < rect.left + rect.width - 20; x += 6) points.push([x, y]);
    return ask(points).hits.map((hit, i) => hit && { at: points[i], body: hit.body.split('.').pop(), up: hit.direction[2] }).filter(Boolean);
  });
  const middle = rows => rows.map(row => row.at)[Math.floor(rows.length / 2)];
  const top = under.filter(row => row.body === 'top' && row.up > 0.9), cup = under.filter(row => row.body === 'cup');
  assert.ok(top.length > 50 && cup.length > 3, `${top.length} places on the top and ${cup.length} on the cup`);
  // a place on the top with nothing else near it
  const free = top.map(row => row.at).find(([x, y]) => [-24, -12, 0, 12, 24].every(dx => [-12, 0, 12].every(dy => top.some(row => Math.abs(row.at[0] - x - dx) < 4 && Math.abs(row.at[1] - y - dy) < 4))));
  const pen = page.getByRole('button', { name: 'Mark a place in 3D' }), chips = page.getByTestId('chat-mark'), sheet = page.getByTestId('mark-overlay');
  const stroke = async points => { await page.mouse.move(...points[0]); await page.mouse.down(); for (const point of points.slice(1)) await page.mouse.move(...point); await page.mouse.up(); };
  const circle = ([x, y], rx, ry = rx) => Array.from({ length: 31 }, (_, i) => [x + rx * Math.cos(i * Math.PI / 15), y + ry * Math.sin(i * Math.PI / 15)]);

  await pen.click(); await sheet.waitFor();
  await stroke(circle(free, 20, 9));
  await chips.filter({ hasText: /\.top/ }).waitFor();
  assert.match(await chips.first().innerText(), /1\. Circle · \w+\.top\s+Change only topOnLegs/);
  assert.equal(await sheet.count(), 0);                       // one mark, and the view turns again

  await pen.click(); await page.getByRole('button', { name: 'Arrow' }).click();
  await stroke([[middle(cup)[0] + 80, middle(cup)[1] - 60], [middle(cup)[0] + 40, middle(cup)[1] - 30], middle(cup)]);
  await chips.filter({ hasText: 'Arrow' }).waitFor();
  assert.match(await chips.nth(1).innerText(), /2\. Arrow · cup/);
  await chips.nth(1).getByRole('button', { name: /Change only/ }).click();   // the cup is pointed at, but does not limit the change
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });

  const box = page.getByRole('textbox', { name: 'Chat message' });
  await box.fill('move the cup to the left of this'); await box.press('Enter');
  await page.waitForFunction(() => /stopped by the test/.test(document.querySelector('.mt-chat')?.innerText || ''));
  const [first, second] = sent.chat.marks;
  assert.deepEqual([first.shape, first.face.split('.')[1], first.part, first.only, second.shape, second.part, second.only], ['circle', 'top', 'topOnLegs', true, 'arrow', 'cupOnTop', false]);
  assert.ok(first.across_mm > 5 && first.edges.length === 2 && Math.abs(first.centre_mm[2] - 760) < 0.5, JSON.stringify(first));
  assert.equal(sent.chat.view.workspace, 'design');
  assert.equal(sent.chat.view.camera.right.length, 3);
  assert.equal(await chips.count(), 2);                       // it was not sent: the marks come back with the words

  for (let left = 2; left; left -= 1) await page.getByRole('button', { name: 'Remove this mark' }).first().click();
  await pen.click(); await stroke(circle(middle(cup), 45));
  await chips.getByRole('button', { name: 'cupOnTop' }).waitFor();
  assert.match(await chips.innerText(), /Which part\?/);
  delete sent.chat; await box.fill('make this taller'); await box.press('Enter');
  await page.waitForFunction(() => /covers more than one part/.test(document.querySelector('.mt-chat')?.innerText || ''));
  assert.equal(sent.chat, undefined);                         // the person says which part, the model is not asked
  await chips.getByRole('button', { name: 'cupOnTop' }).click();
  await chips.getByRole('button', { name: 'Change only cupOnTop' }).waitFor();
  await box.fill('/live make this taller'); await box.press('Escape'); await box.press('Enter');
  for (let i = 0; i < 100 && !sent.live; i += 1) await page.waitForTimeout(300);
  assert.deepEqual(sent.live.looking.marks.map(row => [row.part, row.only]), [['cupOnTop', true]]);
  assert.equal(await chips.count(), 1);                       // the build did not start: the mark stays

  await pen.click(); await sheet.waitFor(); await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'detached' });
  assert.deepEqual(errors, []);
  console.log('marks in the browser: ok');
} finally { await browser.close(); await studio.stop(); }
