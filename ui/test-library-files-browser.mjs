// The Library lists a project's pictures and text documents and opens them to look at.
// Run against a Studio whose library holds GasTurbine/GasTurbine.mt (its Docs and Pictures) and opens on any model:   STUDIO_URL=http://127.0.0.1:3100/ node test-library-files-browser.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const url = process.argv[2] || process.env.STUDIO_URL || 'http://127.0.0.1:3100/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PROJECT = 'User Library/GasTurbine';

test('pictures and text documents are listed, counted, and open to look at', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await (await browser.newContext({ viewport: { width: 1400, height: 900 } })).newPage();
    await page.goto(url);
    const tree = page.locator('.library-panel'), folder = path => tree.locator(`[data-folder-path="${path}"] .library-folder`), file = path => tree.locator(`[data-file-path="${PROJECT}/${path}"] button`);
    const list = await page.evaluate(() => fetch('/api/library').then(reply => reply.json()));
    const pictures = list.files.filter(row => row.path.startsWith(`User Library/GasTurbine/Pictures/`));
    assert.ok(pictures.length > 2);
    assert.ok(!list.entries.some(row => /\.(md|jpg|png)$/.test(row.source_path)), 'none of them is among the models');
    await page.waitForTimeout(1500);
    if (await page.locator('.library-panel.collapsed').count()) await page.locator('button[aria-label="Model Library"]').click();
    if (!await folder(PROJECT).count()) await tree.locator('.library-folder', { hasText: 'Projects' }).click();
    const group = tree.locator('.library-folder', { hasText: 'Samples' }).first();      // it is a finished sample since 2026-12-24
    if (!await folder(PROJECT).count()) await group.click();
    await folder(PROJECT).click(); await folder(`${PROJECT}/Pictures`).click();
    assert.equal(await folder(`${PROJECT}/Pictures`).locator('.project-count').textContent(), String(pictures.length));
    await file('Pictures/01-whole-machine.jpg').click();
    const view = page.locator('.library-file-view');
    await page.waitForFunction(() => document.querySelector('.library-file-picture img')?.naturalWidth > 0);
    assert.equal(await view.locator('.library-file-count').textContent(), `1 of ${pictures.length}`);
    await page.keyboard.press('ArrowRight'); assert.equal(await view.locator('h2').textContent(), '02-casing-fades-away');
    await page.keyboard.press('ArrowLeft'); await page.keyboard.press('ArrowLeft'); assert.equal(await view.locator('.library-file-count').textContent(), `${pictures.length} of ${pictures.length}`, 'round to the last');
    await page.keyboard.press('Escape'); await view.waitFor({ state: 'detached' });
    await file('README.md').click();
    await view.locator('.library-doc-picture').first().waitFor();
    await view.locator('.library-doc-link', { hasText: 'specification' }).click();
    await page.waitForFunction(() => document.querySelector('#library-file-title')?.textContent === 'Specification');
    await page.keyboard.press('Escape'); await view.waitFor({ state: 'detached' });
  } finally { await browser.close(); }
});
