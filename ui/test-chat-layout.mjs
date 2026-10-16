import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Chat stays visible in the right dock across modelling views', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1837, height: 1084 } });
    await page.goto(base);
    await page.locator('.library-model-workspace').waitFor();
    await page.getByRole('button', { name: 'RibFrameRectangles', exact: true }).click();
    assert.equal(await page.locator('.library-model-workspace').getAttribute('data-source-path'), 'User Library/DescriptorReview/RibFrameRectangles.mt');

    for (const view of ['3D', 'Node modeller', 'MT source', 'Knowledge graph']) {
      await page.getByRole('button', { name: view, exact: true }).click();
      await page.getByRole('tab', { name: 'Chat' }).click();
      const bounds = await page.evaluate(() => {
        const rect = selector => {
          const element = document.querySelector(selector);
          if (!element) return null;
          const { x, y, width, height } = element.getBoundingClientRect();
          return { x, y, width, height };
        };
        return {
          view: rect('.library-view'),
          workspace: rect('.three-workspace'),
          toolbar: rect('.three-toolbar'),
          layout: rect('.three-layout'),
          panel: rect('.three-parameters'),
          dock: rect('.library-view .dock-tabs'),
          chat: rect('.dock-chat-surface'),
          composer: rect('.dock-chat-surface .chat-composer'),
          viewScroll: document.querySelector('.library-view')?.scrollTop,
        };
      });
      assert.ok(bounds.dock && bounds.chat && bounds.composer, `${view}: Chat dock did not render`);
      assert.equal(bounds.viewScroll, 0, `${view}: Chat scrolled the modelling view`);
      assert.ok(bounds.chat.width > 250 && bounds.chat.height > 250, `${view}: Chat is too small: ${JSON.stringify(bounds)}`);
      assert.ok(bounds.chat.x >= bounds.dock.x - 2 && bounds.chat.x < bounds.dock.x + 2, `${view}: Chat is not below the dock tabs: ${JSON.stringify(bounds)}`);
      assert.ok(bounds.chat.y >= bounds.dock.y + bounds.dock.height - 2, `${view}: Chat overlaps the dock tabs: ${JSON.stringify(bounds)}`);
      assert.ok(bounds.composer.y + bounds.composer.height <= bounds.view.y + bounds.view.height + 2, `${view}: Chat composer is outside the workspace: ${JSON.stringify(bounds)}`);
      assert.ok(bounds.composer.y + bounds.composer.height <= 1084, `${view}: Chat composer is below the viewport: ${JSON.stringify(bounds)}`);
    }
  } finally {
    await browser.close();
  }
});
