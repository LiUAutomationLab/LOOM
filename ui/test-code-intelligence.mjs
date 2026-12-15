import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Run against a Studio that has User Library/Table/SimpleTable.mt:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-code-intelligence.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Code view intelligence: breadcrumb, hover, go to definition, highlight, completion, live warnings, rename, symbols, format', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.lens-switch').getByRole('button', { name: 'Code', exact: true }).click();
    await page.locator('.cm-editor').waitFor();
    const mirror = page.getByRole('textbox', { name: 'Current model MT source' });
    const original = await mirror.inputValue();
    const lineOf = needle => original.split('\n').findIndex(line => line.includes(needle));
    const line = n => page.locator('.cm-line').nth(n);
    // the screen position of a word inside a line, so clicks and hovers land on the word and not the line
    const wordPoint = (lineIndex, word, nth = 0) => page.locator('.cm-line').nth(lineIndex).evaluate((el, [target, which]) => {
      // a line under the pinned block headers (sticky scroll) is scrolled to the middle first, as a person would
      const scroller = el.closest('.cm-scroller'), box = scroller.getBoundingClientRect(), at = el.getBoundingClientRect();
      if (at.top < box.top + 120 || at.bottom > box.bottom - 20) scroller.scrollTop += at.top - box.top - box.height / 2;
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let count = 0, node;
      while ((node = walker.nextNode())) {
        let at = -1;
        while ((at = node.data.indexOf(target, at + 1)) >= 0) {
          const before = node.data[at - 1], after = node.data[at + target.length];
          if (/\w/.test(before || ' ') || /\w/.test(after || ' ')) continue;
          if (count++ === which) { const range = document.createRange(); range.setStart(node, at); range.setEnd(node, at + target.length); const r = range.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; }
        }
      }
      return null;
    }, [word, nth]);
    const clickWord = async (lineIndex, word, nth = 0) => { const point = await wordPoint(lineIndex, word, nth); assert.ok(point, `${word} on line ${lineIndex}`); await page.mouse.click(point.x, point.y); };
    const hoverWord = async (lineIndex, word, nth = 0) => { const point = await wordPoint(lineIndex, word, nth); assert.ok(point, word); await page.mouse.move(point.x, point.y); };

    // wait for the class catalog to load: the hover on a module class needs it
    await page.waitForFunction(() => document.querySelectorAll('.cm-line').length > 20);
    await page.locator('.cm-mt-build-dot').first().waitFor({ timeout: 60000 });   // the build's results add lines above modules: let them land before measuring

    // breadcrumb follows the caret
    const useLine = lineOf('top.ax');
    await line(useLine).click();
    await page.locator('.cm-scroller').evaluate(element => { element.scrollLeft = 0; });   // Playwright scrolls a line wider than the pane sideways to click its middle
    assert.deepEqual(await page.locator('.source-breadcrumb > button').allInnerTexts(), ['SimpleTable', 'steps', 'top']);

    // the same name lights up everywhere it is used
    await clickWord(lineOf('module Geometry.Solids.PlanarQuadPlate top;'), 'top');
    assert.ok(await page.locator('.cm-mt-occurrence').count() >= 4);

    // hover shows what a name is
    await hoverWord(useLine, 'top');
    await page.locator('.cm-mt-hover').waitFor();
    assert.match(await page.locator('.cm-mt-hover').innerText(), /top: Geometry\.Solids\.PlanarQuadPlate/);

    // Ctrl+click on a use jumps to the declaration
    await page.keyboard.down('Control');
    await clickWord(useLine, 'top');
    await page.keyboard.up('Control');
    await page.waitForFunction(() => document.querySelector('.cm-activeLine')?.textContent.includes('module Geometry.Solids.PlanarQuadPlate top;'));

    // Ctrl+click on a module class opens the file that defines it, in another tab. It needs the class catalog, which
    // loads after the text: wait until hovering the class shows its description
    await page.waitForFunction(() => document.querySelectorAll('.cm-line').length > 20);
    for (let tries = 0; tries < 30 && !(await page.locator('.cm-tooltip', { hasText: 'Solid plate on four' }).count()); tries++) {
      await page.mouse.move(5, 5);
      await hoverWord(lineOf('module Geometry.Solids.PlanarQuadPlate top;'), 'PlanarQuadPlate');
      await page.waitForTimeout(500);
    }
    await page.keyboard.down('Control');
    await clickWord(lineOf('module Geometry.Solids.PlanarQuadPlate top;'), 'PlanarQuadPlate');
    await page.keyboard.up('Control');
    await page.waitForFunction(() => document.querySelectorAll('.doc-tab').length === 2);
    await page.waitForFunction(() => /^MT PlanarQuadPlate/.test(document.querySelector('.doc-pane:not([hidden]) .source-mirror')?.value || ''));
    // new tabs open at the left: go back to Table's tab by name, then close the class's tab so the steps below see one editor
    await page.locator('.doc-tab-label[title$="Table.mt"]').click();
    await page.getByRole('button', { name: 'Close PlanarQuadPlate', exact: true }).click();
    await page.waitForFunction(() => document.querySelectorAll('.doc-tab').length === 1 && document.querySelectorAll('.cm-editor').length === 1);
    await page.locator('.doc-pane:not([hidden]) .cm-editor').waitFor();

    // completion follows the instance: top. offers its inputs on the left of an assignment
    await line(lineOf('top.ax')).click();
    await page.keyboard.press('End');
    await page.keyboard.press('Enter');
    await page.keyboard.type('top.');
    await page.locator('.cm-tooltip-autocomplete li').first().waitFor();
    const offered = await page.locator('.cm-tooltip-autocomplete li').allInnerTexts();
    assert.ok(offered.some(text => text.startsWith('thickness')) && offered.some(text => text.startsWith('ax')), offered.join('|'));

    // a wrong input is warned about at once, before the server answers
    await page.keyboard.type('nothing = 1;');
    await page.locator('.cm-lintRange-warning').first().waitFor();
    await page.keyboard.press('Escape');

    // rename an instance everywhere
    for (let i = 0; i < 40; i++) await page.keyboard.press('Control+z');
    assert.equal(await mirror.inputValue(), original);
    await clickWord(lineOf('module Geometry.Solids.PlanarQuadPlate top;'), 'top');
    await page.keyboard.press('F2');
    await page.locator('.cm-mt-panel input').fill('tabletop');
    await page.keyboard.press('Enter');
    const renamed = await mirror.inputValue();
    assert.ok(renamed.includes('module Geometry.Solids.PlanarQuadPlate tabletop;') && renamed.includes('tabletop.ax'));
    assert.ok(renamed.includes('output Solid top source'), 'the output also called top is another declaration: it keeps its name');
    assert.ok(!/\btop\./.test(renamed.replace(/laptop|desktop/g, '')) || renamed.includes('inputs.topThickness'));

    // go to symbol
    for (let i = 0; i < 40; i++) await page.keyboard.press('Control+z');
    await page.keyboard.press('Control+Shift+O');
    await page.locator('.cm-mt-panel input').fill('legs');
    assert.ok((await page.locator('.cm-mt-panel li').count()) >= 2);
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => /legs/.test(document.querySelector('.cm-activeLine')?.textContent || ''));

    // format tidies the file (Table.mt has a line without its indent), changes nothing the second time, and fixes a ragged line
    await page.keyboard.press('Shift+Alt+F');
    const tidy = await mirror.inputValue();
    assert.equal(tidy.split('\n').length, original.split('\n').length);
    await page.keyboard.press('Shift+Alt+F');
    assert.equal(await mirror.inputValue(), tidy);
    await line(lineOf('output Solid top')).click();
    await page.keyboard.press('Home');
    await page.keyboard.type('        ');
    await page.keyboard.press('Shift+Alt+F');
    await page.waitForFunction(text => document.querySelector('.source-mirror').value === text, tidy);
  } finally {
    await browser.close();
  }
});
