import { openModel, startStudio } from './test-helpers.mjs';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

const SOURCE_PATH = 'User Library/DescriptorReview/ThreeSectionWing.mt';
const studio = await startStudio();   // a throwaway Studio with the retired projects these tests open (DescriptorReview, ...)
try {
  const page = await browser.newPage();
  await page.goto(studio.base);
  await openModel(page, SOURCE_PATH);   // the Studio opens on the Start page; the wing is a retired DescriptorReview model
  await page.locator('.lens-switch button').filter({ hasText: '3D' }).click();
  await page.locator('.three-stats').getByText('7 points').waitFor({ timeout: 90000 });
  const evaluate = source => page.evaluate(async ({ path, source }) => fetch('/api/library/evaluate', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source_path: path, source }),
  }).then(response => response.json()), { path: SOURCE_PATH, source });
  const workspace = await page.evaluate(async path =>
    fetch('/api/library/workspace?path=' + encodeURIComponent(path)).then(response => response.json()), SOURCE_PATH);
  const baseline = await evaluate(workspace.source);
  const point = (result, id) => result.wireframe.points.find(row => row.id === id).coordinates;
  const viewport = page.locator('.three-viewport');
  const canvasHash = async () => createHash('sha256').update(await viewport.screenshot()).digest('hex');
  let previousCanvas = await canvasHash();
  let previous = baseline;

  // The parameters are the Inspector's Dimensions rows (number boxes, in the document's units: lengths in mm). A value is applied on
  // Enter or blur through /api/library/configuration, which returns the new draft; the geometry is then rebuilt from that draft.
  const cases = [
    ['outerDistance', '4000', 'parameter Length outerDistance default 4000 mm;'],
    ['outerSweep', '15', 'parameter Angle outerSweep default 15 deg;'],
    ['innerSweep', '10', 'parameter Angle innerSweep default 10 deg;'],
  ];
  for (const [label, value, declaration] of cases) {
    const input = page.getByRole('spinbutton', { name: new RegExp(`^Parameter ${label}$`) });
    const [projection] = await Promise.all([
      page.waitForResponse(response => response.url().endsWith('/api/library/configuration')),
      input.fill(value).then(() => input.press('Enter')),
    ]);
    assert.equal(projection.status(), 200, `${label}: ${await projection.text()}`);
    const body = await projection.json();
    const draft = (body.value || body).source;   // the reply may come wrapped for transport ({ mt_transport, value, ... })
    assert.ok(draft.includes(declaration), `${label} not reflected in projected MT source`);
    const next = await evaluate(draft);
    assert.ok(next.wireframe, `${label}: evaluation failed`);
    const changedPoint = label === 'innerSweep' ? 'wing_middle_leading' : 'wing_tip_leading';
    assert.notDeepEqual(point(next, changedPoint), point(previous, changedPoint), `${label} did not move ${changedPoint}`);
    let nextCanvas = previousCanvas;   // the canvas is redrawn from the new draft once its rebuild is done
    for (let attempt = 0; attempt < 40 && nextCanvas === previousCanvas; attempt += 1) {
      await page.locator('.three-stats .spin').waitFor({ state: 'detached' });
      await page.waitForTimeout(250);
      nextCanvas = await canvasHash();
    }
    assert.notEqual(nextCanvas, previousCanvas, `${label} did not change the rendered canvas`);
    previousCanvas = nextCanvas;
    previous = next;
  }
  assert.equal(previous.wireframe.points.length, 7);
  assert.equal(previous.wireframe.edges.length, 8);
  await page.locator('.three-stats').getByText('7 points').waitFor();
  await page.locator('.lens-switch button').filter({ hasText: 'Code' }).click();
  const source = page.getByRole('textbox', { name: 'Current model MT source' });
  await source.waitFor();
  for (const [, , declaration] of cases) {
    assert.ok((await source.inputValue()).includes(declaration), `${declaration} not reflected in the editor`);
  }
  console.log('Wing parameter workflow: distance and both sweeps update source and geometry');
} finally {
  await browser.close();
  studio.stop();
}
