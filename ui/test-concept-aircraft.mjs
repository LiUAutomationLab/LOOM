import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from 'playwright-core';
import { openByName, startStudio } from './test-helpers.mjs';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

const studio = await startStudio();
const url = studio.base;

async function openAircraft(viewport) {
  const page = await browser.newPage({ viewport });
  await page.goto(url);
  await openByName(page, 'ConceptAircraft');
  await page.locator('.library-model-workspace[data-source-path="User Library/ConceptAircraft/ConceptAircraft.mt"]').waitFor();
  await page.locator('.lens-switch button').filter({ hasText: '3D' }).click();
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
  await openByName(page, 'User Library/ConceptAircraft/library/Wing.mt');
  await page.locator('.library-model-workspace[data-source-path="User Library/ConceptAircraft/library/Wing.mt"]').waitFor();
  await page.locator('.lens-switch button').filter({ hasText: '3D' }).click();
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
  const done = desktop.waitForResponse(response => response.url().endsWith('/api/library/configuration'));
  const field = desktop.getByRole('spinbutton', { name: 'Parameter rootUpperStartStrength' });
  await field.fill('1.4'); await field.press('Enter');
  const response = await done;
  assert.equal(response.status(), 200);
  const edited = await response.json(), editedWorkspace = edited.value || edited;
  assert.match(editedWorkspace.source, /parameter Real rootUpperStartStrength domain \[0, 3\] default 1\.4;/);
  assert.match(editedWorkspace.source, /module ConceptAircraft\.library\.Fuselage fuselage/);
  assert.match(editedWorkspace.source, /module ConceptAircraft\.library\.Wing wing/);
  const curve = editedWorkspace.geometry.wireframe.curves.find(item => item.id === 'airframe_wing_root_upper');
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
  const wingDone = wingDesktop.waitForResponse(response => response.url().endsWith('/api/library/configuration'));
  const wingField = wingDesktop.getByRole('spinbutton', { name: 'Parameter wingSpan' });
  await wingField.fill('10000'); await wingField.press('Enter');   // 10 m: lengths show in document units (mm)
  const wingEvaluation = await wingDone;
  assert.equal(wingEvaluation.status(), 200);
  const wingBody = await wingEvaluation.json();
  const wingPoints = (wingBody.value || wingBody).geometry.wireframe.points;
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
  studio.stop();
}
