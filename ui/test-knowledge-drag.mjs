import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const positions = page => page.locator('.react-flow__node.kg-network-node').evaluateAll(nodes =>
  Object.fromEntries(nodes.map(node => [node.dataset.id, node.style.transform])));
const coordinates = value => value.match(/translate\(([-\d.]+)px, ([-\d.]+)px\)/).slice(1).map(Number);
const edges = page => page.locator('.kg-canvas .react-flow__edge-path[d]').count();
async function drag(page, node, onMove) {
  const bounds = await node.boundingBox();
  assert.ok(bounds?.width > 0 && bounds?.height > 0);
  await page.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
  await page.mouse.down();
  await page.mouse.move(bounds.x + bounds.width / 2 + 110, bounds.y + bounds.height / 2 + 75, { steps: 12 });
  if (onMove) await onMove();
  await page.mouse.up();
}

test('KG network nodes can be moved, restored, and reset', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.getByRole('button', { name: 'Network', exact: true }).click();
    const hub = page.locator('.react-flow__node.kg-network-group').first();
    await hub.waitFor();
    const initialEdges = await edges(page);
    assert.ok(initialEdges > 0);
    const id = await hub.getAttribute('data-id');
    const original = await positions(page);
    await drag(page, hub, async () => {
      const live = await positions(page);
      assert.ok(Object.keys(original).some(key => key.startsWith('class:') && live[key] !== original[key]),
        'member classes should move while the hub is being dragged');
    });
    const moved = await positions(page);
    assert.equal(await edges(page), initialEdges);
    assert.notEqual(moved[id], original[id]);
    const movedClasses = Object.keys(original).filter(key => key.startsWith('class:') && moved[key] !== original[key]);
    assert.ok(movedClasses.length > 0, 'group drag should move its member classes');
    const [x0, y0] = coordinates(original[id]), [x1, y1] = coordinates(moved[id]);
    for (const key of movedClasses) {
      const [beforeX, beforeY] = coordinates(original[key]), [afterX, afterY] = coordinates(moved[key]);
      assert.ok(Math.abs((afterX - beforeX) - (x1 - x0)) < 0.01);
      assert.ok(Math.abs((afterY - beforeY) - (y1 - y0)) < 0.01);
    }
    const saved = await page.evaluate(() => Object.keys(localStorage).filter(key => key.startsWith('kg-network-layout:v1:')));
    assert.equal(saved.length, 1);

    await page.reload();
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.getByRole('button', { name: 'Network', exact: true }).click();
    await page.locator(`.react-flow__node[data-id="${id}"]`).waitFor();
    assert.equal(await edges(page), initialEdges);
    const restored = await positions(page);
    for (const key of [id, ...movedClasses]) assert.equal(restored[key], moved[key]);
    await page.getByRole('button', { name: 'Reset network layout' }).click();
    const reset = await positions(page);
    for (const key of [id, ...movedClasses]) assert.equal(reset[key], original[key]);
    assert.equal(await page.evaluate(() => Object.keys(localStorage).filter(key => key.startsWith('kg-network-layout:v1:')).length), 0);

    const typeHub = page.locator('.react-flow__node.kg-network-type').first();
    await typeHub.waitFor();
    const beforeTypeDrag = await positions(page);
    await drag(page, typeHub);
    assert.equal(await edges(page), initialEdges);
    for (let i = 0; i < 3; i++) {
      await drag(page, page.locator('.react-flow__node.kg-network-group').first());
      assert.equal(await edges(page), initialEdges, `connectors vanished after drag ${i + 1}`);
    }
    const afterTypeDrag = await positions(page);
    assert.ok(Object.keys(beforeTypeDrag).some(key => key.startsWith('class:') && beforeTypeDrag[key] !== afterTypeDrag[key]),
      'type drag should move its producing methods');
    await page.reload();
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await page.getByRole('button', { name: 'Network', exact: true }).click();
    await page.locator('.react-flow__node.kg-network-group').first().waitFor();
    assert.equal(await edges(page), initialEdges, 'saved positions should not remove connectors after reload');
  } finally {
    await browser.close();
  }
});
