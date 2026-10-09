import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(process.argv[2] || 'http://127.0.0.1:3032/');
  await page.locator('.library-model-workspace').waitFor();
  const workspace = await page.evaluate(async () =>
    fetch('/api/library/workspace?path=' + encodeURIComponent('User Library/DescriptorReview/ThreeSectionWing.mt')).then(response => response.json()),
  );
  assert.equal(workspace.recipe.composites?.length || 0, 0, 'fixture should exercise a non-composite recipe');
  await page.locator('.react-flow__node').first().waitFor();
  const rootId = await page.locator('.react-flow__node').evaluateAll(nodes =>
    nodes.find(node => node.textContent?.includes('Root Leading'))?.dataset.id,
  );
  assert.ok(rootId, 'Root Leading should be present in the graph');

  const visibleMethods = page.locator('.react-flow__node:visible .recipe-node.method');
  assert.equal(await visibleMethods.count(), 0, 'method boxes should be folded into produced objects');

  const root = page.locator(`.react-flow__node[data-id="${rootId}"]`);
  assert.match(await root.locator('.node-label').innerText(), /PointXYZ/);
  assert.match(await root.locator('.main-output-row').innerText(), /Root Leading/i);
  assert.match(await root.locator('.main-output-row').innerText(), /Point/);
  assert.equal(await root.locator('.main-output-row .react-flow__handle[data-handleid="object-output"]').count(), 1);
  assert.equal(await root.locator('.react-flow__handle[data-handleid="object-input"]').count(), 0);
  assert.equal(await root.locator('.react-flow__handle[data-handleid="value:x"]').count(), 1);
  assert.ok(await page.locator('.react-flow__node:visible .recipe-node.object:not(.constructed)').count() > 0,
    'imported geometry should remain descriptive objects');

  await root.click();
  await page.getByTitle('Copy selected nodes (Ctrl+C)').click();
  await page.getByText(/Copied 1 object\(s\) and 1 complete method fragment\(s\)/).waitFor();

  await page.getByRole('tab', { name: 'Structure' }).click();
  assert.equal(await page.locator('.structure-list h3').filter({ hasText: 'Methods' }).count(), 0);
  assert.equal(await page.locator('.structure-list h3').filter({ hasText: 'Geometry' }).count(), 1);
  assert.ok(await page.locator('.structure-list button').filter({ hasText: 'PointXYZ · Root Leading' }).count() > 0);

  console.log('Unified geometry nodes: folded presentation, typed ports, and complete copy passed');
} finally {
  await browser.close();
}
