import { openModel, startStudio } from './test-helpers.mjs';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

const studio = await startStudio();   // a throwaway Studio with the retired projects these tests open (DescriptorReview, ...)
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(studio.base);
  // The Studio opens on the Start page and a model opens in 3D: open the retired wing and switch to the Node modeller.
  await openModel(page, 'User Library/DescriptorReview/ThreeSectionWing.mt');
  await page.locator('.lens-switch button').filter({ hasText: 'Nodes' }).click();
  await page.locator('.recipe-canvas').waitFor({ timeout: 90000 });
  const workspace = await page.evaluate(async () =>
    fetch('/api/library/workspace?path=' + encodeURIComponent('User Library/DescriptorReview/ThreeSectionWing.mt')).then(response => response.json()),
  );
  assert.equal(workspace.recipe.composites?.length || 0, 0, 'fixture should exercise a non-composite recipe');
  await page.locator('.recipe-canvas .react-flow__node').first().waitFor({ timeout: 90000 });
  // A node's card no longer prints the object's name (head: the method, main output row: the output port); the graph's
  // focus list names each object, so Root Leading is found through it.
  const rootId = await page.getByLabel('Graph focus').locator('option').evaluateAll(options =>
    options.find(option => option.textContent === 'Root Leading')?.value,
  );
  assert.ok(rootId, 'Root Leading should be present in the graph');

  const visibleMethods = page.locator('.react-flow__node:visible .recipe-node.method');
  assert.equal(await visibleMethods.count(), 0, 'method boxes should be folded into produced objects');

  const root = page.locator(`.react-flow__node[data-id="${rootId}"]`);
  await root.waitFor();
  assert.match(await root.locator('.node-label').innerText(), /PointXYZ/);
  assert.match(await root.locator('.main-output-row').innerText(), /^point\s+Point$/);
  assert.equal(await root.locator('.main-output-row .react-flow__handle[data-handleid="object-output"]').count(), 1);
  assert.equal(await root.locator('.react-flow__handle[data-handleid="object-input"]').count(), 0);
  assert.equal(await root.locator('.react-flow__handle[data-handleid="value:x"]').count(), 1);
  assert.ok(await page.locator('.react-flow__node:visible .recipe-node.object:not(.constructed)').count() > 0,
    'imported geometry should remain descriptive objects');

  await root.click();
  await page.getByTitle('Copy selected nodes (Ctrl+C)').click();
  await page.getByText(/Copied 1 object\(s\) and 1 complete method fragment\(s\)/).waitFor();

  // the Structure tab was taken out of the side panel (2026-12-05); the Browser lists the same objects

  console.log('Unified geometry nodes: folded presentation, typed ports, and complete copy passed');
} finally {
  await browser.close();
  studio.stop();
}
