import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('method signatures show declared ports and network labels follow zoom', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    assert.equal(await page.getByRole('button', { name: 'Current MT' }).getAttribute('aria-pressed'), 'true');
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.getByRole('button', { name: 'Network', exact: true }).click();
    await page.getByRole('textbox', { name: 'Search library classes' }).fill('PointXYZ');
    const method = page.locator('.kg-network-method');
    await method.waitFor();
    assert.equal(await method.count(), 1);

    const canvas = page.locator('.kg-network-canvas');
    await page.waitForTimeout(300);
    assert.match(await canvas.getAttribute('class'), /kg-zoom-(overview|context|detail)/);
    for (let index = 0; index < 7; index++) await page.locator('.react-flow__controls-zoomout').click();
    await page.waitForTimeout(600);
    await page.waitForFunction(() => document.querySelector('.kg-network-canvas')?.classList.contains('kg-zoom-overview'));
    assert.equal(await method.locator('.kg-network-label').evaluate(element => getComputedStyle(element).display), 'none');
    await method.click({ force: true });
    assert.notEqual(await method.locator('.kg-network-label').evaluate(element => getComputedStyle(element).display), 'none');
    await method.click({ force: true });
    for (let index = 0; index < 7; index++) await page.locator('.react-flow__controls-zoomin').click();
    await page.waitForFunction(() => document.querySelector('.kg-network-canvas')?.classList.contains('kg-zoom-detail'));
    assert.notEqual(await method.locator('.kg-network-label').evaluate(element => getComputedStyle(element).display), 'none');
    await method.click({ force: true });

    await page.getByRole('button', { name: 'Inspect method inputs and outputs' }).click();
    await page.locator('.kg-method-canvas .kg-signature-node').first().waitFor();
    assert.equal(await page.locator('.kg-signature-input').count(), 3);
    assert.equal(await page.locator('.kg-signature-output').count(), 1);
    assert.equal(await page.locator('.kg-method-canvas .react-flow__edge-path[d]').count(), 4);
    assert.deepEqual(await page.locator('.kg-signature-input strong').allTextContents(), ['x', 'y', 'z']);
    assert.match(await page.locator('.kg-signature-output').textContent(), /Point/);
    await page.getByRole('button', { name: 'Back to network' }).click();
    await page.locator('.kg-network-method').waitFor();

    await page.getByRole('textbox', { name: 'Search library classes' }).fill('TwoPointLine');
    await page.locator('.kg-network-method').click();
    await page.getByRole('button', { name: 'Inspect method inputs and outputs' }).click();
    assert.deepEqual(await page.locator('.kg-signature-geometry strong').allTextContents(), ['startPoint', 'endPoint']);
    assert.match(await page.locator('.kg-signature-output').textContent(), /Line/);
    await page.getByRole('button', { name: 'Back to network' }).click();

    await page.getByRole('textbox', { name: 'Search library classes' }).fill('CrossSectionGenerator');
    await page.locator('.kg-network-method').click();
    await page.getByRole('button', { name: 'Inspect method inputs and outputs' }).click();
    assert.equal(await page.locator('.kg-signature-output').count(), 2);
    assert.match(await page.locator('.kg-signature-output').last().textContent(), /transformedPlane/);
  } finally {
    await browser.close();
  }
});

test('Current MT progressively reveals sections, instances, and dependencies', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    assert.equal(await page.getByRole('button', { name: 'Current MT' }).getAttribute('aria-pressed'), 'true');
    await page.locator('.kg-current-project').waitFor();
    assert.match(await page.locator('.kg-current-project').textContent(), /DescriptorReview/);
    assert.ok(await page.locator('.kg-current-file').count() > 1);
    assert.equal(await page.locator('.kg-current-instance').count(), 0, 'overview should not be obscured by instance links');
    assert.equal(await page.locator('.kg-current-dependency').count(), 0);
    await page.locator('.kg-current-file').first().click();
    await page.locator('.kg-current-loading').waitFor({ state: 'hidden' });
    assert.ok(await page.locator('.react-flow__node.kg-current-section').count() > 0);
    assert.equal(await page.locator('.react-flow__node.kg-current-instance').count(), 0, 'file view starts at section level');
    assert.equal(await page.locator('.kg-current-dependency').count(), 0);
    await page.locator('.react-flow__node.kg-current-section').first().click();
    await page.waitForFunction(() => document.querySelectorAll('.react-flow__node.kg-current-instance').length > 0);
    assert.ok(await page.locator('.react-flow__node.kg-current-instance').count() <= 6);
    assert.equal(await page.locator('.kg-network-type').count(), 0);
    await page.locator('.react-flow__node.kg-current-instance').first().click();
    await page.getByRole('button', { name: /Expand neighbors/ }).click();
    assert.ok(await page.locator('.react-flow__node.kg-current-instance').count() >= 1);
    await page.getByRole('button', { name: 'Focus' }).click();
    assert.equal(await page.locator('.react-flow__node.kg-current-section').count(), 0, 'focus isolates one-hop instances');
    await page.getByRole('button', { name: 'Exit focus' }).click();
    await page.getByRole('button', { name: 'Reset exploration' }).click();
    assert.equal(await page.locator('.react-flow__node.kg-current-instance').count(), 0);
    await page.getByRole('button', { name: 'Project overview' }).click();
    await page.waitForFunction(() => document.querySelectorAll('.react-flow__node.kg-current-instance').length === 0);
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
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.locator('.kg-current-project').waitFor();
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
