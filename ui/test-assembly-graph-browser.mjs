// The knowledge graph's assembly tree: the main assembly down to its parts with how many of each, folding, and a click that opens a part.
import assert from 'node:assert/strict';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { startStudio } from './test-helpers.mjs';

const chrome = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const studio = await startStudio({ retired: false }), browser = await chromium.launch({ executablePath: chrome, headless: true });
const post = async (route, body) => { const reply = await fetch(`${studio.base}api/${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); assert.ok(reply.ok, await reply.text()); };
const file = (name, role, steps, output) => `MT ${name} {\n  descriptor { version "1.0"; role ${role}; }\n  outputs { output ${role === 'Part' ? 'Solid' : 'List<Solid>'} body source ${output}; }\n  parameters { }\n  steps {\n    ${steps}\n  }\n}\n`;
const box = 'module Geometry.Points.PointXYZ p;\n    p.x = 0 m; p.y = 0 m; p.z = 0 m;\n    module Geometry.Solids.Box box;\n    box.corner = p.point; box.sizeX = 1 m; box.sizeY = 1 m; box.sizeZ = 1 m;';
const errors = [];
let page = null;
try {
  await post('library/create', { source_path: 'User Library/Cart/Parts/Made/Bolt.mt', source: file('Bolt', 'Part', box, 'steps.box.solid'), create_project: true });
  await post('library/create', { source_path: 'User Library/Cart/Parts/Made/Spare.mt', source: file('Spare', 'Part', box, 'steps.box.solid') });
  await post('library/create', { source_path: 'User Library/Cart/Assemblies/Axle.mt', source: file('Axle', 'Assembly', 'let List<Solid> all = [];\n    for each i in range(3) { module Cart.Parts.Made.Bolt bolt; append bolt.body to all; }', 'steps.all') });
  await post('library/create', { source_path: 'User Library/Cart/Cart.mt', source: file('Cart', 'Assembly', 'let List<Solid> all = [];\n    for each i in range(2) { module Cart.Assemblies.Axle axle; for each item in axle.body { append item to all; } }', 'steps.all') });
  page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(studio.base);
  await page.waitForFunction(() => document.querySelector('.library-toggle'));
  await page.waitForTimeout(1500);
  await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: 'User Library/Cart/Cart.mt' } })));
  await page.locator('.lens-switch button', { hasText: 'Graph' }).click();
  const on = async name => page.locator('.kg-segments button[aria-pressed=true]', { hasText: name }).waitFor();
  await on('Assembly tree');      // the open file is the project's main assembly
  const item = key => page.locator(`[data-tree-item="${key.map(at => `User Library/Cart/${at}.mt`).join('|')}"]`);
  const axle = ['Cart', 'Assemblies/Axle'], bolt = [...axle, 'Parts/Made/Bolt'];
  await item(bolt).waitFor();
  assert.equal(await page.locator('[data-tree-item]').count(), 3);
  assert.match(await item(axle).textContent(), /Axle× 2/);
  assert.match(await item(bolt).textContent(), /Bolt× 3/);
  assert.match(await item(bolt).getByRole('button').getAttribute('title'), /3 in Axle\n6 in all of Cart/);
  await item(axle).getByRole('button', { name: 'Hide parts: Axle' }).click();
  await item(bolt).waitFor({ state: 'detached' });
  await page.getByRole('button', { name: 'Show all parts' }).click();
  await item(bolt).waitFor();
  await page.getByText('Not in the main assembly (1)').click();
  await page.locator('.kg-tree-rest').getByRole('button', { name: 'Spare' }).waitFor();
  if (process.env.SHOTS) await page.screenshot({ path: path.join(process.env.SHOTS, 'assembly-graph.png') });
  await item(bolt).getByRole('button', { name: 'Open Bolt' }).click();      // a part opens as a model, in 3D
  await page.locator('.library-model-workspace[data-source-path="User Library/Cart/Parts/Made/Bolt.mt"]').waitFor();
  await page.locator('.lens-switch [data-view=three][aria-pressed=true]').waitFor();
  await page.locator('.lens-switch [data-view=knowledge]').click();      // for any other file the graph opens on the file
  const graph = page.locator('.kg-explorer:visible');      // the tab of Cart stays loaded, hidden
  await graph.locator('button[aria-pressed=true]', { hasText: 'Current MT' }).waitFor();
  assert.deepEqual(await graph.locator('.kg-segments').first().locator('button').allTextContents(), ['Assembly tree', 'Current MT']);
  await graph.getByTitle('Show class list').click();      // a file of the list shows its connections
  await graph.locator('.kg-class-list button', { hasText: 'Axle' }).click();
  await graph.locator('.kg-inspector .kg-neighbor-list', { hasText: 'Used by' }).getByRole('button', { name: /Cart/ }).waitFor();
  await graph.getByTitle('Back', { exact: true }).click();
  await graph.getByRole('button', { name: 'Assembly tree' }).click();
  await graph.locator('.kg-tree-item.open-now', { hasText: 'Bolt' }).waitFor();
  assert.deepEqual(errors, []);
  console.log('Graph: the assembly tree shows the parts with how many of each, folds, and opens a part');
} catch (failure) { if (process.env.SHOTS && page) await page.screenshot({ path: path.join(process.env.SHOTS, 'failed-graph.png') }).catch(() => {}); throw failure; } finally {
  await browser.close();
  await studio.stop();
}
