import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const base = process.env.STUDIO_URL || 'http://127.0.0.1:3033/';
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

async function visibleNodes(page) {
  return page.locator('.kg-canvas .react-flow__node').evaluateAll(nodes => {
    const canvas = document.querySelector('.kg-canvas').getBoundingClientRect();
    return nodes.filter(node => {
      const box = node.getBoundingClientRect();
      return getComputedStyle(node).visibility === 'visible' && box.right > canvas.left &&
        box.left < canvas.right && box.bottom > canvas.top && box.top < canvas.bottom;
    }).length;
  });
}

const renderedEdges = page => page.locator('.kg-canvas .react-flow__edge-path[d]').count();

test('selecting a KG node keeps the detached graph visible', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 } });
    const page = await context.newPage();
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    const opening = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Knowledge graph' }).click();
    const popup = await opening;
    await popup.getByRole('button', { name: 'All', exact: true }).click();
    await popup.getByRole('button', { name: 'Network', exact: true }).click();
    const hub = popup.locator('.react-flow__node.kg-network-group').first();
    await hub.waitFor({ state: 'attached' });
    await popup.waitForTimeout(350);
    const initialEdges = await renderedEdges(popup);
    assert.ok(initialEdges > 0);
    assert.ok(await visibleNodes(popup) > 0);
    await hub.click();
    await popup.getByRole('complementary', { name: 'Network details' }).waitFor();
    await popup.waitForTimeout(350);
    assert.equal(await renderedEdges(popup), initialEdges);
    assert.ok(await visibleNodes(popup) > 0, 'selection should not empty the detached network canvas');
    await hub.click();
    await popup.waitForTimeout(350);
    assert.equal(await renderedEdges(popup), initialEdges);
    await popup.getByRole('combobox', { name: 'Filter network connections' }).selectOption('use');
    await popup.waitForTimeout(350);
    assert.ok(await renderedEdges(popup) > 0, 'link filtering should keep connectors visible');
    await popup.getByRole('combobox', { name: 'Filter network connections' }).selectOption('all');
    const bounds = await hub.boundingBox();
    await popup.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
    await popup.mouse.down();
    await popup.mouse.move(bounds.x + bounds.width / 2 + 70, bounds.y + bounds.height / 2 + 45, { steps: 8 });
    await popup.mouse.up();
    await popup.waitForTimeout(350);
    assert.ok(await renderedEdges(popup) > 0, 'dragging should keep connectors visible');
    for (let i = 0; i < 3; i++) {
      const movedBounds = await hub.boundingBox();
      await popup.mouse.move(movedBounds.x + movedBounds.width / 2, movedBounds.y + movedBounds.height / 2);
      await popup.mouse.down();
      await popup.mouse.move(movedBounds.x + movedBounds.width / 2 + 70, movedBounds.y + movedBounds.height / 2 + 45, { steps: 8 });
      await popup.mouse.up();
      assert.equal(await renderedEdges(popup), initialEdges, `connectors vanished after popup drag ${i + 1}`);
    }
    await hub.click();
    await popup.locator('.kg-inspector .kg-neighbor-list button').first().click();
    assert.ok(await visibleNodes(popup) > 0, 'choosing a class should keep the network visible');
    await popup.getByRole('button', { name: 'Open class graph' }).click();
    const classNode = popup.locator('.react-flow__node.kg-node').first();
    await classNode.waitFor();
    assert.ok(await visibleNodes(popup) > 0);
    const classEdges = await renderedEdges(popup);
    await classNode.click();
    await popup.getByRole('complementary', { name: 'Graph details' }).waitFor();
    assert.ok(await visibleNodes(popup) > 0, 'selection should not empty the detached class graph');
    if (classEdges) assert.ok(await renderedEdges(popup) > 0, 'selection should keep class connectors visible');
    await popup.close();
    await page.getByRole('button', { name: 'Pop out Knowledge graph' }).waitFor();
    const reopening = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Knowledge graph' }).click();
    const reopened = await reopening;
    await reopened.getByRole('button', { name: 'All', exact: true }).click();
    await reopened.getByRole('button', { name: 'Network', exact: true }).click();
    await reopened.locator('.react-flow__node.kg-network-group').first().waitFor();
    assert.equal(await renderedEdges(reopened), initialEdges, 'saved popup layout should retain connectors when reopened');
  } finally {
    await browser.close();
  }
});

test('all-groups connectors survive repeated popup drags and reopening', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 } });
    const page = await context.newPage();
    await page.goto(base);
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    const opening = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Knowledge graph' }).click();
    const popup = await opening;
    await popup.getByRole('button', { name: 'All', exact: true }).click();
    await popup.getByRole('button', { name: 'Network', exact: true }).click();
    const allGroups = popup.getByRole('button', { name: 'All groups' });
    if (await allGroups.count()) await allGroups.click();
    const hub = popup.locator('.react-flow__node.kg-network-group').first();
    await hub.waitFor();
    const groupCount = Number((await popup.locator('.kg-graph-count').textContent()).match(/^(\d+) groups/)?.[1]);
    assert.ok(groupCount > 2, 'stress test must show the full library network');
    const initialEdges = await renderedEdges(popup);
    assert.ok(initialEdges > 0);
    for (let i = 0; i < 4; i++) {
      const bounds = await hub.boundingBox();
      await popup.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
      await popup.mouse.down();
      await popup.mouse.move(bounds.x + bounds.width / 2 + 45, bounds.y + bounds.height / 2 + 25, { steps: 6 });
      await popup.mouse.up();
      assert.equal(await renderedEdges(popup), initialEdges, `all-groups edges vanished after drag ${i + 1}`);
    }
    await popup.close();
    await page.reload();
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    const reopening = context.waitForEvent('page');
    await page.getByRole('button', { name: 'Pop out Knowledge graph' }).click();
    const reopened = await reopening;
    await reopened.getByRole('button', { name: 'All', exact: true }).click();
    await reopened.getByRole('button', { name: 'Network', exact: true }).click();
    const reopenedAllGroups = reopened.getByRole('button', { name: 'All groups' });
    if (await reopenedAllGroups.count()) await reopenedAllGroups.click();
    await reopened.locator('.react-flow__node.kg-network-group').first().waitFor();
    assert.equal(await renderedEdges(reopened), initialEdges, 'saved all-groups layout should retain connectors');
  } finally {
    await browser.close();
  }
});
