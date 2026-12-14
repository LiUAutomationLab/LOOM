import { openModel, startStudio } from './test-helpers.mjs';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});

const SOURCE_PATH = 'User Library/DescriptorReview/ThreeSectionWing.mt';
const studio = await startStudio();   // a throwaway Studio with the retired projects these tests open (DescriptorReview, ...)
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(studio.base);
  // The Studio opens on the Start page: open the retired wing, whose commented geometry Node edits cannot rewrite.
  await openModel(page, SOURCE_PATH);
  await page.locator('.workspace-warnings').waitFor({ timeout: 90000 });
  assert.match(await page.locator('.workspace-warnings').innerText(), /Node edits cannot safely rewrite/);
  await page.locator('.lens-switch button').filter({ hasText: 'Code' }).click();
  const wing = page.locator(`.library-model-workspace[data-source-path="${SOURCE_PATH}"]`);
  const editor = wing.getByRole('textbox', { name: 'Current model MT source' });
  await editor.waitFor();
  const original = await editor.inputValue();
  const invalid = original.replace(
    'x = configuration.offsetX + geometry.sectionProfile.airfoil.samples[80][0];',
    'x = 5 deg;',
  );
  assert.notEqual(invalid, original);
  await editor.fill(invalid);
  await page.locator('.source-diagnostics').waitFor();
  assert.equal(await wing.getByTitle('Save MT file').isDisabled(), true);
  assert.equal(await page.getByRole('button', { name: 'Save', exact: true }).isDisabled(), true, 'the top-bar Save is off too');

  // Opening another library entry no longer replaces the model (and so no longer asks to discard): it opens in its own tab,
  // and the wing's unsaved draft is still there when its tab is chosen again.
  let switchPrompt = '';
  page.once('dialog', async dialog => {
    switchPrompt = dialog.message();
    await dialog.dismiss();
  });
  await page.locator('.library-toggle').click();
  await page.getByLabel('Search library').fill('PointXYZ');
  await page.locator('.library-entry').filter({ hasText: 'PointXYZ' }).first().click();
  await page.locator('.library-model-workspace[data-source-path="Standard Library/Geometry/02Points/PointXYZ.mt"]').waitFor();
  assert.equal(switchPrompt, '', 'opening another file must not ask to discard the draft');
  page.removeAllListeners('dialog');
  await page.locator('.doc-tab-label').filter({ hasText: 'ThreeSectionWing' }).click();
  await editor.waitFor();
  assert.equal(await editor.inputValue(), invalid);

  const reload = async () => {   // File > Reload from disk
    await page.locator('.file-menu-button').click();
    await page.getByRole('menuitem', { name: 'Reload from disk' }).click();
  };
  let prompt = '';
  page.once('dialog', async dialog => {
    prompt = dialog.message();
    await dialog.dismiss();
  });
  await reload();
  assert.match(prompt, /Discard unsaved MT changes/);
  assert.equal(await editor.inputValue(), invalid);

  page.once('dialog', dialog => dialog.accept());
  await reload();
  for (let attempt = 0; attempt < 120 && await editor.inputValue() !== original; attempt += 1) await page.waitForTimeout(250);
  assert.equal(await editor.inputValue(), original);

  const baseline = await page.evaluate(async path => {
    const response = await fetch('/api/library/workspace?path=' + encodeURIComponent(path));
    return response.json();
  }, SOURCE_PATH);
  let saved = null;
  await page.route('**/api/library/save', async route => {
    const payload = route.request().postDataJSON();
    saved = payload.source;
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
  await page.locator('.status-state').filter({ hasText: 'Modified' }).waitFor();
  // The top bar's Save (the code panel's own Save MT file button sits under the warnings banner in this model)
  const save = page.getByRole('button', { name: 'Save', exact: true });
  await page.waitForFunction(button => !button.disabled, await save.elementHandle());
  await save.click();
  await page.locator('.status-state').filter({ hasText: /^Saved$/ }).waitFor();
  assert.equal(saved, valid, 'the edited source is what was saved');
  assert.equal(await editor.inputValue(), valid);
  console.log('Editing workflow: validation, discard prompts, and save synchronization passed');
} finally {
  await browser.close();
  studio.stop();
}
