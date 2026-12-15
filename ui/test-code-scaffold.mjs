import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Run against a Studio that has User Library/Table/SimpleTable.mt:
//   STUDIO_URL=http://127.0.0.1:3061/ node test-code-scaffold.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('Code view: picking a class scaffolds the call, and a missing required input is warned about', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
    await page.goto(base);
    await page.getByLabel('Search library').fill('Table');   // the library's folders start closed: search shows the file
    await page.getByTitle(/User Library[\\/]Table[\\/]SimpleTable\.mt$/).first().click();
    await page.locator('.lens-switch').getByRole('button', { name: 'Code', exact: true }).click();
    await page.locator('.cm-editor').waitFor();
    await page.waitForFunction(() => document.querySelectorAll('.cm-line').length > 40);
    await page.locator('.cm-mt-build-dot').first().waitFor({ timeout: 60000 });   // the build's results add lines above modules: let them land before measuring
    const mirror = page.locator('.source-mirror');
    const original = await mirror.inputValue();
    const byText = text => page.locator('.cm-line', { hasText: text }).first();

    // a new line inside steps { }, then the start of a class name
    await byText('steps {').click();
    await page.keyboard.press('End');
    await page.keyboard.press('Enter');
    await page.keyboard.type('module Geometry.Solids.ExtrudedPro');
    const option = page.locator('.cm-tooltip-autocomplete li', { hasText: 'Geometry.Solids.ExtrudedProfile' });
    await option.waitFor();
    assert.match(await option.innerText(), /3 required|2 required/);   // the list says how many inputs it will ask for
    await page.waitForTimeout(150);   // CodeMirror ignores Enter for 75 ms after the list opens or changes (interactionDelay)
    await page.keyboard.press('Enter');

    // the call is written out: a free name and one line per required input
    await page.waitForFunction(() => document.querySelector('.source-mirror').value.includes('extrudedProfile.plane = Plane;'));
    let text = await mirror.inputValue();
    assert.ok(text.includes('module Geometry.Solids.ExtrudedProfile extrudedProfile;'), 'the declaration');
    assert.ok(text.includes('extrudedProfile.profile = Profile;'), 'the first required input');
    assert.ok(!text.includes('extrudedProfile.distance'), 'optional inputs are left out');

    // typing replaces the name everywhere; Tab moves to the next input
    await page.keyboard.type('tray');
    await page.waitForFunction(() => document.querySelector('.source-mirror').value.includes('tray.plane = Plane;'));
    await page.keyboard.press('Tab');
    await page.keyboard.type('outline');
    text = await mirror.inputValue();
    assert.ok(text.includes('module Geometry.Solids.ExtrudedProfile tray;') && text.includes('tray.profile = Profile;') === false && text.includes('tray.profile = '), 'name and first value');
    await page.keyboard.press('Tab');
    await page.keyboard.type('plan');
    text = await mirror.inputValue();
    assert.ok(/tray\.profile = outline;/.test(text) && /tray\.plane = plan;/.test(text), 'both inputs filled');

    // every required input is set, so no warning about it
    await page.waitForTimeout(800);
    await page.locator('.source-problems').click();
    await page.locator('.problems-panel').waitFor();   // the button opens the dock's Problems tab
    assert.doesNotMatch(await page.locator('.problems-panel').innerText(), /Required input/);
    await page.keyboard.press('Escape');

    // take one away and the editor says which
    await byText('tray.plane = plan;').click();
    await page.keyboard.press('Control+Shift+k');
    // no errors; warnings: the missing input, and `outline`, a name this test makes up that the file does not declare
    await page.waitForFunction(() => /^0\s+2$/.test(document.querySelector('.source-problems')?.innerText.replace(/\s+/g, ' ').trim() || ''));
    await page.locator('.source-problems').click();
    await page.locator('.problems-panel').waitFor();
    await page.waitForFunction(() => /Required input not set on tray: plane/.test(document.querySelector('.problems-panel')?.innerText || ''));

    // undo back to the saved file
    for (let i = 0; i < 80; i++) await page.keyboard.press('Control+z');
    await page.waitForFunction(text => document.querySelector('.source-mirror').value === text, original);
  } finally {
    await browser.close();
  }
});
