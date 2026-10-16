import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3035/';
const sourcePath = '../model_library/User Library/DescriptorReview/RibFrameRectangles.mt';
const saved = await fs.readFile(sourcePath, 'utf8');
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});
try {
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 } });
  page.setDefaultTimeout(90000);
  await page.goto(base);
  await page.getByRole('button', { name: 'RibFrameRectangles', exact: true }).click();
  await page.getByRole('button', { name: '3D', exact: true }).click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Can you insert a RectangleProfile2 in front of Rib 7?');
  const sent = page.waitForResponse(response => response.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Send message' }).click();
  const answer = await (await sent).json();
  assert.equal(answer.observations.at(-1).skill, 'plan_construction');
  assert.equal(answer.observations.at(-1).result.suggestion.alias, 'rib7');
  assert.ok(!answer.reply.includes('ds_reuse'));
  const fields = page.locator('.chat-construction-fields');
  await fields.getByLabel('ox', { exact: true }).fill('configuration.length * 7.5 / 6.0');
  const previewed = page.waitForResponse(response => response.url().endsWith('/api/construction/preview'));
  await page.getByRole('button', { name: 'Preview new instance' }).click();
  const previewResponse = await previewed;
  const plan = await previewResponse.json();
  assert.equal(previewResponse.status(), 200, JSON.stringify(plan));
  assert.ok(plan.block.includes('ox = configuration.length * 7.5 / 6.0;'));
  assert.equal(await fs.readFile(sourcePath, 'utf8'), saved);
  await page.getByRole('button', { name: 'Add to MT draft' }).click();
  await page.waitForFunction(() => document.querySelector('textarea[aria-label="Current model MT source"]')?.value.includes('module Geometry.Profiles.RectangleProfile2 rib7'));
  const source = await page.getByRole('textbox', { name: 'Current model MT source' }).inputValue();
  assert.ok(source.includes('ox = configuration.length * 7.5 / 6.0;'));
  assert.equal(await fs.readFile(sourcePath, 'utf8'), saved);
  console.log(JSON.stringify({ alias: plan.new_symbol, addedPoints: plan.verification.added_points,
    addedLines: plan.verification.added_lines, savedSourceUnchanged: true }));
} finally {
  await browser.close();
}
