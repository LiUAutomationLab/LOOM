import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(process.argv[2] || 'http://127.0.0.1:3032/');
  await page.getByRole('textbox', { name: 'Search library' }).fill('RibFrameRectangles');
  await page.locator('.library-entry').filter({ hasText: 'RibFrameRectangles' }).click();
  await page.locator('.library-model-workspace[data-source-path="User Library/DescriptorReview/RibFrameRectangles.mt"]').waitFor();
  assert.equal(await page.locator('.workspace-warnings').count(), 0);
  await page.locator('.react-flow__node:visible .recipe-node.constructed').first().waitFor();
  assert.ok(await page.locator('.react-flow__node:visible').filter({ hasText: 'RectangleProfile2' }).count() >= 7);
  assert.ok(await page.locator('.react-flow__node:visible').filter({ hasText: 'GeometryGroup' }).count() >= 1);

  await page.locator('.tabs button').filter({ hasText: '3D' }).click();
  await page.locator('.three-stats').getByText('28 points').waitFor();
  await page.locator('.three-stats').getByText('52 lines').waitFor();
  const canvasHash = async () => createHash('sha256').update(await page.locator('.three-scene canvas').screenshot()).digest('hex');
  await page.waitForTimeout(300);
  let previousHash = await canvasHash();
  const length = page.getByRole('spinbutton', { name: /^length$/i });
  const [projection, evaluation] = await Promise.all([
    page.waitForResponse(response => response.url().endsWith('/api/library/project')),
    page.waitForResponse(response => response.url().endsWith('/api/library/evaluate')),
    length.fill('9000'),
  ]);
  assert.equal(projection.status(), 200);
  assert.equal(evaluation.status(), 200);
  assert.ok((await projection.json()).source.includes('parameter Length length domain [1 mm, 1000000 mm] default 9000 mm;'));
  const wireframe = (await evaluation.json()).wireframe;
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
    const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/library/evaluate') && JSON.parse(response.request().postData()).parameter_values[symbol] === Number(value));
    const projectionPromise = page.waitForResponse(response => response.url().endsWith('/api/library/project') && JSON.parse(response.request().postData()).geometry.parameters.some(parameter => parameter.id === symbol && parameter.default_value === Number(value)));
    await page.getByRole('spinbutton', { name: new RegExp(`^${name}$`, 'i') }).fill(value);
    const response = await responsePromise;
    const projection = await projectionPromise;
    assert.equal(response.status(), 200);
    assert.equal(projection.status(), 200);
    assert.match((await projection.json()).source, new RegExp(`parameter (?:Length|Ratio) ${name} domain [^;]+ default ${value}(?:\\.0)?(?: mm)?;`));
    const result = await response.json();
    assert.deepEqual(result.wireframe.points.find(point => point.id === pointId).coordinates, expected, `${name} evaluation: ${JSON.stringify(result.parameter_values)}`);
    await page.waitForTimeout(300);
    currentHash = await canvasHash();
    assert.notEqual(currentHash, previousHash, `${name} must change the rendered canvas`);
    previousHash = currentHash;
  }
  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await mobile.goto(process.argv[2] || 'http://127.0.0.1:3032/');
  await mobile.getByRole('textbox', { name: 'Search library' }).fill('RibFrameRectangles');
  await mobile.locator('.library-entry').filter({ hasText: 'RibFrameRectangles' }).click();
  await mobile.locator('.library-model-workspace[data-source-path="User Library/DescriptorReview/RibFrameRectangles.mt"]').waitFor();
  await mobile.locator('.tabs button').filter({ hasText: '3D' }).click();
  await mobile.locator('.three-stats').getByText('52 lines').waitFor();
  await mobile.locator('.three-scene canvas').waitFor();
  await mobile.waitForTimeout(300);
  assert.ok((await mobile.locator('.three-scene canvas').screenshot()).length > 5000, 'mobile 3D canvas must render');
  console.log('Rib frame: all five parameters update evaluation and canvas; mobile canvas renders');
} finally {
  await browser.close();
}
