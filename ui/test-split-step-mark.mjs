import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';
import { openModel } from './test-helpers.mjs';

// Split: the step selected in the Browser tree or picked in 3D is marked in the code (selectedStep.js). Run against a Studio whose library
// has User Library/Table/SimpleTable.mt and TableAssembly.mt (a scratch copy is enough: nothing is saved):
//   node test-split-step-mark.mjs http://127.0.0.1:3277/
const base = process.argv[2] || studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const SPLIT = 'Code and 3D side by side: select in one and the other follows';

// the marked lines: their text, and whether the first one is on screen in the code pane
const marked = page => page.evaluate(() => {
  const lines = [...document.querySelectorAll('.split-view .cm-line.cm-step-mark')];
  const scroller = document.querySelector('.split-view .cm-scroller')?.getBoundingClientRect(), first = lines[0]?.getBoundingClientRect();
  return { text: lines.map(line => line.textContent.trim()), visible: Boolean(first && scroller && first.top >= scroller.top && first.bottom <= scroller.bottom) };
});
const markedStep = async (page, name) => page.waitForFunction(step => {
  const first = document.querySelector('.split-view .cm-line.cm-step-mark');
  return first && new RegExp(`^module\\s+[\\w.<>, ]+?\\s+${step};`).test(first.textContent.trim());
}, name, { timeout: 20000 });

// a feature row of the Browser, clicked on its name: brought into view inside the panel first (the Browser over the 3D pane is short, and a row below its fold
// is covered by the canvas)
async function clickRow(page, name) {
  const row = page.locator(`[data-module="${name}"]`).first();
  await row.evaluate(element => element.scrollIntoView({ block: 'center' }));
  await row.click({ position: { x: 34, y: 12 } });   // on its name: the middle of a row can be its Hide toggle
}

async function openSplit(page, path) {
  await openModel(page, path);
  await page.locator('.lens-switch').getByRole('button', { name: SPLIT, exact: true }).click();
  await page.locator('.split-view .cm-editor').waitFor();
  await page.locator('.split-view .three-viewport canvas').waitFor();
  await page.locator('.cm-mt-build-dot').first().waitFor({ timeout: 90000 });   // built: the bodies are drawn and the tree has its rows
  await page.locator('[data-module]').first().waitFor();
}

// Pick a body in the 3D view: click points of a grid over the canvas (only where the canvas itself is on top, not the Browser or a toolbar)
// until the 3D view publishes a step that `accept` takes. Returns that step.
async function pickBody(page, accept = step => step.module) {
  await page.evaluate(() => { if (!window.__stepHeard) { window.__stepHeard = true; window.addEventListener('mt-step-selected', event => { window.__lastStep = event.detail; }); } window.__lastStep = null; });
  const canvas = page.locator('.split-view .three-scene canvas').first(), box = await canvas.boundingBox();
  for (let row = 2; row <= 8; row++) for (let column = 1; column <= 9; column++) {
    const x = box.x + box.width * column / 10, y = box.y + box.height * row / 10;
    if (!await page.evaluate(([px, py]) => document.elementFromPoint(px, py)?.tagName === 'CANVAS', [x, y])) continue;
    await page.mouse.move(x, y); await page.waitForTimeout(150);   // the view picks what the pointer is over, once a frame
    await page.mouse.click(x, y);
    const step = await page.waitForFunction(() => window.__lastStep?.from === '3d' && window.__lastStep, null, { timeout: 1500 }).then(handle => handle.jsonValue()).catch(() => null);
    if (step && accept(step)) { await page.waitForTimeout(2500); return page.evaluate(() => window.__lastStep); }   // a face pick is then refined to the step that made that face
  }
  throw new Error('No click on the 3D view picked a body');
}

test('Split: a tree click and a 3D pick mark their step\'s block in the code', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1700, height: 950 } });
    await page.goto(base);
    await openSplit(page, 'User Library/Table/SimpleTable.mt');
    assert.equal((await marked(page)).text.length, 0, 'nothing is marked before a pick');

    // tree -> code: the step's module line and its binding lines, scrolled into view; the caret stays where it was
    const caret = await page.locator('.source-statusbar span', { hasText: /^Ln / }).textContent();
    await clickRow(page, 'legs');
    await markedStep(page, 'legs');
    let now = await marked(page);
    assert.ok(now.visible, 'the marked block is scrolled into view');
    assert.ok(now.text.length >= 2 && now.text.slice(1).every(line => /^legs\./.test(line)), `the block is the module line and its bindings: ${now.text.join(' | ')}`);
    assert.equal(await page.locator('.source-statusbar span', { hasText: /^Ln / }).textContent(), caret, 'the caret is not moved by the mark');

    // the next tree click moves the mark
    await clickRow(page, 'top');
    await markedStep(page, 'top');
    assert.ok((await marked(page)).text.every(line => !/^legs\b|\blegs;$/.test(line)), 'the old block is no longer marked');

    // 3D -> code: a body or face picked in the 3D view marks the step that made it
    await page.evaluate(() => window.addEventListener('mt-tree-focus', event => { window.__treeFocus = event.detail?.modules || []; }));
    const step = await pickBody(page);
    await markedStep(page, step.module);
    assert.ok((await marked(page)).visible);
    // the Browser follows the pick (the start filter, All, picks a face): the feature's row is selected, and the whole body is not lit
    // over the face's glow
    await page.waitForFunction(name => document.querySelector('.browser-selected[data-module]')?.dataset.module === name, step.module, { timeout: 10000 });
    assert.deepEqual(await page.evaluate(() => window.__treeFocus), [], 'a face pick does not light its feature\'s bodies');

    // Esc in the 3D view clears it
    await page.keyboard.press('Escape');
    await page.waitForFunction(() => !document.querySelector('.split-view .cm-step-mark'), null, { timeout: 10000 });

    // a click in the code clears it: the code is what is looked at now
    await clickRow(page, 'cupGlass');
    await markedStep(page, 'cupGlass');
    if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });   // SHOT=file.png keeps a picture of the mark
    await page.locator('.split-view .cm-line.cm-step-mark').first().click();
    await page.waitForFunction(() => !document.querySelector('.split-view .cm-step-mark'), null, { timeout: 10000 });

    // outside Split nothing is marked: the Code view alone does not follow the tree
    await clickRow(page, 'legs');
    await markedStep(page, 'legs');
    await page.locator('.lens-switch').getByRole('button', { name: 'Code', exact: true }).click();
    await page.locator('.cm-editor').waitFor();
    assert.equal(await page.locator('.cm-step-mark').count(), 0, 'the Code view alone has no mark');
  } finally {
    await browser.close();
  }
});

test('Split, assembly: a body made in a part marks the step placing it and names the part\'s step, which opens in its own file', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1700, height: 950 } });
    await page.goto(base);
    await openSplit(page, 'User Library/Table/TableAssembly.mt');
    const step = await pickBody(page, found => found.part);   // a top, leg, box or cup: each is made in its part's own file
    const part = step.part.path.split('/').pop().replace(/\.mt$/, '');
    const note = page.getByRole('note', { name: 'Picked inside a part' });
    await note.waitFor({ timeout: 10000 });
    const said = await note.textContent();
    assert.match(said, new RegExp(`Picked inside ${part}, made by its step ${step.part.module}\\.`));
    assert.match(said, new RegExp(`brings the part in as ${step.part.via}`));
    await markedStep(page, step.module);   // the step of this file that places the part

    // the note opens the part's own file in Split, with the step that made the body marked
    await note.getByRole('button', { name: `Open ${part}.mt` }).click();
    await page.waitForFunction(name => new RegExp(`^MT ${name}\\b`).test(document.querySelector('.split-view .source-mirror')?.value || ''), part, { timeout: 30000 });
    await markedStep(page, step.part.module);
    assert.ok((await marked(page)).visible);
  } finally {
    await browser.close();
  }
});
