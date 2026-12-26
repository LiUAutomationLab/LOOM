// Folders in the Library with a real mouse: make one, drag projects in and out, rename, remove. It changes the library's folder list, so run it
// against a Studio on a scratch library that holds Table and SoccerBall:   STUDIO_URL=http://127.0.0.1:3272/ node test-library-groups-browser.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

const url = process.argv[2] || process.env.STUDIO_URL, executablePath = process.env.CHROME_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

test('projects are grouped in folders by dragging and by the menu', { skip: !url }, async context => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await (await browser.newContext({ viewport: { width: 1400, height: 900 } })).newPage();
    await page.goto(url); await page.waitForTimeout(1500);
    if (await page.locator('.library-panel.collapsed').count()) await page.locator('.library-toggle').click();
    const groups = () => page.evaluate(() => fetch('/api/library').then(reply => reply.json()).then(data => data.groups));
    if ((await groups()).length) { context.skip('this library has folders of its own'); return; }
    const inGroup = async name => (await groups()).find(row => row.name === name)?.projects;
    const until = async (check, said) => { for (let i = 0; i < 50; i++) { if (await check()) return; await page.waitForTimeout(100); } assert.fail(said); };
    const project = name => page.locator(`[data-folder-path="User Library/${name}"] > .library-folder`), group = name => page.locator(`[data-library-group="${name}"]`);
    const head = page.locator('[data-library-root="User Library"] > .library-folder');
    await page.locator('.library-new-folder').click();
    await page.locator('.library-name-row input').fill('Drag trial'); await page.keyboard.press('Enter');
    await group('Drag trial').waitFor();
    for (const name of ['Table', 'SoccerBall']) { await project(name).dragTo(group('Drag trial')); await until(async () => (await inGroup('Drag trial')).includes(name), `${name} was not dragged in`); }
    assert.equal(await project('Table').count(), 1, 'a project stands in one place');
    assert.equal(await group('Drag trial').locator('.project-row').count(), 2);
    await project('Table').dragTo(head); await until(async () => !(await inGroup('Drag trial')).includes('Table'), 'Table was not dragged out');
    await group('Drag trial').locator('> .library-folder-row').click({ button: 'right' }); await page.getByRole('menuitem', { name: 'Rename…' }).click();
    await page.locator('.library-name-row input').fill('Renamed trial'); await page.keyboard.press('Enter');
    await group('Renamed trial').locator('.project-row').waitFor();   // still open, the project still in it
    await group('Renamed trial').locator('> .library-folder-row').click({ button: 'right' }); await page.getByRole('menuitem', { name: 'Rename…' }).click();
    await page.locator('.library-name-row input').fill('Never'); await page.keyboard.press('Escape');
    await group('Renamed trial').locator('> .library-folder-row').waitFor();
    await group('Renamed trial').locator('> .library-folder-row').click({ button: 'right' }); await page.getByRole('menuitem', { name: 'Remove folder' }).click();
    await until(async () => !(await inGroup('Renamed trial')), 'the folder was not removed');
    assert.equal(await project('SoccerBall').count(), 1);
  } finally { await browser.close(); }
});
