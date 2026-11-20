import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});
try {
  const page = await browser.newPage({ viewport: { width: 1680, height: 1050 } });
  page.setDefaultTimeout(120000);
  const errors = [], writes = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (/\/api\/library\/(save|create|delete)$/.test(request.url())) writes.push(request.url());
  });
  await mkdir('output/aircraft-v2', { recursive: true });
  await page.goto(process.env.STUDIO_URL || 'http://127.0.0.1:3031/');
  const listing=await (await page.request.get((process.env.STUDIO_URL||'http://127.0.0.1:3031')+'/api/library')).json();
  const relative=listing.entries.find(row=>row.qualified_name==='AircraftConfiguratorV2.Aircraft').source_path;
  await page.getByRole('textbox', { name: 'Search library' }).fill('Aircraft');
  await page.locator(`.library-leaf[data-source-path="${relative}"] .library-entry`).click();
  await page.locator(`.library-model-workspace[data-source-path="${relative}"]`).waitFor();
  await page.getByRole('button', { name: '3D', exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('.three-scene')?.dataset.meshCount) === 71);
  await page.waitForFunction(() => !document.querySelector('.three-stats .spin'));
  await page.screenshot({ path: 'output/aircraft-v2/regular.png' });
  await page.getByRole('button', { name: 'Configure', exact: true }).click();
  const body = page.getByRole('combobox', { name: 'Replacement for fuselage' });
  const wing = page.getByRole('combobox', { name: 'Replacement for wing' });
  const rib = page.getByRole('combobox', { name: 'Replacement for rib' });
  const airfoil = page.getByRole('combobox', { name: 'Replacement for airfoil' });
  await body.waitFor();
  await page.waitForFunction(() => [...document.querySelectorAll('select[aria-label="Replacement for fuselage"] option')].length === 4);
  assert.equal(await wing.locator('option').count(), 2);
  assert.equal(await rib.locator('option').count(), 2);
  assert.equal(await airfoil.locator('option').count(), 3);
  async function choose(control, value) {
    const response = page.waitForResponse(r => r.url().endsWith('/api/library/redeclare') && r.request().method() === 'POST');
    await control.selectOption(value);
    const received = await response;
    assert.ok(received.ok(), `Replacement failed: ${received.status()}`);
    return received.request().postDataJSON();
  }
  const prefix = 'AircraftConfiguratorV2.library.';
  await choose(airfoil, 'Geometry.Profiles.NacaAirfoilSection');
  await choose(wing, prefix + 'Wings.SlimWing');
  await choose(rib, prefix + 'Structure.LightenedRib');
  const result = await choose(body, prefix + 'Fuselages.BlendedWingBody');
  assert.match(result.source, /redeclare wing = AircraftConfiguratorV2\.library\.Wings\.SlimWing;/);
  assert.match(result.source, /redeclare rib = AircraftConfiguratorV2\.library\.Structure\.LightenedRib;/);
  assert.match(result.source, /redeclare airfoil = Geometry\.Profiles\.NacaAirfoilSection;/);
  assert.equal(result.class, prefix + 'Fuselages.BlendedWingBody');
  await page.screenshot({ path: 'output/aircraft-v2/configure.png' });
  await page.getByRole('button', { name: '3D', exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('.three-scene')?.dataset.meshCount) === 45);
  await page.waitForFunction(() => !document.querySelector('.three-stats .spin'));
  const canvas = page.locator('.three-scene canvas');
  assert.ok((await canvas.screenshot()).length > 15000);
  await page.screenshot({ path: 'output/aircraft-v2/blended.png' });
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  const graph = page.getByRole('region', { name: 'MT body graph' });
  await graph.locator('.react-flow__node').first().waitFor();
  await page.screenshot({ path: 'output/aircraft-v2/nodes.png' });
  for (const label of ['Holistic view', 'Implementation view']) {
    const button = page.getByRole('button', { name: label, exact: true });
    if (await button.count()) await button.click();
    const node = graph.locator('.react-flow__node').first();
    const box = await node.boundingBox();
    await page.mouse.move(box.x + box.width / 2, box.y + 12);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2 + 40, box.y + 42, { steps: 8 });
    await page.mouse.up();
    assert.ok(await graph.locator('.react-flow__node').count() > 0);
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(writes, []);
  console.log('Aircraft V2: 71/45 meshes, replacement controls, composed MT draft, node views and dragging; no source saves.');
} finally {
  await browser.close();
}
