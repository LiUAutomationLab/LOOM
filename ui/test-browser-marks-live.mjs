// Favorites, Tags, Attachments (the binder) and Find / Go To in the Browser tree, in a real Studio (docs/sketching/SOLIDWORKS_HELP_PAGES_2026-11-21.md, third round).
// Needs ui/dist built (cd ui && npx vite build). Run: cd ui && node --test --test-concurrency=1 test-browser-marks-live.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

test('favourites, tags, binder and find work in the tree and are kept in the file', async () => {
  const studio = await startStudio();
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
    await page.goto(studio.base);
    await openModel(page, 'User Library/Repro/Repro.mt');
    const tree = page.locator('.browser-tree');
    await tree.locator('[data-module]').first().waitFor({ timeout: 60000 });
    const names = await tree.locator('[data-module]').evaluateAll(rows => rows.map(row => row.dataset.module));
    assert.ok(names.length >= 3, `the model has features: ${names}`);
    const [first, second] = names;
    const row = name => tree.locator(`[data-module="${name}"]`);
    const menuItem = async (name, label) => { await row(name).click({ button: 'right' }); await page.getByRole('menuitem', { name: label }).first().click(); };

    // 1. Favorites
    assert.equal(await tree.locator('[data-favourite]').count(), 0);
    await menuItem(second, 'Add to Favorites');
    await tree.getByRole('button', { name: /^Favorites/ }).waitFor();
    await tree.getByRole('button', { name: /^Favorites/ }).click();
    await tree.locator(`[data-favourite="${second}"]`).waitFor();
    await row(second).locator('.browser-star').waitFor();
    await row(first).click();
    await tree.locator(`[data-favourite="${second}"]`).click();
    await page.waitForTimeout(300);
    assert.match(await row(second).getAttribute('class'), /browser-selected/, 'a click on the favourite selects the row');

    // 2. Tags
    await menuItem(first, 'Tag…');
    await page.getByLabel('Name', { exact: true }).fill('draft check');
    await page.getByRole('button', { name: 'Save tags' }).click();
    await row(first).locator('.browser-tags').waitFor();
    assert.match(await row(first).locator('.browser-tags').innerText(), /#draft #check/);
    await tree.getByRole('button', { name: 'Search the tree' }).click();
    await page.getByLabel('Search the Browser').fill('tag:draft');
    await page.waitForTimeout(300);
    assert.deepEqual(await tree.locator('[data-module]').evaluateAll(rows => rows.map(r => r.dataset.module)), [first], 'the filter shows only the tagged feature');
    await page.getByLabel('Search the Browser').fill('');
    await tree.getByRole('button', { name: 'Search the tree' }).click();

    // 3. Attachments (the binder: links and file paths; notes are Knowledge objects now)
    await tree.getByRole('button', { name: /^Attachments/ }).click();
    await tree.getByRole('button', { name: 'Add link or file' }).click();
    assert.equal(await page.getByLabel('Binder entry kind').locator('option[value="note"]').count(), 0, 'notes are not added to the binder any more');
    await page.getByLabel('Binder title').fill('Spec');
    await page.getByLabel('Binder target').fill('ftp://nope');
    await page.getByRole('button', { name: 'Add to the binder' }).click();
    assert.match(await tree.locator('.browser-binder-error').innerText(), /http/);
    await page.getByLabel('Binder target').fill('https://example.com/spec');
    await page.getByRole('button', { name: 'Add to the binder' }).click();
    await tree.locator('[data-binder="link"] a').waitFor();

    // 4. Find and Go To
    // (a click on an already selected row 0.6 to 1.8 s after the last one starts a rename, as in SolidWorks: select another row first)
    await row(second).click();
    await row(first).click();
    await page.keyboard.press('Control+f');
    const finder = page.getByLabel('Find in the tree');
    await finder.waitFor();
    const word = first.slice(0, 3);
    const hits = names.filter(name => name.toLowerCase().includes(word.toLowerCase()));
    await finder.fill(word);
    await page.waitForTimeout(300);
    assert.match(await tree.locator('.browser-find small').innerText(), new RegExp(`1 of ${hits.length}`));
    if (hits.length > 1) {
      await finder.press('Enter'); await page.waitForTimeout(300);
      assert.match(await row(hits[1]).getAttribute('class'), /browser-selected/, 'Enter steps to the next match');
      await finder.press('Shift+Enter'); await page.waitForTimeout(300);
      assert.match(await row(hits[0]).getAttribute('class'), /browser-selected/, 'Shift+Enter steps back');
    }
    await page.keyboard.press('Control+g');
    const goto = page.getByLabel('Go to a feature');
    await goto.fill(names.at(-1)); await goto.press('Enter'); await page.waitForTimeout(300);
    assert.match(await row(names.at(-1)).getAttribute('class'), /browser-selected/, 'Go To jumps to the feature by name');
    await page.keyboard.press('Escape');

    // 5. kept in the file: save, read the file, reload
    await page.keyboard.press('Control+s');
    const file = path.join(studio.library, 'User Library', 'Repro', 'Repro.mt');
    let text = '';
    for (let attempt = 0; attempt < 40 && !/binder/.test(text); attempt += 1) { text = fs.readFileSync(file, 'utf8'); await page.waitForTimeout(250); }
    assert.match(text, new RegExp(`favourites[^;]*module:${second}`));
    assert.match(text, new RegExp(`tags[^;]*${first} \\| draft check`));
    assert.match(text, /binder[^;]*link \| Spec/);
    await page.reload();
    await openModel(page, 'User Library/Repro/Repro.mt');
    await tree.getByRole('button', { name: /^Favorites/ }).waitFor({ timeout: 60000 });
    await tree.getByRole('button', { name: /^Favorites/ }).click();
    await tree.locator(`[data-favourite="${second}"]`).waitFor();
    await tree.getByRole('button', { name: /^Attachments/ }).click();
    await tree.locator('[data-binder="link"] a').waitFor();
    await row(first).locator('.browser-tags').waitFor();
  } finally {
    await browser.close();
    await studio.stop();
  }
});
