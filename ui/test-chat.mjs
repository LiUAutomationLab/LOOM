import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';
import { openByName, startStudio, chatIsReady, chatReply, chatAction } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;
const model = 'User Library/DescriptorReview/RibFrameRectangles.mt';
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || (process.platform === 'win32'
    ? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
    : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
  headless: true,
});
const openModel = async page => {
  await page.goto(base);
  await openByName(page, 'RibFrameRectangles');
  await page.locator(`.library-model-workspace[data-source-path="${model}"]`).waitFor();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.getByRole('button', { name: 'Actions and context' }).waitFor();
  await page.waitForFunction(chatIsReady);
};

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(180_000);
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  const writes = [];
  page.on('request', request => { if (/\/api\/library\/(save|group|delete)$/.test(request.url())) writes.push(request.url()); });
  await openModel(page);
  await page.getByRole('button', { name: 'Chat context and tools' }).click();
  assert.equal(await page.locator('.chat-context').evaluate(element => getComputedStyle(element).display), 'block');
  assert.ok((await page.getByRole('combobox', { name: 'Chat project' }).boundingBox()).width > 150);
  await page.getByRole('button', { name: 'Chat context and tools' }).click();
  const saved = await page.evaluate(async path => (await fetch('/api/library/source?path=' + encodeURIComponent(path))).json(), model);
  const response = page.waitForResponse(value => value.url().endsWith('/api/chat/message/stream'));
  await chatAction(page, 'Find similar groups');
  const initial = await chatReply(await response);
  assert.equal(initial.observations.at(-1).result.candidate_count, 2);
  await page.locator('.chat-match').nth(1).waitFor();
  assert.equal(await page.locator('.chat-match').count(), 2);
  assert.match(await page.locator('.chat-match').first().innerText(), /rib1/);
  await page.locator('.lens-switch button').filter({ hasText: 'Code' }).click();
  const editor = page.getByRole('textbox', { name: 'Current model MT source' });
  await editor.waitFor();
  const original = await editor.inputValue();
  const draft = original.replace('default 8000 mm', 'default 8800 mm');
  assert.notEqual(draft, original);
  await editor.fill(draft);
  await page.waitForFunction(() => !document.querySelector('[title="Save MT file"]')?.disabled);
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.getByRole('button', { name: 'Chat context and tools' }).click();
  await page.getByText('Using the unsaved MT draft', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Chat context and tools' }).click();
  await page.waitForFunction(chatIsReady);
  const draftResponse = page.waitForResponse(value => value.url().endsWith('/api/chat/message/stream'));
  await chatAction(page, 'Find similar groups');
  const edited = await chatReply(await draftResponse);
  assert.equal(edited.context.unsaved, true);
  assert.notEqual(edited.context.source_hash, initial.context.source_hash);
  assert.equal(edited.observations.at(-1).result.candidate_count, 2);
  await page.waitForFunction(() => document.querySelectorAll('.chat-match').length === 4);
  assert.match(await page.locator('.chat-answer').first().innerText(), /Earlier snapshot/i);

  await page.getByRole('textbox', { name: 'Chat message' }).fill('Find methods producing Point.');
  const methodsResponse = page.waitForResponse(value => value.url().endsWith('/api/chat/message/stream'));
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  const methods = await chatReply(await methodsResponse);
  assert.ok(methods.observations.some(observation => observation.skill === 'find_producers' && observation.result.output_type === 'Point'));
  await page.locator('.chat-methods').waitFor();
  const savedAfter = await page.evaluate(async path => (await fetch('/api/library/source?path=' + encodeURIComponent(path))).json(), model);
  assert.equal(savedAfter.content_hash, saved.content_hash);
  assert.equal(writes.length, 0);
  await mkdir('../output/chat', { recursive: true });
  await page.screenshot({ path: '../output/chat/chat-desktop.png' });

  const previousTitle = await page.locator('.mtc-head h2').innerText();
  await page.getByRole('button', { name: 'New chat', exact: true }).click();
  assert.equal(await page.locator('.chat-turn').count(), 0);
  await page.getByRole('button', { name: 'Conversations', exact: true }).click();
  await page.locator('.mtc-history .mtc-row-main').filter({ hasText: previousTitle }).first().click();
  await page.locator('.chat-turn').nth(2).waitFor();
  page.on('dialog', dialog => dialog.accept());
  await openByName(page, 'RibFrameRectangles');
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.locator('.chat-turn').nth(2).waitFor();
  assert.equal(await page.locator('.mtc-head h2').innerText(), previousTitle);

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mobile.on('pageerror', error => failures.push(error.message));
  await openModel(mobile);
  const compose = await mobile.getByRole('textbox', { name: 'Chat message' }).boundingBox();
  assert.ok(compose.x >= 0 && compose.x + compose.width <= 390);
  await mobile.getByRole('button', { name: 'Actions and context' }).click();
  const menu = await mobile.getByRole('menuitem', { name: /^New chat/ }).boundingBox();
  assert.ok(menu.width > 150 && menu.x >= 0 && menu.x + menu.width <= 390);
  await mobile.screenshot({ path: '../output/chat/chat-mobile.png' });
  assert.deepEqual(failures, []);
  console.log('Chats: exact matches, source links, unsaved snapshots, typed lookup, scoped history, no source writes and mobile layout passed');
} finally {
  await browser.close();
  studio.stop();
}
