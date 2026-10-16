import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { chromium } from 'playwright-core';

const repo = path.resolve('..');
const temporary = await fs.mkdtemp(path.join(os.tmpdir(), 'mt-reuse-ui-'));
const libraryRoot = path.join(temporary, 'model_library');
await fs.cp(path.join(repo, 'model_library'), libraryRoot, { recursive: true });
await fs.copyFile(path.join(repo, 'tests', 'fixtures', 'RibFrameRectangles.unreused.mt'),
  path.join(libraryRoot, 'User Library', 'DescriptorReview', 'RibFrameRectangles.mt'));
const port = 3097;
const server = spawn(path.join(repo, '.venv', 'Scripts', 'python.exe'),
  ['studio_server.py', '--port', String(port), '--library-root', libraryRoot],
  { cwd: repo, windowsHide: true, stdio: 'ignore' });
let browser;
try {
  for (let attempt = 0; attempt < 120; attempt += 1) {
    try {
      const response = await fetch('http://127.0.0.1:' + port + '/api/chat/status');
      if (response.ok) break;
    } catch {}
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
  });
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 } });
  page.setDefaultTimeout(60000);
  page.on('dialog', dialog => dialog.accept());
  await page.goto('http://127.0.0.1:' + port + '/');
  await page.getByRole('button', { name: 'RibFrameRectangles', exact: true }).click();
  await page.getByRole('button', { name: '3D', exact: true }).click();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Can ds be reused between the other ribs?');
  const sent = page.waitForResponse(response => response.url().endsWith('/api/chat/message'));
  await page.getByRole('button', { name: 'Send message' }).click();
  assert.equal((await sent).status(), 200);
  const previewed = page.waitForResponse(response => response.url().endsWith('/api/reuse/preview'));
  await page.getByRole('button', { name: 'Preview plan' }).first().click();
  const preview = await previewed;
  assert.equal(preview.status(), 200);
  const alias = (await preview.json()).candidate_id;
  const applied = page.waitForResponse(response => response.url().endsWith('/api/reuse/apply'));
  await page.getByRole('button', { name: 'Apply verified plan' }).click();
  const response = await applied;
  assert.equal(response.status(), 200);
  const appliedData = await response.json();
  await page.waitForFunction(() => document.querySelectorAll('.chat-answer').length >= 2 &&
    !document.querySelector('.chat-actions button')?.disabled);
  await page.waitForFunction(() => {
    const viewport = document.querySelector('.chat-messages');
    const answer = [...viewport.querySelectorAll('.chat-turn .chat-answer')].at(-1);
    return answer && answer.getBoundingClientRect().top >= viewport.getBoundingClientRect().top - 2 &&
      answer.getBoundingClientRect().top < viewport.getBoundingClientRect().bottom;
  });
  const state = await page.evaluate(() => ({
    pending: Boolean(document.querySelector('.chat-progress')),
    contextError: document.querySelector('.chat-context .chat-error')?.textContent || '',
    planError: document.querySelector('.chat-composer .chat-error')?.textContent || '',
    warnings: [...document.querySelectorAll('.workspace-warnings')].map(node => node.textContent),
    actions: [...document.querySelectorAll('.chat-actions button')].map(node => ({ text: node.textContent, disabled: node.disabled })),
    undo: document.querySelector('.chat-undo')?.textContent || '',
    latestAnswer: [...document.querySelectorAll('.chat-answer')].at(-1)?.textContent?.slice(0, 260) || '',
  }));
  await page.getByRole('button', { name: 'Nodes', exact: true }).click();
  await page.waitForFunction(() => document.querySelector('select[aria-label="Graph focus"]')?.value !== '');
  const focus = await page.getByRole('combobox', { name: 'Graph focus' }).inputValue();
  const focusedNodes = await page.locator('.react-flow__node:visible').count();
  await page.getByRole('button', { name: 'Source', exact: true }).last().click();
  const source = await page.getByRole('textbox', { name: 'Current model MT source' }).inputValue();
  const selection = await page.getByRole('textbox', { name: 'Current model MT source' }).evaluate(node =>
    node.value.slice(node.selectionStart, node.selectionEnd));
  await page.getByRole('button', { name: 'MT source', exact: true }).first().click();
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  await page.waitForTimeout(1000);
  const nodes = await page.locator('.react-flow__node').allTextContents();
  const workspace = appliedData.workspace;
  assert.equal(state.pending, false);
  assert.equal(state.contextError, '');
  assert.equal(state.planError, '');
  assert.ok(state.actions.every(action => !action.disabled));
  assert.match(state.latestAnswer, new RegExp(alias));
  assert.ok(source.includes(alias));
  assert.equal(focus, workspace.recipe.objects.find(object => object.label === alias)?.id);
  assert.ok(focusedNodes > 0);
  assert.ok(selection.includes(alias));
  assert.ok(nodes.some(node => node.includes(alias)));
  console.log(JSON.stringify({ alias, chatRefreshed: true, focusedNodes, sourceSelection: selection }));
  await page.screenshot({ path: '../output/applied-reuse-flow.png' });
} finally {
  await browser?.close();
  server.kill();
  await new Promise(resolve => server.once('exit', resolve));
  if (path.resolve(temporary).startsWith(path.resolve(os.tmpdir()) + path.sep)) {
    await fs.rm(temporary, { recursive: true, force: true });
  }
}
