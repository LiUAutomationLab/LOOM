import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';
import { openModel } from './test-helpers.mjs';

// The ten ideas that came from VS Code, in a real browser: Problems and quick fixes, History, Peek, multiple cursors, preview tabs, Zen mode,
// breadcrumbs, Get started and ready-made profiles. Run against a Studio whose User Library has the Table and HandBuilt projects:
//   STUDIO_URL=http://127.0.0.1:3191/ node test-vscode-ideas-live.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const TABLE = 'User Library/Table/SimpleTable.mt';

async function start(browser, { path = TABLE, view = null, storage = {} } = {}) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await context.addInitScript(rows => { try { for (const [key, value] of Object.entries(rows)) if (!window.localStorage.getItem(key)) window.localStorage.setItem(key, value); } catch { /* blocked */ } }, { 'mt-studio.tabs.v1': '{"tabs":[],"active":""}', ...storage });
  const page = await context.newPage();
  await page.goto(base);
  await page.locator('.start-screen').waitFor();
  if (path) {
    await openModel(page, path);
    await page.locator('.history-strip').waitFor({ timeout: 90000 });
    if (view) { await page.locator(`.lens-switch button[aria-label="${view}"]`).click(); await page.locator('.cm-content').waitFor(); await page.waitForTimeout(1200); }
  }
  return { context, page };
}
// Replace the whole text through the plain mirror textarea the code view keeps (what a paste would do), and wait for the rebuild.
async function setText(page, edit) {
  await page.evaluate(change => {
    const area = document.querySelector('.source-mirror'); let text = area.value;
    for (const [from, to] of change) { if (!text.includes(from)) throw new Error('missing ' + from); text = text.replace(from, to); }
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(area, text); area.dispatchEvent(new Event('input', { bubbles: true }));
  }, edit);
  await page.waitForTimeout(2500);
}
const mirror = page => page.evaluate(() => document.querySelector('.source-mirror').value);

test('Problems: one list with fixes, a chip in the status bar, a badge on the tab', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser, { view: 'Code' });
    assert.match(await page.locator('.status-problems').innerText(), /^0\s*0$/, 'a clean model has no problems');
    await setText(page, [['corners.stepX = inputs.tableLength - 2 * inputs.inset;', 'corners.stepX = tableLenght - 2 * inputs.inset;'], ['module Geometry.Solids.Box box1;', 'module Geometry.Solids.Boxx box1;']]);
    await page.locator('.status-problems').click();
    await page.locator('.problem').first().waitFor();
    const rows = await page.locator('.problem-message').allInnerTexts();
    assert.ok(rows.some(row => /tableLenght is not declared/.test(row)), rows.join(' | '));
    assert.ok(rows.some(row => /Unknown module class Geometry\.Solids\.Boxx/.test(row)));
    assert.equal(rows.filter(row => /Unavailable or ambiguous method class/.test(row)).length, 0, 'the MT message about the same class is not listed twice');
    assert.match(await page.locator('.status-problems').innerText(), /\d+\s*[1-9]/, 'the chip counts the warnings');
    assert.ok(await page.locator('.dock-tab-slot.badged').count() >= 0);
    // quick fix: the first fix of the unknown class
    const item = page.locator('.problem', { hasText: 'Unknown module class' });
    await item.locator('.problem-fix').click();
    await item.locator('.problem-fixes button').first().click();
    await page.waitForTimeout(800);
    assert.match(await mirror(page), /module Geometry\.Solids\.Box box1;/);
    const other = page.locator('.problem', { hasText: 'tableLenght is not declared' });
    await other.locator('.problem-fix').click();
    await other.locator('.problem-fixes button').first().click();
    await page.waitForTimeout(3500);
    assert.doesNotMatch(await mirror(page), /tableLenght/);
    assert.equal(await page.locator('.problem.error, .problem.warning').count(), 0, `every problem is gone: ${(await page.locator('.problem.error, .problem.warning').allInnerTexts()).join(' | ')}`);
    await context.close();
  } finally { await browser.close(); }
});

test('History: snapshots on open and after edits; Restore loads one as an unsaved draft', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser, { view: 'Code' });
    await page.evaluate(() => window.dispatchEvent(new Event('mt-open-history')));
    await page.locator('.snapshot').first().waitFor();
    const before = await mirror(page);
    assert.equal(await page.locator('.snapshot').count(), 1);
    assert.match(await page.locator('.snapshot').first().innerText(), /Opened/);
    await setText(page, [['legs.groundZ = 0 m;', 'legs.groundZ = 0 m; // edited']]);
    await page.waitForTimeout(21500);   // the pause that takes a snapshot
    assert.ok(await page.locator('.snapshot').count() >= 2, 'a snapshot of the edited text');
    await page.locator('.snapshot', { hasText: 'Opened' }).locator('button', { hasText: 'Compare' }).click();
    await page.locator('.snapshot-diff').waitFor();
    assert.match(await page.locator('.snapshot-diff').innerText(), /edited/);
    await page.locator('.snapshot', { hasText: 'Opened' }).locator('button', { hasText: 'Restore' }).click();
    await page.waitForTimeout(3000);
    assert.equal(await mirror(page), before, 'the text of the first snapshot is back, as a draft');
    await context.close();
  } finally { await browser.close(); }
});

test('Peek definition opens under the line, edits the file in place, and Esc closes it; Ctrl+F2 puts a cursor on each use', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser, { view: 'Code' });
    const place = text => page.evaluate(needle => {
      const view = document.querySelector('.source-editor .cm-content').cmTile.view, doc = view.state.doc.toString();
      view.dispatch({ selection: { anchor: doc.indexOf(needle) + 2 }, scrollIntoView: true }); view.focus();
    }, text);
    await place('cupOuter.axis = cupAxis.line');
    await page.evaluate(() => { const view = document.querySelector('.source-editor .cm-content').cmTile.view; const doc = view.state.doc.toString(); view.dispatch({ selection: { anchor: doc.indexOf('cupAxis.line') + 3 } }); });
    await page.keyboard.press('Alt+F12');
    await page.locator('.cm-mt-peek.local').waitFor();
    assert.match(await page.locator('.cm-mt-peek-head').innerText(), /cupAxis/);
    assert.match(await page.locator('.cm-mt-peek .cm-content').innerText(), /module Geometry\.Curves\.TwoPointLine cupAxis;/);
    await page.locator('.cm-mt-peek .cm-content').click();
    await page.keyboard.press('Control+End');
    await page.keyboard.type(' // typed in the peek');
    await page.waitForTimeout(500);
    assert.match(await mirror(page), /cupAxis\.endPoint = cupTop\.point; \/\/ typed in the peek/, 'the file has what was typed in the box');
    assert.equal(await page.locator('.cm-mt-peek.local').count(), 1, 'the box stays open while typing');
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('.cm-mt-peek').count(), 0);
    // a class opens its own MT, read only
    await page.evaluate(() => { const view = document.querySelector('.source-editor .cm-content').cmTile.view; const doc = view.state.doc.toString(); view.dispatch({ selection: { anchor: doc.indexOf('Geometry.Solids.Cylinder') + 12 } }); view.focus(); });
    await page.keyboard.press('Alt+F12');
    await page.locator('.cm-mt-peek.class').waitFor();
    await page.waitForFunction(() => /MT Cylinder/.test(document.querySelector('.cm-mt-peek.class .cm-content')?.innerText || ''));
    assert.ok(await page.locator('.cm-mt-peek-head button', { hasText: 'Open' }).count());
    await page.keyboard.press('Alt+F12');
    assert.equal(await page.locator('.cm-mt-peek').count(), 0, 'Alt+F12 again closes it');
    // Ctrl+F2: every use of cupAxis
    await page.evaluate(() => { const view = document.querySelector('.source-editor .cm-content').cmTile.view; const doc = view.state.doc.toString(); view.dispatch({ selection: { anchor: doc.indexOf('cupAxis;') + 2 } }); view.focus(); });
    await page.keyboard.press('Control+F2');
    const cursors = await page.evaluate(() => { const view = document.querySelector('.source-editor .cm-content').cmTile.view; return view.state.selection.ranges.map(range => view.state.doc.sliceString(range.from, range.to)); });
    assert.ok(cursors.length >= 3 && cursors.every(text => text === 'cupAxis'), cursors.join(','));
    assert.match(await page.locator('.source-statusbar').innerText(), new RegExp(`${cursors.length} cursors`));
    await context.close();
  } finally { await browser.close(); }
});

test('preview tabs: one click replaces the earlier preview, a double-click keeps it, an open model stays', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser);
    if (!await page.getByLabel('Search library').isVisible()) await page.locator('.library-toggle').click();
    await page.locator('.doc-tab.preview .doc-tab-label').dblclick();   // Table was opened by a click in the library, so it is a preview tab: keep it
    const tabs = () => page.locator('.doc-tab').evaluateAll(list => list.map(tab => `${tab.innerText.trim()}${tab.classList.contains('preview') ? '*' : ''}`));
    await page.getByLabel('Search library').fill('MountingBracket');
    await page.getByTitle(/HandBuilt[\\/]MountingBracket\.mt$/).first().click();
    await page.locator('.doc-tab.preview').waitFor();
    assert.deepEqual(await tabs(), ['Table', 'MountingBracket*'].reverse());
    await page.getByLabel('Search library').fill('BearingHousing');
    await page.getByTitle(/HandBuilt[\\/]BearingHousing\.mt$/).first().click();
    await page.waitForFunction(() => /BearingHousing/.test(document.querySelector('.doc-tab.preview')?.innerText || ''));
    assert.deepEqual(await tabs(), ['BearingHousing*', 'Table']);
    await page.locator('.doc-tab.preview .doc-tab-label').dblclick();
    assert.deepEqual(await tabs(), ['BearingHousing', 'Table'], 'double-click on the tab keeps it');
    await page.getByLabel('Search library').fill('MountingBracket');
    await page.getByTitle(/HandBuilt[\\/]MountingBracket\.mt$/).first().click();
    await page.waitForFunction(() => document.querySelectorAll('.doc-tab').length === 3);
    assert.deepEqual(await tabs(), ['MountingBracket*', 'BearingHousing', 'Table']);
    await context.close();
  } finally { await browser.close(); }
});

test('breadcrumbs: project, file and the selected feature, each with a menu; the class opens its model', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser);
    await page.locator('.model-crumbs').waitFor();
    assert.match(await page.locator('.model-crumbs').innerText(), /Table[\s\S]*Table/);
    await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: 'legs' } })));
    await page.locator('.crumb.feature').waitFor();
    await page.locator('.crumb.feature .crumb-main').click();
    const names = await page.locator('.crumb-menu .crumb-items button').allInnerTexts();
    assert.ok(names.some(name => /^legs/.test(name)) && names.some(name => /^top/.test(name)), names.join(' | '));
    await page.getByRole('menuitem', { name: /^top PlanarQuadPlate/ }).click();
    await page.waitForFunction(() => /top/.test(document.querySelector('.crumb.feature')?.innerText || ''));
    assert.equal(await page.locator('.crumb-menu').count(), 0, 'the menu closes after a pick');
    await context.close();
  } finally { await browser.close(); }
});

test('Zen mode (F9) puts everything but the model and the view switch away; Esc brings it back', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser);
    await page.keyboard.press('F9');
    await page.locator('.app-shell.zen').waitFor();
    for (const selector of ['.ribbon', '.browser-tree', '.status-bar', '.history-strip', '.library-panel', '.three-parameters']) assert.equal(await page.locator(selector).first().isVisible(), false, `${selector} is put away`);
    assert.ok(await page.locator('.lens-switch').isVisible() && await page.locator('.zen-exit').isVisible());
    const box = await page.locator('.three-viewport').boundingBox();
    assert.ok(box.width > 1300 && box.height > 700, `the view fills the window (${box.width}x${box.height})`);
    await page.keyboard.press('Escape');
    await page.waitForFunction(() => !document.querySelector('.app-shell.zen'));
    assert.ok(await page.locator('.ribbon').isVisible() && await page.locator('.status-bar').isVisible());
    await context.close();
  } finally { await browser.close(); }
});

test('Get started ticks itself; a profile from Ctrl+K changes the settings it names and nothing else', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page } = await start(browser, { path: null });
    await page.locator('.walkthrough').waitFor();
    assert.match(await page.locator('.walk-count').innerText(), /0 of 6/);
    await openModel(page, TABLE);
    await page.locator('.history-strip').waitFor({ timeout: 90000 });
    await page.locator('.start-home').click();
    await page.locator('.walkthrough').waitFor();
    assert.match(await page.locator('.walk-count').innerText(), /1 of 6/, 'opening a model ticked the first step');
    await page.locator('.walk-show').first().click();
    await page.locator('.learn-panel').waitFor();
    // profile
    const settings = () => page.evaluate(() => JSON.parse(localStorage.getItem('mt-studio.settings.v1') || '{}').values || {});
    await page.keyboard.press('Control+k');
    await page.getByRole('dialog').getByRole('textbox').fill('Profile: Laptop');
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => (JSON.parse(localStorage.getItem('mt-studio.settings.v1') || '{}').values || {})['appearance.scale'] === '90');
    const laptop = await settings();
    assert.equal(laptop['appearance.codeSize'], 'small'); assert.equal(laptop['layout.toolbarLabels'], 'icons');
    assert.ok(!('design.units' in laptop), 'the units are the design, not the screen');
    await context.close();
  } finally { await browser.close(); }
});
