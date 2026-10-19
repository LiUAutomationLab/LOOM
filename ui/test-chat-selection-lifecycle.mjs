import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3032/';
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage({ viewport: { width: 1590, height: 900 } });
  page.setDefaultTimeout(60_000);
  await page.goto(base);
  await page.getByRole('button', { name: 'StraightWall', exact: true }).click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);

  await page.getByRole('textbox', { name: 'Chat message' }).fill(
    'Can we use RectangleProfile2 instead of some other geometry in this model?');
  const response = page.waitForResponse(value => value.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Send message' }).click();
  const answer = await (await response).json();
  assert(answer.observations.some(item => item.skill === 'clarify_geometry'));
  await page.getByTitle('Finish geometry selection').waitFor();

  await page.getByRole('button', { name: '3D', exact: true }).click();
  const picker = page.getByRole('combobox', { name: 'Selected geometry object' });
  await picker.selectOption('wall_axis_start');
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.reviewObjectIds?.includes('wall_axis_start'));
  await page.getByTitle('Finish geometry selection').click();
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.reviewObjectIds === ''
    && document.querySelector('.three-scene')?.dataset.selectedObjectIds === '');

  await picker.selectOption('wall_axis_end');
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.selectedObjectIds === 'wall_axis_end');
  assert.equal(await page.locator('.three-scene').getAttribute('data-review-object-ids'), '');
  assert.equal(await page.locator('.chat-selected-list li').count(), 0);
  await page.getByTitle('Resume geometry selection').click();
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.reviewObjectIds?.includes('wall_axis_end'));
  console.log('Geometry review starts and ends explicitly; ordinary 3D clicks do not re-enter chat selection.');
} finally {
  await browser.close();
}
