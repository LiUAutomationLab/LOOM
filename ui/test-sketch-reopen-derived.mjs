// Pass 11: a saved sketch whose circle sits on a fillet's centre (`circle c1 f2.c`) with a diameter dimension opened to a blank page: the dimension's
// label looked up the circle's centre before the first solve had found the fillet. Starts its own Vite server on ui/demo/sketch-reopen.html and drives
// it in headless Chrome:  node test-sketch-reopen-derived.mjs
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname } from 'node:path';
import { createServer } from 'vite';
import { chromium } from 'playwright-core';

const root = dirname(fileURLToPath(import.meta.url));
const server = await createServer({ root, logLevel: 'error', server: { host: '127.0.0.1', port: 0 } });
await server.listen();
const url = `http://127.0.0.1:${server.httpServer.address().port}/demo/sketch-reopen.html`;
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1300, height: 900 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(url);
  await page.locator('.sketch-editor').waitFor({ timeout: 60000 });
  await page.waitForTimeout(1500);
  assert.deepEqual(errors, [], 'the editor draws without an error');
  assert.ok(await page.locator('.sketch-editor path.sk-edge').count() >= 4, 'the sketch is drawn');
  console.log('reopen with a circle on a fillet centre: ok');
} finally {
  await browser.close();
  await server.close();
}
