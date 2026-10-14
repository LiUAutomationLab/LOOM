import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('detached source and dock share the live workspace', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto(base);
    await page.locator('.library-model-workspace').waitFor();
    await page.getByRole('button', { name: 'MT source', exact: true }).click();
    const source = page.getByRole('textbox', { name: 'Current model MT source' });
    const edited = `${await source.inputValue()}\n`;
    await source.fill(edited);

    const sourceWindow = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out MT source' }).click();
    const sourcePopup = await sourceWindow;
    const mirrored = sourcePopup.getByRole('textbox', { name: 'Current model MT source' });
    await mirrored.waitFor();
    assert.equal(await mirrored.inputValue(), edited);
    assert.notEqual(await mirrored.getAttribute('readonly'), null);
    await page.getByRole('button', { name: '3D', exact: true }).click();
    assert.equal(await mirrored.inputValue(), edited);
    await sourcePopup.close();
    await page.getByRole('button', { name: 'Pop out MT source' }).waitFor();

    await page.getByRole('tab', { name: 'Chat' }).click();
    await page.getByRole('textbox', { name: 'Chat message' }).fill('Draft stays with the panel');
    const dockWindow = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out workspace panels' }).click();
    const dockPopup = await dockWindow;
    const chatDraft = dockPopup.getByRole('textbox', { name: 'Chat message' });
    await chatDraft.waitFor();
    assert.equal(await chatDraft.inputValue(), 'Draft stays with the panel');
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    assert.equal(await chatDraft.inputValue(), 'Draft stays with the panel');
    await page.getByRole('button', { name: 'Dock panels' }).click();
    await page.getByRole('button', { name: 'Pop out workspace panels' }).waitFor();
    assert.equal(await page.getByRole('textbox', { name: 'Chat message' }).inputValue(), 'Draft stays with the panel');

    const chatWindow = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Chat panel' }).click();
    const chatPopup = await chatWindow;
    const detachedDraft = chatPopup.getByRole('textbox', { name: 'Chat message' });
    await detachedDraft.waitFor();
    assert.equal(await detachedDraft.inputValue(), 'Draft stays with the panel');
    await page.getByRole('tab', { name: 'Product' }).click();
    await page.locator('.library-file-details').waitFor();
    assert.equal(await detachedDraft.inputValue(), 'Draft stays with the panel');
    await chatPopup.close();
    await page.getByRole('button', { name: 'Pop out Chat panel' }).waitFor();

    const inspectorWindow = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Inspector panel' }).click();
    const inspectorPopup = await inspectorWindow;
    await inspectorPopup.getByText('Method selection').waitFor();
    await inspectorPopup.close();
    for (const [label, selector] of [['Product', '.library-file-details'], ['Structure', '.structure-list']]) {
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
    await page.locator('.library-model-workspace').waitFor();
    for (const [label, selector] of [
      ['Node modeller', '.recipe-workspace .react-flow'],
      ['3D', '.three-viewport canvas'],
      ['Knowledge graph', '.kg-explorer'],
    ]) {
      const nextWindow = context.waitForEvent('page');
      await page.getByRole('button', { name: `Pop out ${label}` }).click();
      const popup = await nextWindow;
      await popup.locator(selector).waitFor();
      const bounds = await popup.locator(selector).boundingBox();
      assert.ok(bounds.width > 0 && bounds.height > 0, `${label} was blank`);
      await popup.close();
      await page.getByRole('button', { name: `Pop out ${label}` }).waitFor();
    }
  } finally {
    await browser.close();
  }
});
