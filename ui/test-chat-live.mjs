import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { chatIsReady, chatReply, chatAction } from './test-helpers.mjs';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const browser = await chromium.launch({ executablePath, headless: true });

try {
  const page = await browser.newPage({ viewport: { width: 1590, height: 900 } });
  page.setDefaultTimeout(240_000);
  const status = await page.goto(base).then(() => page.evaluate(async () => (await fetch('/api/chat/status')).json()));
  assert.equal(status.graph_available, true, 'LangGraph is unavailable in the Studio backend');
  assert.equal(status.model_configured, true, 'No local chat model is configured');
  await page.getByRole('button', { name: 'RibFrameRectangles', exact: true }).click();
  await page.locator('.lens-switch button[data-view="three"]').click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(chatIsReady);

  await page.getByRole('textbox', { name: 'Chat message' }).fill('There is an MT class called ds. Can you use this in other places in this MT project?');
  await page.getByRole('button', { name: 'Send message' }).waitFor({ state: 'visible' });
  assert.equal(await page.getByRole('button', { name: 'Send message' }).isEnabled(), true);
  const response = page.waitForResponse(value => value.url().endsWith('/api/chat/message/stream'), { timeout: 240_000 });
  await page.getByRole('button', { name: 'Send message' }).click();
  const result = await response;
  const body = await chatReply(result);
  assert.equal(result.status(), 200, JSON.stringify(body));
  assert.equal(body.mode, 'library_tools');
  assert.ok(body.reply?.trim(), 'The supervisor returned an empty reply');
  assert.ok(body.trace?.some(item => item.skill === 'match_group'), 'The exact matcher was not used');
  assert.equal(body.observations.at(-1).result.candidate_count, 5);
  await page.locator('.chat-answer').waitFor();
  await page.getByRole('textbox', { name: 'Chat message' }).fill('What does this MT model represent? Answer in one sentence.');
  const modelResponse = page.waitForResponse(value => value.url().endsWith('/api/chat/message/stream'), { timeout: 240_000 });
  await page.getByRole('button', { name: 'Send message' }).click();
  const modelResult = await modelResponse;
  const modelBody = await chatReply(modelResult);
  assert.equal(modelResult.status(), 200, JSON.stringify(modelBody));
  assert.equal(modelBody.mode, 'model');
  assert.ok(modelBody.reply?.trim(), 'The model returned an empty reply');
  console.log(JSON.stringify({ provider: status.provider, model: status.model, match_count: body.observations.at(-1).result.candidate_count,
    model_reply: modelBody.reply, model_skills: modelBody.trace.map(item => item.skill) }));
} finally {
  await browser.close();
}
