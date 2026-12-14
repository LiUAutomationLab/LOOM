import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

// a throwaway Studio with the retired DescriptorReview models (ThreeSectionWing, RibFrameRectangles) these tests open
const studio = await startStudio();
const base = studio.base;
test.after(() => studio.stop());
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

// search the All network for a method and open its group and category until the method's node shows
async function openMethod(page, name) {
  await page.getByRole('textbox', { name: 'Search library classes' }).fill(name);
  const method = page.locator('.kg-network-method').filter({ hasText: name });
  const opened = new Set();
  for (let round = 0; round < 6 && !await method.count(); round++) {
    await page.waitForTimeout(800);   // the nodes glide into place and the view fits them
    if (await method.count()) break;
    const cluster = (await page.locator('.kg-library-group, .kg-library-category').all());
    for (const node of cluster) {
      const label = await node.getAttribute('aria-label');
      if (opened.has(label)) continue;
      opened.add(label);
      await node.click();
      break;
    }
  }
  await method.waitFor();
  return method;
}

test('method signatures show declared ports, reached through the grouped network', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await openModel(page);   // the view buttons show once a model is open
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.locator('.kg-explorer').waitFor({ timeout: 120000 });   // a fresh Studio reads and builds the model first; the graph shows after
    assert.equal(await page.getByRole('button', { name: 'Current MT' }).getAttribute('aria-pressed'), 'true');
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.getByRole('button', { name: 'Network', exact: true }).click();
    await page.locator('.kg-library-group').first().waitFor();
    // The All network groups the library (since ec4605ba): a search shows the groups that hold the match, and opening the group,
    // then its category, shows the method itself.
    const method = await openMethod(page, 'PointXYZ');
    assert.equal(await method.count(), 1);
    assert.match(await page.locator('.kg-network-canvas').getAttribute('class'), /kg-zoom-(overview|context|detail|ports)/);
    await method.click();
    await page.getByRole('button', { name: 'Inspect method inputs and outputs' }).click();
    await page.locator('.kg-method-canvas .kg-signature-node').first().waitFor();
    assert.equal(await page.locator('.kg-signature-input').count(), 3);
    assert.equal(await page.locator('.kg-signature-output').count(), 1);
    assert.equal(await page.locator('.kg-method-canvas .react-flow__edge-path[d]').count(), 4);
    assert.deepEqual(await page.locator('.kg-signature-input strong').allTextContents(), ['x', 'y', 'z']);
    assert.match(await page.locator('.kg-signature-output').textContent(), /Point/);
    await page.getByRole('button', { name: 'Back to network' }).click();

    await (await openMethod(page, 'TwoPointLine')).click();
    await page.getByRole('button', { name: 'Inspect method inputs and outputs' }).click();
    assert.deepEqual(await page.locator('.kg-signature-geometry strong').allTextContents(), ['startPoint', 'endPoint']);
    assert.match(await page.locator('.kg-signature-output').textContent(), /Line/);
    await page.getByRole('button', { name: 'Back to network' }).click();

    await (await openMethod(page, 'CrossSectionGenerator')).click();
    await page.getByRole('button', { name: 'Inspect method inputs and outputs' }).click();
    assert.equal(await page.locator('.kg-signature-output').count(), 2);
    assert.match(await page.locator('.kg-signature-output').last().textContent(), /transformedPlane/);
  } finally {
    await browser.close();
  }
});

test('Current MT opens the file and drills from aggregate sections to instances', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await openModel(page, 'User Library/DescriptorReview/ThreeSectionWing.mt');
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.locator('.kg-explorer').waitFor({ timeout: 120000 });   // a fresh Studio reads and builds the model first; the graph shows after
    assert.equal(await page.getByRole('button', { name: 'Current MT' }).getAttribute('aria-pressed'), 'true');
    await page.locator('.react-flow__node.kg-current-file').waitFor();
    assert.match(await page.locator('.react-flow__node.kg-current-file').textContent(), /ThreeSectionWing/);
    assert.equal(await page.locator('.react-flow__node.kg-current-project').count(), 0);
    await page.locator('.react-flow__node.kg-current-section').first().waitFor();   // the sections and their links arrive a moment after the file
    await page.locator('.kg-current-dependency').first().waitFor({ state: 'attached' });
    assert.ok(await page.locator('.react-flow__node.kg-current-section').count() > 0);
    assert.equal(await page.locator('.react-flow__node.kg-current-instance').count(), 0);
    assert.ok(await page.locator('.kg-current-dependency').count() > 0, 'dependency counts are visible between collapsed sections');
    await page.locator('.react-flow__node.kg-current-section').filter({ hasText: 'Geometry' }).click();
    await page.locator('.react-flow__node.kg-current-aggregate').filter({ hasText: 'Point' }).first().click();
    await page.waitForFunction(() => document.querySelectorAll('.react-flow__node.kg-current-instance').length > 0);
    assert.ok(await page.locator('.react-flow__node.kg-current-instance').count() <= 9);
    assert.equal(await page.locator('.kg-network-type').count(), 0);
    // the instances glide out for 520 ms; then the view brings the opened group and all its instances into view
    const outside = () => page.locator('.react-flow__node.kg-current-instance').evaluateAll(nodes => {
      const canvas = document.querySelector('.kg-current-canvas').getBoundingClientRect();
      return nodes.filter(node => { const box = node.getBoundingClientRect();
        return box.left < canvas.left || box.right > canvas.right || box.top < canvas.top || box.bottom > canvas.bottom; }).length;
    });
    for (let waited = 0; waited < 4000 && await outside(); waited += 200) await page.waitForTimeout(200);
    assert.equal(await outside(), 0, 'every opened instance is in view');
    await page.waitForTimeout(300);   // the pan glides for 220 ms
    await page.locator('.react-flow__node.kg-current-instance').first().dispatchEvent('click');   // zoomed out to show them all, nodes can overlap: click this one itself
    await page.getByRole('button', { name: /Expand neighbors/ }).click();
    assert.ok(await page.locator('.react-flow__node.kg-current-instance').count() >= 1);
    await page.getByRole('button', { name: 'Focus' }).click();
    assert.equal(await page.locator('.react-flow__node.kg-current-section').count(), 0, 'focus isolates one-hop instances');
    await page.getByRole('button', { name: 'Exit focus' }).click();
    await page.getByRole('button', { name: 'Reset exploration' }).click();
    assert.equal(await page.locator('.react-flow__node.kg-current-instance').count(), 0);
    await page.getByRole('button', { name: 'Project overview' }).click();
    await page.locator('.react-flow__node.kg-current-project').waitFor();
    await page.locator('.react-flow__node.kg-current-file').filter({ hasText: 'RibFrameRectangles' }).click({ force: true });
    await page.locator('.kg-current-loading').waitFor({ state: 'hidden' });
    await page.getByRole('textbox', { name: 'Search MT instances' }).fill('rib0');
    await page.locator('.kg-current-results button').first().click();
    await page.locator('.react-flow__node.kg-current-instance.kg-current-selected').waitFor();
    for (let index = 0; index < 5; index++) await page.locator('.react-flow__controls-zoomin').click();
    await page.waitForFunction(() => document.querySelectorAll('.kg-current-port-input').length > 0);
    assert.ok(await page.locator('.kg-current-port-output').count() > 0);
  } finally {
    await browser.close();
  }
});

test('Current MT instance view remains usable in a narrow viewport', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    await page.goto(base);
    await openModel(page);   // the view buttons show once a model is open
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.locator('.kg-explorer').waitFor({ timeout: 120000 });   // a fresh Studio reads and builds the model first; the graph shows after
    await page.locator('.react-flow__node.kg-current-file').waitFor();
    const geometry = await page.locator('.kg-canvas').evaluate(element => {
      const canvas = element.getBoundingClientRect();
      const controls = element.querySelector('.react-flow__controls').getBoundingClientRect();
      return { width: canvas.width, height: canvas.height, controlsVisible: controls.right <= canvas.right && controls.bottom <= canvas.bottom };
    });
    assert.ok(geometry.width > 200 && geometry.height > 120);
    assert.ok(geometry.controlsVisible, 'zoom controls should remain inside the graph canvas');
    assert.equal(await page.getByRole('button', { name: 'Current MT' }).getAttribute('aria-pressed'), 'true');
  } finally {
    await browser.close();
  }
});

test('search reveals a rail inside the aggregated RibFrameRectangles graph', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await openModel(page, 'User Library/DescriptorReview/RibFrameRectangles.mt');
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.locator('.kg-explorer').waitFor({ timeout: 120000 });   // a fresh Studio reads and builds the model first; the graph shows after
    await page.locator('.react-flow__node.kg-current-file').waitFor();
    assert.equal(await page.locator('.react-flow__node.kg-current-project').count(), 0);
    assert.match(await page.locator('.react-flow__node.kg-current-file').textContent(), /RibFrameRectangles/);
    await page.getByRole('textbox', { name: 'Search MT instances' }).fill('rail1_baseRight');
    await page.locator('.kg-current-results button').first().click();
    await page.locator('.react-flow__node.kg-current-instance.kg-current-selected').waitFor();
    // the reveal waits for the nodes to glide into place, then frames the rail
    const inside = () => page.evaluate(() => {
      const node = [...document.querySelectorAll('.react-flow__node.kg-current-instance')].find(item => item.textContent.includes('rail1_baseRight'));
      const canvas = document.querySelector('.kg-current-canvas');
      if (!node || !canvas) return false;
      const a = node.getBoundingClientRect(), b = canvas.getBoundingClientRect();
      return a.left >= b.left && a.right <= b.right && a.top >= b.top && a.bottom <= b.bottom;
    });
    for (let waited = 0; waited < 5000 && !await inside(); waited += 200) await page.waitForTimeout(200);
    const railPosition = await page.evaluate(() => {
      const node = [...document.querySelectorAll('.react-flow__node.kg-current-instance')]
        .find(item => item.textContent.includes('rail1_baseRight'));
      const canvas = document.querySelector('.kg-current-canvas');
      if (!node || !canvas) return null;
      const bounds = node.getBoundingClientRect(), viewport = canvas.getBoundingClientRect();
      return { node: { left: bounds.left, right: bounds.right, top: bounds.top, bottom: bounds.bottom },
        canvas: { left: viewport.left, right: viewport.right, top: viewport.top, bottom: viewport.bottom } };
    });
    assert.ok(railPosition, 'rail1_baseRight should be revealed by search');
    assert.ok(railPosition.node.left >= railPosition.canvas.left && railPosition.node.right <= railPosition.canvas.right &&
      railPosition.node.top >= railPosition.canvas.top && railPosition.node.bottom <= railPosition.canvas.bottom,
    `rail1_baseRight should be fully in the viewport: ${JSON.stringify(railPosition)}`);
    assert.equal(await page.locator('.react-flow__node.kg-current-instance').filter({ hasText: 'rail1_baseRight' }).count(), 1);
  } finally {
    await browser.close();
  }
});
