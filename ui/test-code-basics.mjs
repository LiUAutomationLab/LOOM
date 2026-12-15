import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Run against a Studio that has User Library/Table/SimpleTable.mt:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-code-basics.mjs
// Saving is intercepted and aborted, so this never writes to the model file.
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Code view basics: change bars, problem counts, Ctrl+S, multi-cursor, palette keys', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
    const saves = [];
    await page.route('**/api/library/save', route => { saves.push(JSON.parse(route.request().postData() || '{}')); route.abort(); });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.lens-switch').getByRole('button', { name: 'Code', exact: true }).click();
    await page.locator('.cm-editor').waitFor();
    await page.waitForFunction(() => document.querySelectorAll('.cm-line').length > 40);
    await page.locator('.cm-mt-build-dot').first().waitFor({ timeout: 60000 });   // the build's results add lines above modules: let them land before measuring
    const mirror = page.locator('.source-mirror');
    // CodeMirror renders only the lines near the viewport, so pick lines by their text, not their position
    const byText = text => page.locator('.cm-line', { hasText: text }).first();
    const original = await mirror.inputValue();
    const bar = kind => page.locator(`.cm-diff-bar.cm-diff-${kind}`).count();
    const problems = () => page.locator('.source-problems').innerText().then(text => text.replace(/\s+/g, ' ').trim());

    // a saved file shows no change bars and no problems
    assert.equal(await bar('added') + await bar('modified') + await page.locator('.cm-diff-removed').count(), 0);
    assert.equal(await problems(), '0 0');

    // an edit paints a blue bar on its line; undo takes it away
    await byText('top.ax').click();
    await page.keyboard.press('End');
    await page.keyboard.type(' ');
    await page.waitForFunction(() => document.querySelectorAll('.cm-diff-bar.cm-diff-modified').length === 1);
    await page.keyboard.press('Control+z');
    await page.waitForFunction(() => document.querySelectorAll('.cm-diff-added, .cm-diff-modified, .cm-diff-removed').length === 0);

    // a new line is green, a deleted line leaves a red notch
    await page.keyboard.press('Enter');
    await page.keyboard.type('// note');
    await page.waitForFunction(() => document.querySelectorAll('.cm-diff-bar.cm-diff-added').length >= 1);
    for (let i = 0; i < 10; i++) await page.keyboard.press('Control+z');
    await page.waitForFunction(() => document.querySelectorAll('.cm-diff-added, .cm-diff-modified, .cm-diff-removed').length === 0);
    await byText('top.ax').click();
    await page.keyboard.press('Control+Shift+k');
    await page.waitForFunction(() => document.querySelectorAll('.cm-diff-removed').length === 1);
    for (let i = 0; i < 3; i++) await page.keyboard.press('Control+z');
    await page.waitForFunction(() => document.querySelectorAll('.cm-diff-added, .cm-diff-modified, .cm-diff-removed').length === 0);
    assert.equal(await mirror.inputValue(), original);

    // Ctrl+S saves what is on screen (the request is aborted here)
    await byText('top.ax').click();
    await page.keyboard.press('End');
    await page.keyboard.type(' ');
    await page.keyboard.press('Control+s');
    for (let waited = 0; !saves.length && waited < 100; waited++) await page.waitForTimeout(100);   // Ctrl+S waits for validation first
    assert.equal(saves.length, 1, 'Ctrl+S sent one save');
    assert.ok(saves[0].source.split('\n').find(line => line.includes('top.ax')).endsWith(' '), 'the save carries the edit');
    assert.equal(saves[0].source_path, 'User Library/Table/SimpleTable.mt');
    await page.keyboard.press('Control+z');

    // problems are counted, listed, and reachable from the status bar
    await byText('descriptor { version').click();
    await page.keyboard.press('End');
    await page.keyboard.type(' @@');
    await page.locator('.source-diagnostics').waitFor();
    assert.equal(await problems(), '1 0');
    await page.locator('.source-problems').click();
    await page.locator('.problems-panel').waitFor();   // the button opens the Problems tab of the dock (the editor's own lint strip is still Ctrl+Shift+M without it)
    assert.match(await page.locator('.problems-panel').innerText(), /Invalid MT section header/);
    for (let i = 0; i < 6; i++) await page.keyboard.press('Control+z');
    await page.waitForFunction(() => !document.querySelector('.source-diagnostics'));

    // Ctrl+D adds the next occurrence of the selected word as another cursor
    const point = await byText('PlanarQuadPlate top;').evaluate(el => {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let node;
      while ((node = walker.nextNode())) {
        const at = node.data.indexOf('Geometry');
        if (at >= 0) { const range = document.createRange(); range.setStart(node, at); range.setEnd(node, at + 8); const r = range.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; }
      }
      return null;
    });
    await page.mouse.dblclick(point.x, point.y);
    await page.keyboard.press('Control+d');
    await page.waitForFunction(() => document.querySelectorAll('.cm-selectionBackground').length >= 2);
    await page.keyboard.press('Escape');

    // the palette answers to the VS Code keys as well as Ctrl+K
    for (const keys of ['Control+Shift+p', 'Control+p', 'Control+k']) {
      await page.keyboard.press('Escape');
      await page.keyboard.press(keys);
      await page.getByRole('dialog', { name: 'Command palette' }).waitFor();
      await page.keyboard.press('Escape');
      await page.getByRole('dialog', { name: 'Command palette' }).waitFor({ state: 'detached' });
    }
    assert.equal(await mirror.inputValue(), original);
  } finally {
    await browser.close();
  }
});
