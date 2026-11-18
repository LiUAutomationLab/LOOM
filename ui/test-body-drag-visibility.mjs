import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  page.setDefaultTimeout(45000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(process.env.STUDIO_URL || 'http://127.0.0.1:3031/');
  await page.getByRole('textbox', { name: 'Search library' }).fill('WingRib');
  await page.locator('.library-entry').filter({ hasText: 'WingRib' }).first().click();
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  const graph = page.getByRole('region', { name: 'MT body graph' });
  const nodes = graph.locator('.react-flow__node');
  const viewport = graph.locator('.react-flow__viewport');
  const visible = () => nodes.evaluateAll(rows => rows.every(node =>
    getComputedStyle(node).visibility === 'visible' &&
    !node.style.transform.includes('NaN') &&
    node.getBoundingClientRect().width > 0));
  for (const view of ['Holistic view', 'Implementation view', 'Holistic view', 'Implementation view']) {
    await graph.getByRole('button', { name: view, exact: true }).click();
    await page.waitForFunction(() => {
      const nodes = [...document.querySelectorAll('.mt-body-graph .react-flow__node')];
      return nodes.length > 0 && nodes.every(node => getComputedStyle(node).visibility === 'visible');
    });
    await page.evaluate(() => new Promise(resolve => {
      let frames = 4;
      const next = () => --frames ? requestAnimationFrame(next) : resolve();
      requestAnimationFrame(next);
    }));
    const count = await nodes.count();
    const node = nodes.nth(1);
    await page.waitForFunction(() => [...document.querySelectorAll('.mt-body-graph .react-flow__node')]
      .every(node => node.classList.contains('draggable')));
    const start = await node.boundingBox();
    assert.ok(start);
    const previousViewport = await viewport.getAttribute('style');
    const previousTransform = await node.getAttribute('style');
    const previousEdges = await graph.locator('.react-flow__edge-path').count();
    const x = start.x + start.width / 2;
    const y = start.y + 18;
    await page.mouse.move(x, y);
    await page.mouse.down();
    for (let step = 1; step <= 18; step++) {
      await page.mouse.move(x + step * 1.5, y + step);
      assert.equal(await visible(), true, `${view}: a node disappeared during drag step ${step}`);
    }
    await page.mouse.up();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    assert.equal(await visible(), true, `${view}: nodes disappeared after release`);
    assert.equal(await nodes.count(), count);
    assert.equal(await graph.locator('.react-flow__edge-path').count(), previousEdges, `${view}: connections disappeared`);
    assert.notEqual(await node.getAttribute('style'), previousTransform, `${view}: node did not move`);
    assert.equal(await viewport.getAttribute('style'), previousViewport, `${view}: dragging changed the viewport`);
  }
  assert.deepEqual(errors, []);
  console.log('Both graph views keep nodes visible during dragging and preserve the viewport.');
} finally {
  await browser.close();
}
