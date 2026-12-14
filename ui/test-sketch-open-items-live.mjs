// The sketch open items of 2026-11-25 in the browser with real mouse events (headless Chrome): Break leaves a fully defined sketch fully
// defined but for the break point, Rotate with Keep constraints keeps the turned shape where it was turned, and Trim cuts a line where it
// crosses a spline. Needs ui/dist built (cd ui && npx vite build). Run: cd ui && node --test --test-concurrency=1 test-sketch-open-items-live.mjs
// (in a worktree: PYTHON_PATH=<main checkout>/.venv/Scripts/python.exe).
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

async function fresh() {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(studio.base);
  await openModel(page, 'User Library/Repro/Repro.mt');
  await page.locator('.browser-tree').getByText('sketch2').waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: /^New sketch/ }).first().click();
  await page.getByRole('button', { name: /XY/ }).first().click();
  await page.locator('.sketch-editor').waitFor();
  await page.waitForTimeout(1500);
  const settle = () => page.waitForTimeout(700);
  return {
    page, settle,
    edges: () => page.locator('.sketch-editor path.sk-edge').count(),
    status: () => page.locator('.sketch-editor').innerText(),
    line: async (x0, y0, x1, y1) => { await page.keyboard.press('l'); await page.mouse.click(x0, y0); await page.waitForTimeout(120); await page.mouse.click(x1, y1); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(150); },
    ribbon: async label => {      // the ribbon button when it shows, else from its group's overflow menu (Break and Rotate sit in Modify's at this width)
      const button = page.getByRole('button', { name: label, exact: true }).first();
      if (await button.isVisible().catch(() => false)) { await button.click(); await page.waitForTimeout(250); return; }
      for (const more of await page.locator('.ribbon-more').filter({ hasText: 'Modify' }).all()) {
        await more.click(); await page.waitForTimeout(200);
        const item = page.locator('.ribbon-more-menu').getByRole('menuitem', { name: label, exact: true }).or(page.locator('.ribbon-more-menu').getByRole('button', { name: label, exact: true })).first();
        if (await item.isVisible().catch(() => false)) { await item.click(); await page.waitForTimeout(250); return; }
        await more.click(); await page.waitForTimeout(100);      // closed by a second click: Esc would also drop the sketch selection
      }
      throw new Error(`no ${label} button in the ribbon`);
    },
  };
}
const shot = page => page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/fail-open-items-${Date.now()}.png` }).catch(() => {});

test('Break a side of a fully defined rectangle: one degree free (the break point), nothing over-defined', async () => {
  const { page, settle, status, edges, ribbon } = await fresh();
  try {
    await page.keyboard.press('r'); await page.mouse.click(600, 600); await page.waitForTimeout(150); await page.mouse.click(800, 450); await page.waitForTimeout(300);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    await ribbon('Fully define'); await settle();
    const accept = page.getByRole('button', { name: /^Accept/ });
    if (await accept.count()) { await accept.first().click(); await settle(); }
    assert.match(await status(), /Fully defined/, 'the rectangle starts fully defined');
    await ribbon('Break'); await page.mouse.click(660, 600); await settle(); await page.keyboard.press('Escape'); await settle();
    assert.equal(await edges(), 5, 'the bottom side is two lines now');
    const text = await status();
    assert.doesNotMatch(text, /Over-defined|Over-constrained|Relations conflict/);
    assert.match(text, /1 degree free/);
  } catch (error) { await shot(page); throw error; } finally { await page.close(); }
});

test('Rotate a fully defined rectangle 30 degrees with Keep constraints: it stays turned and fully defined', async () => {
  const { page, settle, status, ribbon } = await fresh();
  try {
    await page.keyboard.press('r'); await page.mouse.click(600, 600); await page.waitForTimeout(150); await page.mouse.click(800, 450); await page.waitForTimeout(300);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    await ribbon('Fully define'); await settle();
    const accept = page.getByRole('button', { name: /^Accept/ });
    if (await accept.count()) { await accept.first().click(); await settle(); }
    const before = await page.locator('.sketch-editor path.sk-edge').first().getAttribute('d');
    await page.keyboard.press('Control+a'); await page.waitForTimeout(250);
    await ribbon('Rotate'); await page.mouse.click(600, 600); await page.waitForTimeout(400);
    const angle = page.getByLabel(/Angle \(deg/).first();
    await angle.waitFor({ timeout: 4000 });
    await angle.fill('30'); await angle.press('Enter'); await settle(); await settle();
    const text = await status();
    assert.match(text, /Fully defined/, 'still fully defined');
    const now = await page.locator('.sketch-editor path.sk-edge').first().getAttribute('d');
    assert.notEqual(now, before, 'and not pulled back to where it was');
  } catch (error) { await shot(page); throw error; } finally { await page.close(); }
});

test('Trim a line where it crosses a spline: the clicked end goes, the rest stays (it used to vanish)', async () => {
  const { page, settle, edges, status } = await fresh();
  try {
    await page.keyboard.press('s');
    for (const [x, y] of [[500, 550], [600, 450], [700, 520], [800, 430]]) { await page.mouse.click(x, y); await page.waitForTimeout(150); }
    await page.keyboard.press('Enter'); await page.waitForTimeout(200); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    const before = await edges();
    const { line } = { line: async () => { await page.keyboard.press('l'); await page.mouse.click(650, 650); await page.waitForTimeout(120); await page.mouse.click(650, 330); await page.waitForTimeout(250); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(150); } };
    await line(); await settle();
    assert.equal(await edges(), before + 1);
    await page.keyboard.press('u'); await page.mouse.click(650, 360); await settle(); await page.keyboard.press('Escape'); await settle();
    assert.equal(await edges(), before + 1, 'the line is still there, cut back to the spline');
    assert.doesNotMatch(await status(), /Over-constrained|Relations conflict/);
  } catch (error) { await shot(page); throw error; } finally { await page.close(); }
});

test('A small rectangle shows one chip for its rule marks; a click lists them, a row selects one, Delete removes it; a big one keeps its marks', async () => {
  const { page, settle } = await fresh();
  try {
    await page.keyboard.press('r'); await page.mouse.click(600, 600); await page.waitForTimeout(150); await page.mouse.click(680, 560); await page.waitForTimeout(300);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    const chip = page.locator('.sketch-editor .sk-glyph.chip');
    await chip.first().waitFor({ timeout: 5000 });
    assert.equal(await chip.count(), 1, 'one chip for the small rectangle');
    assert.equal((await chip.locator('text').textContent()).trim(), 'H2 V2');
    assert.equal(await page.locator('.sketch-editor .sk-glyph:not(.chip)').count(), 0, 'and no single marks on it');
    await chip.click(); await settle();
    const rows = page.locator('.sk-chip-list button');
    assert.equal(await rows.count(), 4);
    await rows.first().click(); await settle();
    await page.keyboard.press('Delete'); await settle();
    assert.match((await chip.locator('text').textContent()).trim(), /^(H V2|V2 H)$/, 'one horizontal rule gone');
    await page.keyboard.press('Escape'); await settle();
    assert.equal(await page.locator('.sk-chip-list').count(), 0, 'Esc closes the list');
    await page.keyboard.press('r'); await page.mouse.click(800, 700); await page.waitForTimeout(150); await page.mouse.click(1050, 500); await page.waitForTimeout(300);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    assert.equal(await chip.count(), 1, 'the big rectangle gets no chip');
    assert.ok(await page.locator('.sketch-editor .sk-glyph:not(.chip)').count() >= 4, 'its marks show one by one');
  } catch (error) { await shot(page); throw error; } finally { await page.close(); }
});

test('Fully define puts its values outside the outline: across values above, up values to the right', async () => {
  const { page, settle, status, ribbon } = await fresh();
  try {
    await page.keyboard.press('r'); await page.mouse.click(600, 650); await page.waitForTimeout(150); await page.mouse.click(850, 450); await page.waitForTimeout(300);
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    await ribbon('Fully define'); await settle();
    const accept = page.getByRole('button', { name: /^Accept/ });
    if (await accept.count()) { await accept.first().click(); await settle(); }
    assert.match(await status(), /Fully defined/);
    const labels = await page.locator('.sketch-editor .sk-dim > g[transform]').evaluateAll(rows => rows.map(row => { const r = row.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, row.textContent]; }));
    assert.ok(labels.length >= 4, String(labels.length));
    for (const [l, t, r, b, text] of labels) assert.ok(b < 452 || l > 848, `${text} sits on the rectangle (${l}, ${t}, ${r}, ${b})`);
    assert.ok(labels.some(([, , , b]) => b < 452) && labels.some(([l]) => l > 848), 'some above, some to the right');
  } catch (error) { await shot(page); throw error; } finally { await page.close(); }
});

test('A profile closed by a spline: lines trimmed back to it and it trimmed to them, Finish, save, reopen: closed and not over-defined', async () => {
  const { page, settle, edges, status } = await fresh();
  try {
    await page.keyboard.press('s');
    for (const [x, y] of [[500, 550], [600, 450], [700, 520], [800, 430]]) { await page.mouse.click(x, y); await page.waitForTimeout(150); }
    await page.keyboard.press('Enter'); await page.waitForTimeout(200); await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    await page.keyboard.press('l');      // a U of three lines whose arms cross the spline
    for (const [x, y] of [[550, 330], [550, 650], [750, 650], [750, 330]]) { await page.mouse.click(x, y); await page.waitForTimeout(200); }
    await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await settle();
    await page.keyboard.press('u');
    for (const [x, y] of [[550, 390], [750, 390]]) { await page.mouse.click(x, y); await settle(); }      // the arms' tops go
    for (const [x, y] of [[512, 538], [788, 441]]) { await page.mouse.click(x, y); await settle(); }      // the spline's ends outside the arms go
    await page.keyboard.press('Escape'); await settle();
    assert.equal(await edges(), 4, 'three lines and one spline');
    let text = await status();
    assert.doesNotMatch(text, /Open profile|open path|loose end|Over-defined|Over-constrained|Relations conflict/i, text.slice(0, 400));
    await page.getByRole('button', { name: /^Finish/ }).last().click();
    await page.locator('.sketch-editor').waitFor({ state: 'hidden', timeout: 20000 }); await page.waitForTimeout(1500);
    await page.keyboard.press('Control+s'); await page.waitForTimeout(2500);
    await page.locator('.browser-tree').getByText('sketch3').dblclick(); await page.locator('.sketch-editor').waitFor({ timeout: 20000 }); await page.waitForTimeout(2000);
    assert.equal(await edges(), 4, 'the same four shapes come back');
    text = await status();
    assert.doesNotMatch(text, /Open profile|open path|loose end|Over-defined|Over-constrained|Relations conflict/i, text.slice(0, 400));
  } catch (error) { await shot(page); throw error; } finally { await page.close(); }
});
