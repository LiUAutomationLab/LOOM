import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { chromium } from 'playwright-core';
import { openByName, startStudio } from './test-helpers.mjs';

const studio = await startStudio();
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(studio.base);
  await openByName(page, 'RibFrameRectangles');
  await page.locator('.library-model-workspace[data-source-path="User Library/DescriptorReview/RibFrameRectangles.mt"]').waitFor();
  assert.equal(await page.locator('.workspace-warnings').count(), 0);
  await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
  await page.locator('.react-flow__node:visible .recipe-node.constructed').first().waitFor();
  assert.ok(await page.locator('.react-flow__node:visible').filter({ hasText: 'RectangleProfile2' }).count() >= 7);
  assert.ok(await page.locator('.react-flow__node:visible').filter({ hasText: 'GeometryGroup' }).count() >= 1);

  await page.locator('.lens-switch button').filter({ hasText: '3D' }).click();
  await page.locator('.three-stats').getByText('28 points').waitFor();
  await page.locator('.three-stats').getByText('52 lines').waitFor();
  const canvasHash = async () => createHash('sha256').update(await page.locator('.three-scene canvas').screenshot()).digest('hex');
  await page.waitForTimeout(300);
  let previousHash = await canvasHash();
  const editParameter = async (name, value) => {   // a parameter edit is one request that returns the whole updated workspace
    const field = page.getByRole('spinbutton', { name: new RegExp(`^Parameter ${name}$`, 'i') });
    const done = page.waitForResponse(response => response.url().endsWith('/api/library/configuration'));
    await field.fill(value); await field.press('Enter');
    const response = await done;
    assert.equal(response.status(), 200);
    const body = await response.json();
    return body.value || body;
  };
  const edited = await editParameter('length', '9000');
  assert.ok(edited.source.includes('parameter Length length domain [1 mm, 1000000 mm] default 9000 mm;'));
  const wireframe = edited.geometry.wireframe;
  assert.deepEqual(wireframe.points.find(point => point.id === 'rib_frame_rib6_top_right').coordinates, [9, 4, 3]);
  await page.waitForTimeout(300);
  let currentHash = await canvasHash();
  assert.notEqual(currentHash, previousHash, 'length must change the rendered canvas');
  previousHash = currentHash;
  for (const [name, value, pointId, expected] of [
    ['width', '5000', 'rib_frame_rib0_top_right', [0, 5, 3]],
    ['height', '4000', 'rib_frame_rib0_top_right', [0, 5, 4]],
    ['centreY', '0.25', 'rib_frame_rib0_top_right', [0, 3.75, 4]],
    ['centreZ', '0.25', 'rib_frame_rib0_top_right', [0, 3.75, 3]],
  ]) {
    const symbol = `rib_frame_${name.replace(/[A-Z]/g, letter => '_' + letter.toLowerCase())}`;
    const result = await editParameter(name, value);
    assert.match(result.source, new RegExp(`parameter (?:Length|Ratio) ${name} domain [^;]+ default ${value}(?:\.0)?(?: mm)?;`));
    assert.deepEqual(result.geometry.wireframe.points.find(point => point.id === pointId).coordinates, expected, `${name} evaluation`);
    await page.waitForTimeout(300);
    currentHash = await canvasHash();
    assert.notEqual(currentHash, previousHash, `${name} must change the rendered canvas`);
    previousHash = currentHash;
  }
  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await mobile.goto(studio.base);
  await openByName(mobile, 'RibFrameRectangles');
  await mobile.locator('.library-model-workspace[data-source-path="User Library/DescriptorReview/RibFrameRectangles.mt"]').waitFor();
  await mobile.locator('.lens-switch button').filter({ hasText: '3D' }).click();
  await mobile.locator('.three-stats').getByText('52 lines').waitFor();
  await mobile.locator('.three-scene canvas').waitFor();
  await mobile.waitForTimeout(300);
  assert.ok((await mobile.locator('.three-scene canvas').screenshot()).length > 5000, 'mobile 3D canvas must render');
  console.log('Rib frame: all five parameters update evaluation and canvas; mobile canvas renders');
} finally {
  await browser.close();
  studio.stop();
  studio.stop();
}
