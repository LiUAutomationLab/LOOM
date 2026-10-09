import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

try {
  const page = await browser.newPage();
  await page.goto(process.argv[2] || 'http://127.0.0.1:3031/');
  await page.locator('.workspace-warnings').waitFor();
  assert.match(await page.locator('.workspace-warnings').innerText(), /Node edits cannot safely rewrite/);
  await page.locator('.tabs button').filter({ hasText: 'MT source' }).click();
  const editor = page.getByRole('textbox', { name: 'Current model MT source' });
  await editor.waitFor();
  const original = await editor.inputValue();
  const invalid = original.replace(
    'x = configuration.offsetX + geometry.sectionProfile.airfoil.samples[80][0];',
    'x = 5 deg;',
  );
  assert.notEqual(invalid, original);
  await editor.fill(invalid);
  await page.locator('.source-diagnostics').waitFor();
  assert.equal(await page.getByTitle('Save MT file').isDisabled(), true);
  assert.equal(await page.getByTitle('Save library MT file').isDisabled(), true);

  let switchPrompt = '';
  page.once('dialog', async dialog => {
    switchPrompt = dialog.message();
    await dialog.dismiss();
  });
  await page.locator('.library-entry').filter({ hasText: 'PointXYZ' }).first().click();
  assert.match(switchPrompt, /Discard unsaved MT changes/);
  assert.equal(await editor.inputValue(), invalid);

  let prompt = '';
  page.once('dialog', async dialog => {
    prompt = dialog.message();
    await dialog.dismiss();
  });
  await page.getByTitle('Reload MT file').click();
  assert.match(prompt, /Discard unsaved MT changes/);
  assert.equal(await editor.inputValue(), invalid);

  page.once('dialog', dialog => dialog.accept());
  await page.getByTitle('Reload MT file').click();
  await page.waitForFunction(expected =>
    document.querySelector('textarea[aria-label="Current model MT source"]')?.value === expected,
  original);
  assert.equal(await editor.inputValue(), original);

  const baseline = await page.evaluate(async () => {
    const response = await fetch('/api/library/workspace?path=' + encodeURIComponent('User Library/DescriptorReview/ThreeSectionWing.mt'));
    return response.json();
  });
  await page.route('**/api/library/save', async route => {
    const payload = route.request().postDataJSON();
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ ...baseline, source: payload.source, saved_source: payload.source,
        content_hash: 'browser-test-hash', layout_positions: payload.node_positions }),
    });
  });
  const valid = original.replace('Three anchored cross-sections', 'Three checked cross-sections');
  assert.notEqual(valid, original);
  await editor.fill(valid);
  await page.waitForFunction(() => !document.querySelector('[title="Save MT file"]')?.disabled);
  await page.getByTitle('Save MT file').click();
  await page.waitForFunction(() => document.querySelector('.library-model-toolbar .status')?.textContent === 'MT source');
  assert.equal(await editor.inputValue(), valid);
  console.log('Editing workflow: validation, discard prompts, and save synchronization passed');
} finally {
  await browser.close();
}
