import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  page.setDefaultTimeout(60000);
  const errors = [], writes = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (/\/api\/library\/(save|create|delete)$/.test(request.url())) writes.push(request.url());
  });
  await mkdir('output/library-health', { recursive: true });
  await page.goto(process.env.STUDIO_URL || 'http://127.0.0.1:3031/');
  for (const [path, label] of [
    ['WingConfigurator/library/WingRib.mt', 'configurator-rib'],
    ['WingTutorial/WingRib.mt', 'tutorial-rib'],
    ['WingConfigurator/WingConfigurator.mt', 'wing-configurator'],
    ['AircraftConfigurator/AircraftConfigurator.mt', 'aircraft-configurator'],
  ]) {
    const relative = 'User Library/' + path;
    await page.getByRole('textbox', { name: 'Search library' }).fill(path.split('/').at(-1).replace('.mt', ''));
    await page.locator(`.library-leaf[data-source-path="${relative}"] .library-entry`).click();
    await page.locator(`.library-model-workspace[data-source-path="${relative}"]`).waitFor();
    await page.getByRole('button', { name: '3D', exact: true }).click();
    await page.waitForFunction(() => Number(document.querySelector('.three-scene')?.dataset.meshCount) > 0);
    const scene = page.locator('.three-scene');
    await scene.locator('canvas').waitFor();
    await page.waitForFunction(() => !document.querySelector('.three-stats .spin'));
    const png = await scene.locator('canvas').screenshot();
    const colored = await page.evaluate(async base64 => {
      const image = new Image();
      image.src = `data:image/png;base64,${base64}`;
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = image.width; canvas.height = image.height;
      const context = canvas.getContext('2d');
      context.drawImage(image, 0, 0);
      const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
      let count = 0;
      for (let offset = 0; offset < pixels.length; offset += 4) {
        const [r, g, b] = pixels.subarray(offset, offset + 3);
        if (Math.max(r, g, b) - Math.min(r, g, b) > 35 && Math.min(r, g, b) < 180) count++;
      }
      return count;
    }, png.toString('base64'));
    assert.ok(colored > 500, `${relative}: expected visible model pixels, got ${colored}`);
    await page.screenshot({ path: `output/library-health/${label}.png` });
    await page.getByRole('button', { name: 'Node modeller', exact: true }).click();
    await page.getByRole('region', { name: 'MT body graph' }).locator('.react-flow__node').first().waitFor();
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(writes, []);
  console.log('Both WingRib classes, WingConfigurator and AircraftConfigurator render geometry and node graphs without source writes.');
} finally {
  await browser.close();
}
