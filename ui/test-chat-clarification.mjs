import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { openByName, startStudio, repo, chatIsReady, chatReply, chatAction } from './test-helpers.mjs';

const studio = await startStudio();
const base = studio.base;
// The scenario needs the wall before any geometry was replaced (the retired model has already been rewritten).
await fs.copyFile(path.join(repo, 'tests', 'fixtures', 'StraightWall.unreplaced.mt'), path.join(studio.library, 'User Library', 'DescriptorReview', 'StraightWall.mt'));
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const browser = await chromium.launch({ executablePath, headless: true });

try {
  const page = await browser.newPage({ viewport: { width: 1590, height: 900 } });
  page.setDefaultTimeout(60_000);
  await page.goto(base);
  await openByName(page, 'StraightWall');
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(chatIsReady);

  const question = 'can we use RectangleProfile2 instead of some of other geometries in this model?';
  await page.getByRole('textbox', { name: 'Chat message' }).fill(question);
  const firstResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message/stream'));
  await page.getByRole('button', { name: 'Send message' }).click();
  const first = await chatReply(await firstResponse);
  assert.equal(first.mode, 'library_tools');
  assert.equal(first.observations.at(-1).skill, 'clarify_geometry');
  assert.equal(first.observations.at(-1).result.selected, null);
  assert.equal(first.observations.at(-1).result.requested_operation, 'replace_existing');

  const review = page.getByRole('button', { name: 'Review selected geometry' }).first();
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
    .some(button => button.textContent?.includes('Review selected geometry') && !button.disabled));
  assert.equal(await review.isEnabled(), true);
  const secondResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message/stream'));
  await review.click();
  const second = await chatReply(await secondResponse);
  assert.equal(second.mode, 'library_tools');
  assert.equal(second.observations.at(-1).skill, 'trace_geometry_completion');
  assert.deepEqual(second.observations.at(-1).result.selected_symbols,
    ['geometry.bottom01', 'geometry.bottom12']);
  assert.equal(second.observations.at(-1).result.candidate_count, 1);
  assert.equal(second.observations.at(-1).result.selection_status, 'incomplete');
  assert.equal(second.observations.at(-1).result.source_changed, false);
  await page.getByRole('button', { name: 'Select all loop members' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-selected-list li').length === 8);
  await page.waitForFunction(() => [...document.querySelectorAll('.chat-completion [role="status"]')]
    .some(item => item.textContent?.includes('8 loop members selected for review')));
  assert(await page.locator('.kg-current-node.kg-review-selected').count() > 0,
    'The current-MT knowledge graph should mark reviewed loop members');
  const completeResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message/stream'));
  await review.click();
  const complete = await chatReply(await completeResponse);
  assert.equal(complete.observations.at(-1).result.selection_status, 'complete');
  await page.waitForFunction(() => [...document.querySelectorAll('.chat-completion')].at(-1)?.textContent?.includes('No boundary members are missing.'));
  assert.equal(await page.locator('.chat-completion').last().getByRole('button', { name: 'Select all loop members' }).count(), 0);

  await page.locator('.lens-switch button[data-view="three"]').click();
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.reviewObjectIds?.split(',').length === 8);
  await page.getByRole('combobox', { name: 'Selected geometry object' }).selectOption('wall_reference_line');
  await page.waitForFunction(() => document.querySelector('.chat-selected-list')?.textContent?.includes('geometry.referenceLine'));
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  await page.waitForFunction(() => document.querySelectorAll('.react-flow__node.recipe-review-selected').length > 0);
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
  const partialResponse = page.waitForResponse(response => response.url().endsWith('/api/chat/message/stream'));
  await review.click();
  const partial = await chatReply(await partialResponse);
  const loop = partial.observations.at(-1).result.candidates[0];
  assert.equal(partial.observations.at(-1).result.selection_status, 'mixed');
  assert.deepEqual(loop.missing_lines, ['geometry.bottom01']);
  assert.deepEqual(loop.outside_selection, ['geometry.referenceLine']);
  await page.waitForFunction(() => [...document.querySelectorAll('.chat-completion')].at(-1)?.textContent?.includes('Outside this loop: referenceLine'));
  await page.getByRole('button', { name: 'Select all loop members' }).last().click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-selected-list li').length === 8);
  const completed = await page.locator('.chat-selected-list li small').allTextContents();
  assert(completed.some(value => value.includes('geometry.bottom01')));
  assert(!completed.some(value => value.includes('geometry.referenceLine')));
  const previewResponse = page.waitForResponse(response => response.url().endsWith('/api/profile-replacement/preview'));
  await page.getByRole('button', { name: 'Preview RectangleProfile2 replacement' }).last().click();
  const proposal = await (await previewResponse).json();
  assert.equal(proposal.method, 'Geometry.Profiles.RectangleProfile2');
  assert.equal(proposal.plane, 'XZ');
  assert.equal(proposal.verification.wireframe_equal, true);
  assert.equal(proposal.removed_symbols.length, 4);
  const plan = page.getByRole('region', { name: 'RectangleProfile2 replacement preview' });
  await plan.waitFor();
  await plan.getByText('Reconnect the assembly').hover();
  await page.waitForFunction(() => document.querySelector('.kg-plan-status')?.textContent?.includes('Reconnect the assembly'));
  await plan.getByText('Add RectangleProfile2').hover();
  await page.waitForFunction(() => document.querySelector('.kg-plan-status')?.textContent?.includes('Add RectangleProfile2'));
  await page.locator('.lens-switch button[data-view="three"]').click();
  await plan.getByText('Remove redundant lines').hover();
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.planLineCount === '4');
  await plan.getByRole('button', { name: 'Add verified replacement to MT draft' }).click();
  await page.waitForFunction(() => document.querySelector('.status-state')?.textContent?.includes('Modified'));
  await page.getByRole('button', { name: 'Code', exact: true }).click();
  await page.waitForFunction(() => document.querySelector('textarea[aria-label="Current model MT source"]')?.value?.includes('rectangleProfile_reuse_1'));
  assert.equal(await page.getByRole('textbox', { name: 'Current model MT source' }).inputValue(), proposal.proposed_source);
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  await page.locator('.react-flow__node').filter({ hasText: 'RectangleProfile2' }).first().waitFor();
  await page.locator('.lens-switch button[data-view="three"]').click();
  await page.waitForFunction(() => document.querySelector('.three-scene')?.dataset.reviewObjectIds === '');
  await page.getByRole('combobox', { name: 'Selected geometry object' }).selectOption('wall_axis_end');
  assert.equal(await page.locator('.three-scene').getAttribute('data-review-object-ids'), '');
  console.log('StraightWall selection, verified profile replacement preview, KG focus, and MT draft passed.');
} finally {
  await browser.close();
  studio.stop();
}
