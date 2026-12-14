// Takes the pictures used on the README home page, from a running Studio:
//   node readme-screenshots.mjs http://127.0.0.1:3031/ ../docs/images [name ...]
import { chromium } from 'playwright-core';

const base = process.argv[2] || 'http://127.0.0.1:3031/';
const out = process.argv[3] || '../docs/images';
const wanted = process.argv.slice(4);
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
const shot = async name => { await page.screenshot({ path: `${out}/${name}.png` }); console.log('saved', name); };
const view = title => page.locator(`button[title="${title}"], button[aria-label="${title}"]`).first().click();
const open = async (model, file) => {   // file: pick the entry whose path ends with it, when several names match (ToolBox, CantileverToolBox)
  const search = page.getByRole('textbox', { name: 'Search library' });
  if (!(await search.isVisible())) await page.locator('.library-toggle').click();
  await search.fill(model);
  const entries = page.locator('.library-entry');
  await (file ? entries.filter({ has: page.locator('xpath=self::*') }).and(page.locator(`[title$="/${file}"], [title$="\\\\${file}"]`)) : entries.filter({ hasText: model })).first().click();
  await page.locator('.library-model-workspace').first().waitFor({ timeout: 120000 });
  await page.locator('.three-stats').first().waitFor({ timeout: 240000 }).catch(() => console.log('no stats for', model));
  await page.waitForTimeout(2500);
};
const run = async (name, fn) => {
  if (wanted.length && !wanted.includes(name)) return;
  try { await fn(); } catch (error) { console.log('FAILED', name, String(error).split('\n')[0]); }
};
try {
  await page.goto(base);
  await page.waitForTimeout(2500);
  await run('home', async () => { await page.locator('.start-home').click().catch(() => {}); await page.waitForTimeout(800); await shot('home'); });
  await run('toolbox-3d', async () => {   // the README's main picture: the ToolBox in dark mode, zoomed in so the product fills the view
    await page.emulateMedia({ colorScheme: 'dark' });
    await open('ToolBox', 'ToolBox.mt');
    for (let i = 0; i < Number(process.env.ZOOM_STEPS || 2); i++) { await view('Zoom in'); await page.waitForTimeout(400); }
    await page.mouse.move(620, 540);   // then a little more with the wheel, aimed at the box so it grows without being cut off
    await page.mouse.wheel(0, -Number(process.env.WHEEL || 160));
    await page.mouse.move(1100, 260);   // off the model, so nothing is highlighted and no tooltip shows
    await page.waitForTimeout(1500);
    await shot('toolbox-3d');
    await page.emulateMedia({ colorScheme: 'light' });
  });
  await run('bicycle-3d', async () => { await open('Bicycle'); await shot('bicycle-3d'); });
  await run('bicycle-code', async () => { await view('Code'); await page.waitForTimeout(1500); await shot('bicycle-code'); });
  await run('truss-nodes', async () => { await open('B2SimpleTruss'); await view('Node modeller'); await page.waitForTimeout(2500); await shot('truss-nodes'); });
  await run('truss-graph', async () => { await view('Knowledge graph'); await page.waitForTimeout(2500); await shot('truss-graph'); });
  await run('truss-split', async () => { await view('Code and 3D side by side: select in one and the other follows'); await page.waitForTimeout(2500); await shot('truss-split'); });
  await run('kernel-3d', async () => { await open('KernelShowcase'); await view('3D'); await page.waitForTimeout(2000); await shot('kernel-3d'); });
  await run('learn', async () => { await page.locator('.learn-toggle').click(); await page.waitForTimeout(1500); await shot('learn'); await page.locator('.learn-toggle').click(); });
  await run('sheet-metal', async () => { await open('SheetMetalBracketDemo'); await view('3D'); await page.waitForTimeout(2000); await shot('sheet-metal'); });
  await run('palette', async () => { await page.keyboard.press('Control+k'); await page.waitForTimeout(800); await shot('palette'); await page.keyboard.press('Escape'); });
} finally {
  await browser.close();
}
