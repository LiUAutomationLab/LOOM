import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3048/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const browser = await chromium.launch({ executablePath, headless: true });

try {
  const page = await browser.newPage({ viewport: { width: 1590, height: 900 } });
  page.setDefaultTimeout(60_000);
  await page.goto(base);
  await page.getByRole('button', { name: 'StraightWall', exact: true }).click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);

  const question = 'can we use RectangleProfile2 instead of some of other geometries in this model?';
  await page.getByRole('textbox', { name: 'Chat message' }).fill(question);
  const firstResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Send message' }).click();
  const first = await (await firstResponse).json();
  assert.equal(first.mode, 'library_tools');
  assert.equal(first.observations.at(-1).skill, 'clarify_geometry');
  assert.equal(first.observations.at(-1).result.selected, null);
  assert.equal(first.observations.at(-1).result.requested_operation, 'replace_existing');

  const review = page.getByRole('button', { name: 'Find missing geometry' }).first();
  assert.equal(await review.isDisabled(), true);
  await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
  const search = page.getByRole('textbox', { name: 'Search MT instances' });
  await search.fill('bottom01');
  await page.locator('.kg-current-results button').filter({ hasText: 'bottom01' }).first().click();
  await page.waitForFunction(() => document.querySelector('.chat-selected-list')?.textContent?.includes('geometry.bottom01'));
  await search.fill('bottom12');
  await page.locator('.kg-current-results button').filter({ hasText: 'bottom12' }).first().click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-selected-list li').length === 2);
  assert.deepEqual(await page.locator('.chat-selected-list li small').allTextContents(),
    ['Line · geometry.bottom01', 'Line · geometry.bottom12']);
  await page.waitForFunction(() => [...document.querySelectorAll('.chat-clarification button')]
    .some(button => button.textContent?.includes('Find missing geometry') && !button.disabled));
  assert.equal(await review.isEnabled(), true);
  const secondResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message'));
  await review.click();
  const second = await (await secondResponse).json();
  assert.equal(second.mode, 'library_tools');
  assert.equal(second.observations.at(-1).skill, 'trace_geometry_completion');
  assert.deepEqual(second.observations.at(-1).result.selected_symbols,
    ['geometry.bottom01', 'geometry.bottom12']);
  assert.equal(second.observations.at(-1).result.candidate_count, 1);
  assert.equal(second.observations.at(-1).result.source_changed, false);
  await page.getByRole('button', { name: 'Use complete loop as selection' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-selected-list li').length === 8);

  await page.getByRole('button', { name: '3D', exact: true }).click();
  await page.getByRole('combobox', { name: 'Selected geometry object' }).selectOption('wall_reference_line');
  await page.waitForFunction(() => document.querySelector('.chat-selected-list')?.textContent?.includes('geometry.referenceLine'));
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  await page.locator('.react-flow__node[data-id="wall_axis_start"]').first().click();
  await page.waitForFunction(() => document.querySelector('.chat-selected-list')?.textContent?.includes('geometry.axisStart'));
  assert.equal(await page.getByRole('textbox', { name: 'Chat message' }).isVisible(), true,
    'Selecting geometry in 3D or Node must not close the chat panel');
  await page.getByRole('button', { name: 'Clear geometry selection' }).first().click();
  await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
  for (const symbol of ['vertical1', 'top01', 'vertical0', 'referenceLine']) {
    await search.fill(symbol);
    await page.locator('.kg-current-results button').filter({ hasText: symbol }).first().click();
  }
  await page.waitForFunction(() => document.querySelectorAll('.chat-selected-list li').length === 4);
  const partialResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message'));
  await review.click();
  const partial = await (await partialResponse).json();
  const loop = partial.observations.at(-1).result.candidates[0];
  assert.deepEqual(loop.missing_lines, ['geometry.bottom01']);
  assert.deepEqual(loop.outside_selection, ['geometry.referenceLine']);
  await page.waitForFunction(() => [...document.querySelectorAll('.chat-completion')].at(-1)?.textContent?.includes('Outside this loop: referenceLine'));
  await page.getByRole('button', { name: 'Use complete loop as selection' }).last().click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-selected-list li').length === 8);
  const completed = await page.locator('.chat-selected-list li small').allTextContents();
  assert(completed.some(value => value.includes('geometry.bottom01')));
  assert(!completed.some(value => value.includes('geometry.referenceLine')));
  console.log('StraightWall selection from KG, 3D, and Node plus read-only completion passed.');
} finally {
  await browser.close();
}
