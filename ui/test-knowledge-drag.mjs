import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3032/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const positions = page => page.locator('.kg-library-aggregation-canvas .react-flow__node').evaluateAll(nodes =>
  Object.fromEntries(nodes.map(node => [node.dataset.id, node.style.transform])));
const edgeCount = page => page.locator('.kg-library-aggregation-canvas .react-flow__edge-path[d]').count();

async function drag(page, node) {
  const bounds = await node.boundingBox();
  assert.ok(bounds?.width > 0 && bounds?.height > 0);
  const x = bounds.x + bounds.width / 2, y = bounds.y + bounds.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 90, y + 60, { steps: 10 });
  await page.mouse.up();
}

test('aggregated library hubs drag their visible children without losing links', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    const geometry = page.locator('.kg-library-group').filter({ hasText: 'Geometry' });
    await geometry.click();
    await page.locator('.kg-library-category').first().waitFor();
    await page.waitForTimeout(950);
    const before = await positions(page);
    const edges = await edgeCount(page);
    assert.ok(edges > 0);
    await drag(page, geometry);
    const after = await positions(page);
    const id = await geometry.getAttribute('data-id');
    assert.notEqual(after[id], before[id]);
    assert.ok(Object.keys(before).some(key => key.startsWith('category:') && after[key] !== before[key]),
      'visible children should follow the group hub');
    assert.equal(await edgeCount(page), edges);
    assert.equal(await page.evaluate(() => Object.keys(localStorage).filter(key => key.startsWith('kg-network-layout:v1:')).length), 1);

    await page.reload();
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.locator('.kg-library-group').filter({ hasText: 'Geometry' }).click();
    await page.locator('.kg-library-category').first().waitFor();
    await page.waitForTimeout(950);
    const restored = await positions(page);
    assert.equal(restored[id], after[id]);
    assert.equal(await edgeCount(page), edges);
    await page.getByRole('button', { name: 'Reset node positions' }).click();
    await page.waitForTimeout(950);
    const reset = await positions(page);
    assert.notEqual(reset[id], after[id]);
  } finally {
    await browser.close();
  }
});

test('separate groups stay expanded and revealed classes keep outside references', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.locator('.kg-library-group').filter({ hasText: 'Geometry' }).click();
    const categoryPage = page.locator('.kg-library-category-page');
    await categoryPage.waitFor();
    assert.match(await categoryPage.textContent(), /Other types/);
    assert.equal(await page.locator('.kg-library-group').count(), 8);
    await page.locator('.kg-library-group[data-id="group:Standard Library/Engineering"]')
      .click();
    await page.locator('.kg-library-category[data-id^="category:Standard Library/Engineering:"]')
      .first().waitFor({ state: 'attached' });
    await page.waitForTimeout(1050);
    await page.locator('.kg-library-category[data-id="category:Standard Library/Geometry:Point"]')
      .click();
    await page.locator('.kg-library-class[data-id="class:Standard Library/Geometry/02Points/PointXYZ.mt"]')
      .waitFor({ state: 'attached' });
    assert.ok(await page.locator('.kg-library-category').count() > 6,
      'opening another group must retain Geometry categories');
    assert.ok(await page.locator('.kg-library-use').count() > 0);
    const crossLinks = await page.locator('.kg-library-use').evaluateAll(edges => edges
      .map(edge => edge.getAttribute('data-id')).filter(id => id?.includes('PointXYZ.mt')));
    assert.ok(crossLinks.some(id => id.includes('group:User Library/ConceptAircraft')),
      'revealed classes should connect directly to outside clusters');
    await page.getByRole('checkbox', { name: 'References' }).uncheck();
    assert.equal(await page.locator('.kg-library-use').count(), 0);
    await page.getByRole('checkbox', { name: 'References' }).check();
    assert.ok(await page.locator('.kg-library-use').count() > 0);
  } finally {
    await browser.close();
  }
});
