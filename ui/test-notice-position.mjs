// Notices sit beside the right-hand panel, not over it: with a model open the stack's right edge is the panel's width plus a gap from the window's edge,
// and in a window too narrow for both it stays inside it instead of being pushed off the left. Run against a server: node test-notice-position.mjs [url]
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 850 } });
  await page.goto(process.argv[2] || 'http://127.0.0.1:3032/');
  if (!await page.getByPlaceholder('Search library').isVisible()) await page.getByRole('button', { name: 'Model Library' }).click();   // the button toggles: open it only when shut
  await page.getByPlaceholder('Search library').fill('Tray');
  await page.getByText('SheetMetalTrayDemo', { exact: true }).first().dblclick();
  await page.locator('.three-parameters').first().waitFor({ timeout: 60000 });
  const inset = () => page.evaluate(() => window.document.documentElement.style.getPropertyValue('--notice-inset-right'));
  const stackRight = () => page.evaluate(() => {   // a stack drawn the way the app draws one
    for (const holder of [window.document.documentElement, window.document.body]) holder.classList.remove('pref-notices-top', 'pref-notices-view');   // this checks the bottom-right placement
    const probe = window.document.createElement('section');
    probe.className = 'notice-stack';
    window.document.body.append(probe);
    const box = probe.getBoundingClientRect(), gap = innerWidth - box.right, left = box.left;
    probe.remove();
    return { gap, left };
  });
  const panel = await page.evaluate(() => innerWidth - window.document.querySelector('.three-parameters').getBoundingClientRect().left);
  assert.match(await inset(), /^\d+px$/, 'the open model publishes its right panel width');
  const { gap } = await stackRight();
  assert.ok(gap >= panel, `notices (${gap}px from the edge) clear the ${panel}px right panel`);
  await page.setViewportSize({ width: 480, height: 850 });
  const narrow = await stackRight();
  assert.ok(narrow.left >= 0 && narrow.gap >= 0, `in a narrow window the stack stays inside the window (${narrow.left}px from the left)`);
  console.log('notice position ok');
} finally {
  await browser.close();
}
