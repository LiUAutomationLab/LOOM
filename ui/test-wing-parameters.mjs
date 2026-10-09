import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage();
  await page.goto(process.argv[2] || 'http://127.0.0.1:3032/');
  await page.locator('.library-model-workspace').waitFor();
  await page.locator('.tabs button').filter({ hasText: '3D' }).click();
  await page.locator('.three-stats').getByText('7 points').waitFor();
  const baseline = await page.evaluate(async () => {
    const workspace = await fetch('/api/library/workspace?path=' + encodeURIComponent('User Library/DescriptorReview/ThreeSectionWing.mt')).then(response => response.json());
    return fetch('/api/library/evaluate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_path: 'User Library/DescriptorReview/ThreeSectionWing.mt', source: workspace.source }),
    }).then(response => response.json());
  });
  const point = (result, id) => result.wireframe.points.find(row => row.id === id).coordinates;
  const viewport = page.locator('.three-viewport');
  const canvasHash = async () => createHash('sha256').update(await viewport.screenshot()).digest('hex');
  let previousCanvas = await canvasHash();
  let previous = baseline;

  const cases = [
    ['outerDistance', '4', 'parameter Length outerDistance default 4 m;'],
    ['outerSweep', '15', 'parameter Angle outerSweep default 15 deg;'],
    ['innerSweep', '10', 'parameter Angle innerSweep default 10 deg;'],
  ];
  for (const [label, value, declaration] of cases) {
    const input = page.getByRole('spinbutton', { name: new RegExp(label, 'i') });
    const [projection, evaluation] = await Promise.all([
      page.waitForResponse(response => response.url().endsWith('/api/library/project')),
      page.waitForResponse(response => response.url().endsWith('/api/library/evaluate')),
      input.fill(value),
    ]);
    assert.equal(projection.status(), 200, `${label}: ${await projection.text()}`);
    assert.equal(evaluation.status(), 200, `${label}: evaluation failed`);
    const next = await evaluation.json();
    const changedPoint = label === 'innerSweep' ? 'wing_middle_leading' : 'wing_tip_leading';
    assert.notDeepEqual(point(next, changedPoint), point(previous, changedPoint), `${label} did not move ${changedPoint}`);
    await page.locator('.three-stats .spin').waitFor({ state: 'detached' });
    await page.waitForTimeout(200);
    const nextCanvas = await canvasHash();
    assert.notEqual(nextCanvas, previousCanvas, `${label} did not change the rendered canvas`);
    previousCanvas = nextCanvas;
    previous = next;
    assert.ok((await projection.json()).source.includes(declaration), `${label} not reflected in projected MT source`);
  }
  assert.equal(previous.wireframe.points.length, 7);
  assert.equal(previous.wireframe.edges.length, 8);
  await page.locator('.tabs button').filter({ hasText: 'MT source' }).click();
  const source = page.getByRole('textbox', { name: 'Current model MT source' });
  await source.waitFor();
  for (const [, , declaration] of cases) {
    assert.ok((await source.inputValue()).includes(declaration), `${declaration} not reflected in the editor`);
  }
  console.log('Wing parameter workflow: distance and both sweeps update source and geometry');
} finally {
  await browser.close();
}
