import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base = process.argv[2] || process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const model = 'User Library/DescriptorReview/RibFrameRectangles.mt';
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || (process.platform === 'win32'
    ? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
    : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
  headless: true,
});
const openModel = async page => {
  await page.goto(base);
  await page.getByRole('textbox', { name: 'Search library' }).fill('RibFrameRectangles');
  await page.locator('.library-entry').filter({ hasText: 'RibFrameRectangles' }).click();
  await page.locator(`.library-model-workspace[data-source-path="${model}"]`).waitFor();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.getByRole('button', { name: 'Find similar groups' }).waitFor();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button:last-child')?.disabled);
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
  const response = page.waitForResponse(value => value.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Find similar groups' }).click();
  const initial = await (await response).json();
  assert.equal(initial.observations.at(-1).result.candidate_count, 5);
  await page.locator('.chat-match').nth(4).waitFor();
  assert.equal(await page.locator('.chat-match').count(), 5);
  await page.locator('.chat-match').first().getByText('Inputs, outputs and consumers', { exact: true }).click();
  assert.match(await page.locator('.chat-match').first().innerText(), /geometry\.rib0/);
  await page.locator('.chat-match').first().getByTitle('Show object in MT source').first().click();
  const editor = page.getByRole('textbox', { name: 'Current model MT source' });
  await editor.waitFor();
  const original = await editor.inputValue();
  const draft = original.replace('default 6000.0 mm', 'default 6800.0 mm');
  assert.notEqual(draft, original);
  await editor.fill(draft);
  await page.waitForFunction(() => !document.querySelector('[title="Save MT file"]')?.disabled);
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.getByRole('button', { name: 'Chat context and tools' }).click();
  await page.getByText('Using the unsaved MT draft', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Chat context and tools' }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button:last-child')?.disabled);
  const draftResponse = page.waitForResponse(value => value.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Find similar groups' }).click();
  const edited = await (await draftResponse).json();
  assert.equal(edited.context.unsaved, true);
  assert.equal(edited.context.selected_symbol, 'geometry.rail0_baseLeft');
  assert.notEqual(edited.context.source_hash, initial.context.source_hash);
  assert.equal(edited.observations.at(-1).result.candidate_count, 5);
  await page.waitForFunction(() => document.querySelectorAll('.chat-match').length === 10);
  assert.match(await page.locator('.chat-answer').first().innerText(), /Earlier source snapshot/);

  await page.getByRole('textbox', { name: 'Chat message' }).fill('Find methods producing Point.');
  const methodsResponse = page.waitForResponse(value => value.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  const methods = await (await methodsResponse).json();
  assert.ok(methods.observations.some(observation => observation.skill === 'find_producers' && observation.result.output_type === 'Point'));
  await page.locator('.chat-methods').waitFor();
  const savedAfter = await page.evaluate(async path => (await fetch('/api/library/source?path=' + encodeURIComponent(path))).json(), model);
  assert.equal(savedAfter.content_hash, saved.content_hash);
  assert.equal(writes.length, 0);
  await mkdir('../output/chat', { recursive: true });
  await page.screenshot({ path: '../output/chat/chat-desktop.png' });

  const previousId = await page.getByRole('combobox', { name: 'Conversation', exact: true }).inputValue();
  await page.getByTitle('New conversation', { exact: true }).click();
  assert.equal(await page.locator('.chat-turn').count(), 0);
  await page.getByRole('combobox', { name: 'Conversation', exact: true }).selectOption(previousId);
  await page.locator('.chat-turn').nth(2).waitFor();
  page.once('dialog', dialog => dialog.accept());
  await page.reload();
  await page.getByRole('textbox', { name: 'Search library' }).fill('RibFrameRectangles');
  await page.locator('.library-entry').filter({ hasText: 'RibFrameRectangles' }).click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.locator('.chat-turn').nth(2).waitFor();
  assert.equal(await page.getByRole('combobox', { name: 'Conversation', exact: true }).inputValue(), previousId);

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mobile.on('pageerror', error => failures.push(error.message));
  await openModel(mobile);
  const compose = await mobile.getByRole('textbox', { name: 'Chat message' }).boundingBox();
  assert.ok(compose.x >= 0 && compose.x + compose.width <= 390);
  assert.ok((await mobile.getByRole('button', { name: 'Inspect model' }).boundingBox()).width > 65);
  await mobile.screenshot({ path: '../output/chat/chat-mobile.png' });
  assert.deepEqual(failures, []);
  console.log('Chats: exact matches, source links, unsaved snapshots, typed lookup, scoped history, no source writes and mobile layout passed');
} finally {
  await browser.close();
}
