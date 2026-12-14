import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const python = process.env.PYTHON_PATH || path.join(repo, '.venv', 'Scripts', 'python.exe');

async function freePort() {
  const server = net.createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

test('3D Ctrl-click creates a reusable group in the project library', async () => {
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'mt-group-test-'));
  const library = path.join(temporary, 'model_library');
  fs.cpSync(path.join(repo, 'model_library'), library, { recursive: true });
  fs.cpSync(path.join(repo, 'tests', 'fixtures', 'removed_models'), library, { recursive: true });
  const project = path.join(library, 'User Library', 'SelectionDemo');
  fs.mkdirSync(path.join(project, 'library'), { recursive: true });
  const original = fs.readFileSync(path.join(library, 'User Library', 'Examples', 'Geometry', '01PointAndLine', 'PointLineExample.mt'), 'utf8');
  fs.writeFileSync(path.join(project, 'SelectionDemo.mt'), original.replace('MT PointLineExample', 'MT SelectionDemo'), 'utf8');
  const port = await freePort();
  const server = spawn(python, ['-m', 'mtstudio.studio.studio_server', '--port', String(port), '--library-root', library,
    '--static', path.join(repo, 'ui', 'dist')], { cwd: repo, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  let browser;
  try {
    await Promise.race([
      new Promise((resolve, reject) => {
        server.stdout.on('data', chunk => { if (String(chunk).includes('MT-only Studio running')) resolve(); });
        server.once('exit', code => reject(new Error(`Test studio exited: ${code}`)));
      }),
      new Promise((_, reject) => setTimeout(() => reject(new Error('Test studio did not start')), 10000)),
    ]);
    browser = await chromium.launch({
      executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
      headless: true,
    });
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(`http://127.0.0.1:${port}/`);
    await page.getByRole('textbox', { name: 'Search library' }).fill('SelectionDemo');
    await page.locator('.library-entry').filter({ hasText: 'SelectionDemo' }).click();
    await page.locator('.lens-switch button').filter({ hasText: '3D' }).click();
    await page.locator('.three-stats').getByText('2 points').waitFor();
    const canvas = page.locator('.three-scene canvas');
    const box = await canvas.boundingBox();
    const hits = new Map();
    for (let y = box.y + box.height * .2; y < box.y + box.height * .8 && hits.size < 2; y += 14) {
      for (let x = box.x + box.width * .2; x < box.x + box.width * .8 && hits.size < 2; x += 14) {
        await page.mouse.move(x, y);
        const id = await page.evaluate(() => document.querySelector('.three-object-tooltip')?.getAttribute('data-object-id'));
        if (id && !hits.has(id)) hits.set(id, { x, y });
      }
    }
    // The points are small dots and the coarse sweep can miss them: sweep a band around the first hit more finely.
    if (hits.size < 2) {
      const [{ x: hx, y: hy }] = [...hits.values()];
      for (let y = hy - 30; y <= hy + 60 && hits.size < 2; y += 4) {
        for (let x = box.x + box.width * .2; x < box.x + box.width * .8 && hits.size < 2; x += 4) {
          await page.mouse.move(x, y);
          const id = await page.evaluate(() => document.querySelector('.three-object-tooltip')?.getAttribute('data-object-id'));
          if (id && !hits.has(id)) hits.set(id, { x, y });
        }
      }
    }
    assert.equal(hits.size, 2, 'two distinct point-line objects should be pickable');
    const [first, second] = [...hits.values()];
    await page.mouse.click(first.x, first.y);
    await page.keyboard.down('Control');
    await page.mouse.click(second.x, second.y);
    await page.keyboard.up('Control');
    assert.equal((await page.locator('.three-scene').getAttribute('data-selected-object-ids')).split(',').length, 2);
    await page.mouse.click(box.x + 10, box.y + 10, { button: 'right' });
    await page.getByRole('menuitem', { name: /Create MT group/ }).click();
    await page.getByRole('textbox', { name: 'Group name' }).fill('SelectedSkeleton');
    assert.match(await page.getByLabel('New MT group file').textContent(), /SelectionDemo\/library\/SelectedSkeleton\.mt/);
    const response = page.waitForResponse(row => row.url().endsWith('/api/library/group'));
    await page.getByRole('dialog', { name: 'Create MT group' }).getByRole('button', { name: 'Create MT group' }).click();
    assert.equal((await response).status(), 200);
    const classFile = path.join(project, 'library', 'SelectedSkeleton.mt');
    assert(fs.existsSync(classFile));
    assert.match(fs.readFileSync(classFile, 'utf8'), /MT SelectedSkeleton/);
    assert.match(fs.readFileSync(path.join(project, 'SelectionDemo.mt'), 'utf8'), /SelectionDemo\.library\.SelectedSkeleton/);
    await page.locator('.lens-switch button').filter({ hasText: 'Code' }).click();
    assert.match(await page.getByRole('textbox', { name: 'Current model MT source' }).inputValue(), /SelectionDemo\.library\.SelectedSkeleton/);
  } finally {
    await browser?.close();
    server.kill();
    await new Promise(resolve => { if (server.exitCode !== null) resolve(); else server.once('exit', resolve); });
    const target = path.resolve(temporary);
    if (!target.startsWith(path.resolve(os.tmpdir()) + path.sep) || !path.basename(target).startsWith('mt-group-test-'))
      throw new Error('Refusing to remove an unexpected test directory');
    fs.rmSync(target, { recursive: true, force: true });
  }
});
