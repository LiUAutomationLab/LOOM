import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

const url = process.argv[2] || 'http://127.0.0.1:3032/';

async function openAircraft(viewport) {
  const page = await browser.newPage({ viewport });
  await page.goto(url);
  await page.getByRole('textbox', { name: 'Search library' }).fill('ConceptAircraft');
  await page.locator('.library-entry').filter({ hasText: 'ConceptAircraft' }).click();
  await page.locator('.library-model-workspace[data-source-path="User Library/ConceptAircraft/ConceptAircraft.mt"]').waitFor();
  await page.locator('.tabs button').filter({ hasText: '3D' }).click();
  await page.locator('.three-stats').getByText('21 points').waitFor();
  await page.locator('.three-stats').getByText('18 lines').waitFor();
  await page.locator('.three-stats').getByText('7 curves').waitFor();
  await page.locator('.three-scene canvas').waitFor();
  await page.waitForTimeout(300);
  return page;
}

async function openWing(viewport) {
  const page = await browser.newPage({ viewport });
  await page.goto(url);
  await page.getByRole('textbox', { name: 'Search library' }).fill('ConceptAircraft.library.Wing');
  await page.locator('.library-leaf[data-source-path="User Library/ConceptAircraft/library/Wing.mt"] .library-entry').click();
  await page.locator('.library-model-workspace[data-source-path="User Library/ConceptAircraft/library/Wing.mt"]').waitFor();
  await page.locator('.tabs button').filter({ hasText: '3D' }).click();
  await page.locator('.three-stats').getByText('4 points').waitFor();
  await page.locator('.three-stats').getByText('2 lines').waitFor();
  await page.locator('.three-stats').getByText('4 curves').waitFor();
  await page.locator('.three-scene canvas').waitFor();
  await page.waitForTimeout(300);
  return page;
}

const hash = async page => createHash('sha256').update(await page.locator('.three-scene canvas').screenshot()).digest('hex');
const coloredPixels = async page => {
  const png = await page.locator('.three-scene canvas').screenshot();
  return page.evaluate(async base64 => {
    const image = new Image();
    image.src = `data:image/png;base64,${base64}`;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext('2d');
    context.drawImage(image, 0, 0);
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
    let count = 0;
    for (let offset = 0; offset < pixels.length; offset += 4) {
      const [red, green, blue] = pixels.subarray(offset, offset + 3);
      if (green > red * 1.12 && green > blue * 1.02 && red < 150) count++;
    }
    return count;
  }, png.toString('base64'));
};

try {
  const desktop = await openAircraft({ width: 1440, height: 900 });
  assert.ok(await coloredPixels(desktop) > 100, 'desktop canvas needs visible model pixels');
  const before = await hash(desktop);
  const responsePromise = desktop.waitForResponse(response =>
    response.url().endsWith('/api/library/evaluate') &&
    JSON.parse(response.request().postData()).parameter_values.airframe_root_upper_start_strength === 1.4);
  const sourcePromise = desktop.waitForResponse(response =>
    response.url().endsWith('/api/library/project') &&
    JSON.parse(response.request().postData()).geometry.parameters.some(parameter =>
      parameter.id === 'airframe_root_upper_start_strength' && parameter.default_value === 1.4));
  await desktop.getByRole('spinbutton', { name: 'rootUpperStartStrength' }).fill('1.4');
  const response = await responsePromise;
  const sourceResponse = await sourcePromise;
  assert.equal(response.status(), 200);
  assert.equal(sourceResponse.status(), 200);
  assert.match((await sourceResponse.json()).source,
               /parameter Real rootUpperStartStrength domain \[0, 3\] default 1\.4;/);
  assert.match((await sourceResponse.json()).source, /module ConceptAircraft\.library\.Fuselage fuselage/);
  assert.match((await sourceResponse.json()).source, /module ConceptAircraft\.library\.Wing wing/);
  const curve = (await response.json()).wireframe.curves.find(item => item.id === 'airframe_wing_root_upper');
  assert.equal(curve.points.length, 33);
  await desktop.waitForTimeout(300);
  assert.notEqual(await hash(desktop), before, 'tangent strength must update the 3D canvas');

  if (process.env.CONCEPT_SCREENSHOT_DIR) {
    mkdirSync(process.env.CONCEPT_SCREENSHOT_DIR, { recursive: true });
    await desktop.locator('.three-scene canvas').screenshot({
      path: join(process.env.CONCEPT_SCREENSHOT_DIR, 'concept-aircraft-desktop.png'),
    });
  }

  const mobile = await openAircraft({ width: 390, height: 844 });
  assert.ok(await coloredPixels(mobile) > 20, 'mobile canvas needs visible model pixels');
  assert.ok((await mobile.locator('.three-scene canvas').screenshot()).length > 5000,
            'mobile 3D canvas must render');
  if (process.env.CONCEPT_SCREENSHOT_DIR) {
    await mobile.locator('.three-scene canvas').screenshot({
      path: join(process.env.CONCEPT_SCREENSHOT_DIR, 'concept-aircraft-mobile.png'),
    });
  }
  const wingDesktop = await openWing({ width: 1440, height: 900 });
  assert.ok(await coloredPixels(wingDesktop) > 100, 'standalone wing needs visible desktop model pixels');
  const wingBefore = await hash(wingDesktop);
  const wingResponse = wingDesktop.waitForResponse(response =>
    response.url().endsWith('/api/library/evaluate') &&
    JSON.parse(response.request().postData()).parameter_values.geometry_wing_span === 10);
  await wingDesktop.getByRole('spinbutton', { name: 'wingSpan' }).fill('10');
  const wingEvaluation = await wingResponse;
  assert.equal(wingEvaluation.status(), 200);
  const wingPoints = (await wingEvaluation.json()).wireframe.points;
  assert.equal(wingPoints.find(point => point.id === 'geometry_tip_leading').coordinates[1], 11.0625);
  await wingDesktop.waitForTimeout(300);
  assert.notEqual(await hash(wingDesktop), wingBefore, 'wingSpan must update the standalone 3D canvas');
  const wingMobile = await openWing({ width: 390, height: 844 });
  assert.ok(await coloredPixels(wingMobile) > 20, 'standalone wing needs visible mobile model pixels');
  if (process.env.CONCEPT_SCREENSHOT_DIR) {
    await wingDesktop.locator('.three-scene canvas').screenshot({
      path: join(process.env.CONCEPT_SCREENSHOT_DIR, 'wing-desktop.png'),
    });
    await wingMobile.locator('.three-scene canvas').screenshot({
      path: join(process.env.CONCEPT_SCREENSHOT_DIR, 'wing-mobile.png'),
    });
  }
  console.log('ConceptAircraft and Wing: desktop/mobile wireframes render; tangent edit updates source and 3D');
} finally {
  await browser.close();
}
