import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openByName, startStudio, chatIsReady, chatReply, chatAction } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const browser = await chromium.launch({ executablePath, headless: true });

try {
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 } });
  page.setDefaultTimeout(60000);
  await page.goto(base);
  await openByName(page, 'RibFrameRectangles');
  await page.locator('.lens-switch button[data-view="three"]').click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(chatIsReady);
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Can ds be reused between the other ribs?');
  const reply = page.waitForResponse(response => response.url().endsWith('/api/chat/message/stream'));
  await page.getByRole('button', { name: 'Send message' }).click();
  const answered = await reply;
  assert.equal(answered.status(), 200);
  const match = (await chatReply(answered)).observations.find(item => item.skill === 'match_group').result;
  const answer = await page.locator('.chat-answer').last().innerText();
  assert.match(answer, /ds is already used between rib5 and rib6/);
  assert.match(answer, /replace \d+ direct line declarations with \d+ ds instances/);
  assert.equal(await page.locator('.chat-answer .chat-raw').count(), 0);
  assert.equal(await page.locator('.chat-answer .chat-match').count(), match.candidate_count);
  assert.equal(await page.locator('.chat-existing > div').count(), match.existing_instances.length);
  await page.screenshot({ path: '../output/reuse-chat-answer.png' });
  const previewResponse = page.waitForResponse(response => response.url().endsWith('/api/reuse/preview'));
  await page.getByRole('button', { name: 'Preview plan' }).first().click();
  const preview = await previewResponse;
  assert.equal(preview.status(), 200, JSON.stringify(await preview.json()));
  const plan = await preview.json();
  assert.equal(plan.steps.length, 5);
  assert.equal(plan.verification.wireframe_equal, true);
  assert.equal(await page.getByRole('button', { name: 'Apply verified plan' }).isEnabled(), true);
  await page.getByRole('button', { name: /4 Remove redundant rails/ }).hover();
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.planStep === 'remove');
  assert.equal((await page.locator('.three-scene').getAttribute('data-plan-geometry-ids')).split(',').length, 4);
  assert.equal(await page.locator('.three-scene').getAttribute('data-plan-line-count'), '4');
  await page.waitForTimeout(350);
  await page.screenshot({ path: '../output/reuse-plan-3d.png' });
  await page.getByRole('button', { name: /4 Remove redundant rails/ }).click();
  await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
  await page.waitForFunction(() => document.querySelector('.kg-plan-status')?.textContent.includes('Remove redundant rails'));
  await page.waitForFunction(() => document.querySelectorAll('.kg-current-instance').length > 4);
  await page.waitForTimeout(450);
  await page.screenshot({ path: '../output/reuse-plan-kg.png' });
  assert.ok(await page.locator('.kg-plan-affected.plan-remove').count() >= 4);
  assert.ok(await page.locator('.kg-current-plan').count() === 1);
  assert.equal(await page.locator('.kg-current-plan-output').count(), 4);
  console.log(JSON.stringify({ plan: plan.candidate_id, steps: plan.steps.length,
    highlighted: await page.locator('.kg-plan-affected.plan-remove').count(), parameter_cases: plan.verification.parameter_cases }));
} finally {
  await browser.close();
  studio.stop();
}
