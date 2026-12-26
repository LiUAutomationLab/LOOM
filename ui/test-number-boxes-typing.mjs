// The number boxes that follow while they are typed in take what is typed (NumberInput.jsx): a minus sign first, decimals with a point or a comma, a pasted
// value; an emptied or unreadable box goes back to its last value. Real key presses, one case set per box (Jog joints: test-robotics-jog-typing.mjs).
// Run: node run-tests.mjs --browser URL test-number-boxes-typing.mjs (starts its own throwaway Studio; needs ui/dist built)
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openByName, startStudio } from './test-helpers.mjs';

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const wrong = [], tally = [], errors = [];

// what is done to the box (it holds 15 and all of it is selected), how it is left, what it then shows
const type = text => ['type', text], paste = text => ['paste', text];
const CASES = [
  ['-60, Enter', type('-60'), 'Enter', '-60'], ['-60, left', type('-60'), 'Tab', '-60'], ['-0.5, left', type('-0.5'), 'Tab', '-0.5'],
  ['12.05, left', type('12.05'), 'Tab', '12.05'], ['12,5, Enter', type('12,5'), 'Enter', '12.5'], ['-0,5, left', type('-0,5'), 'Tab', '-0.5'], ['1,234, left', type('1,234'), 'Tab', '1.234'],
  ['-60 pasted', paste('-60'), 'Tab', '-60'], ['1,234 pasted', paste('1,234'), 'Tab', '1.234'], ['1,234.5 pasted is not a number here', paste('1,234.5'), 'Tab', '15'],
  ['emptied, left', ['press', 'Delete'], 'Tab', '15'], ['- alone, left', type('-'), 'Tab', '15'], ['arrow up', ['press', 'ArrowUp'], 'Tab', null],
];

async function boxTakes(page, name, box, { step = 1, held = {} } = {}) {
  await box.waitFor();
  page.setDefaultTimeout(5000);
  let failed = 0;
  for (const [what, [how, text], leave, usual] of CASES) {
    const expected = held[what] ?? usual ?? String(15 + step);
    if (!await box.count()) { failed += 1; wrong.push(`${name}: ${what}`); console.log(`FAIL ${name}: ${what}: the box has gone`); continue; }
    await box.fill('15'); await page.keyboard.press('Tab');
    await box.focus(); await page.keyboard.press('Control+A');
    if (how === 'type') await page.keyboard.type(text, { delay: 15 });
    else if (how === 'press') await page.keyboard.press(text);
    else { await page.evaluate(value => navigator.clipboard.writeText(value), text); await page.keyboard.press('Control+V'); }
    await page.keyboard.press(leave); await page.waitForTimeout(80);
    const shown = await box.count() ? await box.inputValue() : 'nothing: the box has gone';
    if (shown !== expected) { failed += 1; wrong.push(`${name}: ${what}`); console.log(`FAIL ${name}: ${what}: shows ${shown || '(empty)'}, expected ${expected}`); }
  }
  page.setDefaultTimeout(60000);
  tally.push(`${failed ? 'FAIL' : 'ok  '} ${name}: ${CASES.length - failed} of ${CASES.length}`);
}

async function tab(work, open) {      // each panel in its own page, side by side
  const context = await browser.newContext({ viewport: { width: 1500, height: 950 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await context.newPage(); page.setDefaultTimeout(60000);
  page.on('pageerror', error => errors.push(error.message));
  if (open) await open(page);
  await page.goto(studio.base);
  await openByName(page, 'User Library/Robotics/UR10e.mt');
  await page.locator('.browser-tree').getByText('Features').first().waitFor({ timeout: 90000 });
  // the model is drawn again as the loading card goes: the place of a section is a share of the drawn size, so its number moves with a redraw
  await page.locator('.model-loading').waitFor({ state: 'detached', timeout: 90000 });
  await page.waitForFunction(() => {
    const drawn = document.querySelector('[data-scene-updates]')?.dataset.sceneUpdates, seen = window.mtDrawn;
    if (!drawn || seen?.drawn !== drawn) { window.mtDrawn = { drawn, at: performance.now() }; return false; }
    return performance.now() - seen.at > 1500;
  }, null, { polling: 100, timeout: 90000 });
  const fire = (name, detail) => page.evaluate(([event, value]) => window.dispatchEvent(new CustomEvent(event, { detail: value })), [name, detail]);
  const act = action => fire('mt-action', { action });
  await work(page, fire, act);
  await context.close();
}

try {
  await tab(async (page, fire) => {
    await fire('mt-view-command', { action: 'view:section:x' });
    await boxTakes(page, 'Section view, place', page.getByLabel('Section at (mm)'));
    await fire('mt-view-command', { action: 'section:plane', origin: [0, 0, 0], normal: [0, 0, 1] });
    await boxTakes(page, 'Section view, offset from a face', page.getByLabel('Offset from the face (mm)'));
  });
  await tab(async (page, fire, act) => {
    await act('inspect:section');
    await boxTakes(page, 'Analysis, number', page.getByLabel('Offset (mm)', { exact: true }));
    await page.getByLabel('Through the middle of the model').uncheck();
    await boxTakes(page, 'Analysis, vector', page.getByLabel('Point (mm) x'));
    await act('inspect:interference');
    await page.getByLabel('Parts closer than').check();
    const over = Object.fromEntries(['-60, Enter', '-60, left', '-0.5, left', '-0,5, left', '-60 pasted'].map(what => [what, '15']));      // a clearance is more than 0: the tick turns it off
    await boxTakes(page, 'Analysis, clearance', page.getByLabel(/^Clearance \(/), { held: over });
    const clearance = page.getByLabel(/^Clearance \(/);      // 0 on the way to 0.5 must not take the box away
    if (await clearance.count()) await clearance.focus();
    await page.keyboard.press('Control+A'); await page.keyboard.type('0.5', { delay: 30 }); await page.keyboard.press('Tab');
    if (await clearance.count() !== 1 || await clearance.inputValue() !== '0.5') { wrong.push('Analysis, clearance: 0.5'); console.log('FAIL Analysis, clearance: 0.5'); }
  });
  await tab(async (page, fire) => {
    await fire('mt-view-command', { action: 'view:studio-render' });
    await page.waitForTimeout(600);
    await boxTakes(page, 'Render, azimuth', page.getByLabel('Azimuth in degrees'), { step: 5 });
    await boxTakes(page, 'Render, elevation', page.getByLabel('Elevation in degrees'), { step: 1 });      // its steps count from -89: 15 goes to 16
  });
  await tab(async (page, fire) => {
    await fire('mt-camera-command', { command: 'open' });
    await boxTakes(page, 'Camera, position', page.getByLabel('Position X'), { step: 0.01 });
    await boxTakes(page, 'Camera, target', page.getByLabel('Target Z'), { step: 0.01 });
  });
  await tab(async (page, fire, act) => {
    await act('preferences:design');
    const kept = { '-60, Enter': '15', '-60, left': '15', '-0.5, left': '0', '-0,5, left': '0', '-60 pasted': '15' };      // 0 to 1000: a value outside is not taken (-0, on the way to -0.5, is 0)
    await boxTakes(page, 'Preferences, grid spacing', page.locator('[id="pref-sketch.gridSpacing"]'), { held: kept });
  });
  await tab(async page => {
    await page.getByTitle(/^Workspace: which toolbar tabs/).click();
    await page.getByRole('menuitemradio', { name: /^Agentic/ }).click();
    await boxTakes(page, 'Agentic Spec value', page.getByLabel('Width value'));
  }, async page => {
    await page.addInitScript(() => localStorage.setItem('mt-agentic.tab', 'proposals'));
    await page.route('**/api/harness/spec?**', route => route.fulfill({ json: { reader: null, instructions: [], status: { status: 'done' },      // a spec as a reader leaves it, without a model
      spec: { title: 'Plate', features: [], check: { ok: true }, dimensions: [{ id: 'd1', name: 'Width', view: 'front', value: 15, confidence: 'sure' }] } } }));
  });
} finally {
  console.log(tally.join('\n'));
  await browser.close();
  await studio.stop();
}
assert.deepEqual(errors, []);
assert.deepEqual(wrong, [], 'typed values that did not arrive');
console.log('number boxes: ok');
