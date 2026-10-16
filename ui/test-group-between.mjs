import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3047/';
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
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Insert a RectangleProfile2 after Rib 7');
  await page.getByRole('button', { name: 'Send message' }).click();
  await page.getByRole('button', { name: 'Preview new instance' }).click();
  await page.getByRole('button', { name: 'Add to MT draft' }).click();
  await page.waitForFunction(() => document.querySelector('textarea[aria-label="Current model MT source"]')?.value.includes('module Geometry.Profiles.RectangleProfile2 rib7'));
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Could you put a ds mt between Rib 7 and Rib 8?');
  await page.waitForFunction(() => !document.querySelector('.chat-composer button[aria-label="Send message"]')?.disabled);
  const [sent] = await Promise.all([
    page.waitForResponse(response => response.url().endsWith('/api/chat/message')),
    page.getByRole('button', { name: 'Send message' }).click(),
  ]);
  const answer = await sent.json();
  assert.equal(answer.observations.at(-1).skill, 'plan_construction');
  assert.deepEqual(answer.observations.at(-1).result.group_between.providers, ['geometry.rib6', 'geometry.rib7']);
  assert.ok(!answer.reply.includes('Several objects match'));
  const previewed = page.waitForResponse(response => response.url().endsWith('/api/construction/group-between/preview'));
  await page.getByRole('button', { name: 'Preview group between ribs' }).click();
  const response = await previewed;
  const plan = await response.json();
  assert.equal(response.status(), 200, JSON.stringify(plan));
  assert.equal(plan.verification.added_lines, 4);
  assert.ok(plan.assembly_membership_added);
  await page.getByRole('button', { name: 'Add to MT draft' }).last().click();
  await page.waitForFunction(() => document.querySelector('textarea[aria-label="Current model MT source"]')?.value.includes('module DescriptorReview.library.ds ds_reuse_2'));
  assert.ok((await page.locator('.toast.success').textContent()).includes('ds_reuse_2 added'));
  const source = await page.getByRole('textbox', { name: 'Current model MT source' }).inputValue();
  assert.ok(source.includes('geometry.rib7.baseLeft'));
  assert.ok(source.includes('geometry.ds_reuse_2.rail5_baseLeft'));
  assert.equal(await fs.readFile(sourcePath, 'utf8'), saved);
  console.log(JSON.stringify({ group: plan.new_symbol, addedLines: plan.verification.added_lines,
    assemblyMembers: plan.assembly_members_added.length, savedSourceUnchanged: true }));
} finally {
  await browser.close();
}
