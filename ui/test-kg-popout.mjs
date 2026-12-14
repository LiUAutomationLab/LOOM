import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';
import { openModel } from './test-helpers.mjs';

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
// the graph glides into place and then frames itself: count once the number of drawn connectors has stopped changing
async function settledEdges(page) {
  let last = -1, same = 0;
  for (let waited = 0; waited < 6000 && same < 4; waited += 150) {
    await page.waitForTimeout(150);
    const now = await renderedEdges(page);
    same = now === last ? same + 1 : 0; last = now;
  }
  return last;
}
// a reopened graph lays itself out again: wait until it has drawn its connectors (it counted 2 of 35 straight after the first node)
async function edgesSettle(page, want) {
  for (let waited = 0; waited < 5000 && await renderedEdges(page) !== want; waited += 100) await page.waitForTimeout(100);
  return renderedEdges(page);
}
// the view buttons' pop-out button shows only while the pointer is over its view button
async function popOut(page) {
  await page.locator('.tab-slot').filter({ has: page.getByRole('button', { name: 'Knowledge graph', exact: true }) }).hover();
  await page.getByRole('button', { name: 'Pop out Knowledge graph' }).click();
}

test('selecting a KG node keeps the detached graph visible', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 } });
    const page = await context.newPage();
    await page.goto(base);
    await openModel(page);   // the view buttons show once a model is open
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    const opening = context.waitForEvent('page');
    await popOut(page);
    const popup = await opening;
    await popup.getByRole('button', { name: 'All', exact: true }).click();
    await popup.getByRole('button', { name: 'Network', exact: true }).click();
    const hub = popup.locator('.react-flow__node.kg-library-group').first();
    await hub.waitFor({ state: 'attached' });
    const initialEdges = await settledEdges(popup);
    assert.ok(initialEdges > 0);
    assert.ok(await visibleNodes(popup) > 0);
    await hub.click();
    await popup.getByRole('complementary', { name: 'Network details' }).waitFor();
    await popup.locator('.kg-library-category').first().waitFor();
    assert.ok(await renderedEdges(popup) > initialEdges);
    assert.ok(await visibleNodes(popup) > 0, 'selection should not empty the detached network canvas');
    await popup.waitForTimeout(950);
    await hub.click();
    await popup.waitForTimeout(950);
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
    await popup.close();
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).waitFor();
    const reopening = context.waitForEvent('page');
    await popOut(page);
    const reopened = await reopening;
    await reopened.getByRole('button', { name: 'All', exact: true }).click();
    await reopened.getByRole('button', { name: 'Network', exact: true }).click();
    await reopened.locator('.react-flow__node.kg-library-group').first().waitFor();
    assert.equal(await edgesSettle(reopened, initialEdges), initialEdges, 'saved popup layout should retain connectors when reopened');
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
    await openModel(page);   // the view buttons show once a model is open
    await page.getByRole('button', { name: 'Knowledge graph', exact: true }).click();
    const opening = context.waitForEvent('page');
    await popOut(page);
    const popup = await opening;
    await popup.getByRole('button', { name: 'All', exact: true }).click();
    await popup.getByRole('button', { name: 'Network', exact: true }).click();
    const allGroups = popup.getByRole('button', { name: 'All groups' });
    if (await allGroups.count()) await allGroups.click();
    const hub = popup.locator('.react-flow__node.kg-library-group').first();
    await hub.waitFor();
    const groupCount = Number((await popup.locator('.kg-graph-count').textContent()).match(/^(\d+) groups/)?.[1]);
    assert.ok(groupCount > 2, 'stress test must show the full library network');
    const initialEdges = await settledEdges(popup);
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
    await popOut(page);
    const reopened = await reopening;
    await reopened.getByRole('button', { name: 'All', exact: true }).click();
    await reopened.getByRole('button', { name: 'Network', exact: true }).click();
    const reopenedAllGroups = reopened.getByRole('button', { name: 'All groups' });
    if (await reopenedAllGroups.count()) await reopenedAllGroups.click();
    await reopened.locator('.react-flow__node.kg-library-group').first().waitFor();
    assert.equal(await edgesSettle(reopened, initialEdges), initialEdges, 'saved all-groups layout should retain connectors');
  } finally {
    await browser.close();
  }
});
