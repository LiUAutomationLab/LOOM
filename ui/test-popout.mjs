import { openModel } from './test-helpers.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
// a view pops out by a right-click on its button in the top bar's view switch (2026-12-05: no pop-out mark on the buttons)
async function popOutView(page, label) {
  await page.locator('.topbar-views').getByRole('button', { name: label, exact: true }).click({ button: 'right' });
}

test('detached source and dock share the live workspace', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1800, height: 950 } });   // the panel pop-out buttons hide when the dock is under 380 px wide
    const page = await context.newPage();
    await page.goto(base);
    await openModel(page);
    await page.getByRole('button', { name: 'Code', exact: true }).click();
    const source = page.getByRole('textbox', { name: 'Current model MT source' });
    const edited = `${await source.inputValue()}\n`;
    await source.fill(edited);

    const sourceWindow = context.waitForEvent('page');
    await popOutView(page, 'Code');
    const sourcePopup = await sourceWindow;
    const mirrored = sourcePopup.getByRole('textbox', { name: 'Current model MT source' });
    await mirrored.waitFor();
    assert.equal(await mirrored.inputValue(), edited);
    assert.notEqual(await mirrored.getAttribute('readonly'), null);
    await page.locator('.lens-switch button[data-view="three"]').click();
    assert.equal(await mirrored.inputValue(), edited);
    await sourcePopup.close();
    await page.getByRole('button', { name: 'Code', exact: true }).waitFor();

    await page.getByRole('tab', { name: 'Chat' }).click();
    await page.getByRole('textbox', { name: 'Chat message' }).fill('Draft stays with the panel');
    // the whole side panel no longer has a pop-out button (2026-12-05); each tab pops out on its own, below

    const chatWindow = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Chat panel' }).click();
    const chatPopup = await chatWindow;
    const detachedDraft = chatPopup.getByRole('textbox', { name: 'Chat message' });
    await detachedDraft.waitFor();
    assert.equal(await detachedDraft.inputValue(), 'Draft stays with the panel');
    await page.getByRole('tab', { name: 'History' }).click();
    await page.locator('.timeline-panel').waitFor();
    assert.equal(await detachedDraft.inputValue(), 'Draft stays with the panel');
    await chatPopup.close();
    await page.getByRole('tab', { name: 'Chat' }).waitFor();

    await page.getByRole('tab', { name: 'Inspect' }).click();   // a narrow dock shows the pop-out of the open tab only
    const inspectorWindow = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Inspect panel' }).click();
    const inspectorPopup = await inspectorWindow;
    await inspectorPopup.getByText('Configure', { exact: true }).waitFor();   // the inspector's Node / Configure / Source tabs (Method selection is the node modeller's)
    await inspectorPopup.close();
    for (const [label, selector] of [['Problems', '.problems-panel'], ['History', '.timeline-panel']]) {
      await page.getByRole('tab', { name: label }).click();
      const panelWindow = context.waitForEvent('page');
      await page.getByRole('button', { name: `Pop out ${label} panel` }).click();
      const popup = await panelWindow;
      await popup.locator(selector).waitFor();
      await popup.close();
    }
  } finally {
    await browser.close();
  }
});

test('node, 3D, and knowledge views mount in detached windows', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto(base);
    await openModel(page);
    for (const [label, selector] of [
      ['Node modeller', '.recipe-workspace .recipe-canvas'],
      ['3D', '.three-viewport canvas'],
      ['Knowledge graph', '.kg-explorer'],
    ]) {
      const nextWindow = context.waitForEvent('page');
      await popOutView(page, label);
      const popup = await nextWindow;
      await popup.locator(selector).waitFor();
      const bounds = await popup.locator(selector).boundingBox();
      assert.ok(bounds.width > 0 && bounds.height > 0, `${label} was blank`);
      await popup.close();
      await page.getByRole('button', { name: label, exact: true }).waitFor();
    }
  } finally {
    await browser.close();
  }
});
