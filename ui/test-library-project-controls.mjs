import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 850 } });
    await page.goto(process.argv[2] || 'http://127.0.0.1:3032/');
    await page.locator('[data-library-root="Standard Library"]').waitFor();
    await page.locator('[data-library-root="Standard Library"] .library-folder').nth(1).waitFor();
    assert.equal(await page.locator('[data-library-root="User Library"]').count(), 1);
    assert.ok(await page.locator('[data-library-root="Standard Library"] .library-folder').count() > 1);
    assert.ok(await page.locator('[data-library-root="User Library"] .library-folder').count() > 1);
    for (const label of ['New project', 'New MT file', 'Import CPACS']) {
      const button = page.getByRole('button', { name: label, exact: true }).first();
      const box = await button.boundingBox();
      assert.ok(box && box.x >= 0 && box.x + box.width <= width, `${label} fits at ${width}px`);
      await button.click();
      await page.getByRole('dialog').waitFor();
      if (label === 'New project') assert.equal(await page.getByRole('textbox', { name: 'Project name' }).count(), 1);
      if (label === 'New MT file') {
        assert.match(await page.getByRole('textbox', { name: 'New MT source' }).inputValue(), /module Geometry.Points.PointXYZ start/);
        assert.equal(await page.getByLabel('MT file project').inputValue(), '');
        assert.match(await page.getByRole('dialog').locator('.library-path').textContent(), /User Library\/NewModel\/NewModel\.mt/);
      }
      if (label === 'Import CPACS') {
        assert.equal(await page.getByLabel('CPACS XML file').count(), 1);
        assert.equal(await page.getByLabel('Import project').inputValue(), '');
        assert.match(await page.getByRole('dialog').locator('.library-path').textContent(), /User Library\/ImportedAircraft\/ImportedAircraft\.mt/);
      }
      await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
    }
    const userFile = page.locator('.library-leaf[data-source-path="User Library/DescriptorReview/ThreeSectionWing.mt"]');
    await userFile.waitFor();
    await userFile.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Delete file' }).click();
    assert.match(await page.getByRole('dialog').textContent(), /Delete ThreeSectionWing\.mt/);
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    await page.getByTitle('Delete this MT file').click();
    assert.match(await page.getByRole('dialog').textContent(), /Delete ThreeSectionWing\.mt/);
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    const folder = page.locator('.library-folder-row[data-folder-path="User Library/DescriptorReview/library"]');
    await folder.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Delete folder' }).click();
    assert.match(await page.getByRole('dialog').textContent(), /Delete folder library/);
    await page.getByLabel('Confirm folder name').fill('wrong');
    assert.equal(await page.getByRole('dialog').getByRole('button', { name: 'Delete folder' }).isDisabled(), true);
    await page.getByLabel('Confirm folder name').fill('library');
    assert.equal(await page.getByRole('dialog').getByRole('button', { name: 'Delete folder' }).isEnabled(), true);
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    await page.getByTitle('Folder options: User Library/DescriptorReview/library').click();
    await page.getByRole('menuitem', { name: 'Delete folder' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    await page.close();
  }
  console.log('Library dialogs and file/folder deletion controls render on desktop and mobile');
} finally {
  await browser.close();
}
