import { startStudio } from './test-helpers.mjs';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
});
const studio = await startStudio();   // a throwaway Studio with the retired projects these tests open (DescriptorReview, ...)
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 850 } });
    await page.goto(studio.base);
    // The top bar's Library button opens the panel (it starts shut in a narrow window).
    const showLibrary = async () => {
      if (await page.locator('.library-toggle').getAttribute('aria-pressed') !== 'true') await page.locator('.library-toggle').click();
      await page.locator('[data-library-root="Standard Library"]').waitFor();
    };
    await showLibrary();
    // the sections start closed (Standard, Samples, Projects, References): open the two that hold folders
    for (const root of ['Standard Library', 'User Library']) {
      const section = page.locator(`[data-library-root="${root}"] > .library-folder`);
      await section.click();
      await page.waitForFunction(button => button.getAttribute('aria-expanded') === 'true', await section.elementHandle());
    }
    await page.locator('[data-library-root="Standard Library"] .library-folder').nth(1).waitFor();
    assert.equal(await page.locator('[data-library-root="User Library"]').count(), 1);
    assert.equal(await page.locator('[data-library-root]').count(), 5, 'Standard, Samples, Drafts, Projects and References');
    assert.ok(await page.locator('[data-library-root="Standard Library"] .library-folder').count() > 1);
    assert.ok(await page.locator('[data-library-root="User Library"] .library-folder').count() > 1);
    // The New menu is now the top bar's File menu.
    for (const label of ['New project', 'New MT file']) {
      await page.getByRole('button', { name: 'File', exact: true }).click();
      const button = page.getByRole('menuitem', { name: label, exact: true });
      const box = await button.boundingBox();
      assert.ok(box && box.x >= 0 && box.x + box.width <= width, `${label} fits at ${width}px`);
      await button.click();
      if (label === 'New MT file') {   // a blank draft opens at once; the dialog comes when it is said what the file is (blankFile.js)
        await page.locator('.blank-file-bar').getByRole('button', { name: 'Part', exact: true }).click();
      }
      await page.getByRole('dialog').waitFor();
      if (label === 'New project') assert.equal(await page.getByRole('textbox', { name: 'Project name' }).count(), 1);
      if (label === 'New MT file') {
        await page.getByRole('dialog').locator('.dlg-code-toggle').click();   // the code is folded until it is asked for
        const starter = await page.getByRole('textbox', { name: 'New MT source' }).inputValue();   // the starter: one point at the origin
        assert.match(starter, /^MT NewModel \{/);
        assert.match(starter, /module Geometry\.Points\.PointXYZ origin;/);
        assert.equal(await page.getByLabel('MT file project').inputValue(), '');   // no project was open: one of its own
        assert.match(await page.getByRole('dialog').locator('.dlg-path').textContent(), /User Library›NewModel›NewModel\.mt/);
      }
      await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
      await page.getByRole('dialog').waitFor({ state: 'detached' });
    }
    await showLibrary();      // the blank file opened a model, which shuts the Library in a narrow window
    // only the most recently changed projects are listed until more are asked for; DescriptorReview's folder starts closed
    for (let more = 0; more < 10 && !await page.locator('.library-folder-row[data-folder-path="User Library/DescriptorReview"]').count(); more += 1) await page.locator('[data-library-root="User Library"] > .library-more button').first().click();
    await page.locator('.library-folder-row[data-folder-path="User Library/DescriptorReview"] > .library-folder').click();
    const userFile = page.locator('.library-leaf[data-source-path="User Library/DescriptorReview/RibFrameRectangles.mt"]');
    await userFile.waitFor();
    await userFile.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Delete file' }).click();
    assert.match(await page.getByRole('dialog').textContent(), /Delete RibFrameRectangles\.mt/);
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    const folder = page.locator('.library-folder-row[data-folder-path="User Library/DescriptorReview/library"]');
    await folder.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Delete folder' }).click();
    assert.match(await page.getByRole('dialog').textContent(), /Delete folder library/);
    // no name to type any more: it goes to the trash, and can be restored
    assert.match(await page.getByRole('dialog').textContent(), /Trash in the Library/);
    assert.equal(await page.getByRole('dialog').getByRole('button', { name: 'Delete folder' }).isEnabled(), true);
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    await page.getByTitle('Folder options: User Library/DescriptorReview/library').click();
    await page.getByRole('menuitem', { name: 'Delete folder' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    // The open model's delete control (it was a toolbar button, "Delete this MT file") is now File > Delete this file…
    await userFile.locator('.library-entry').click();
    await page.locator('.library-model-workspace[data-source-path="User Library/DescriptorReview/RibFrameRectangles.mt"]').waitFor();
    await page.getByRole('button', { name: 'File', exact: true }).click();
    await page.getByRole('menuitem', { name: 'Delete this file…' }).click();
    assert.match(await page.getByRole('dialog').textContent(), /Delete RibFrameRectangles\.mt/);
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
    await page.getByRole('dialog').waitFor({ state: 'detached' });
    await page.close();
  }
  console.log('Library dialogs and file/folder deletion controls render on desktop and mobile');
} finally {
  await browser.close();
  studio.stop();
}
