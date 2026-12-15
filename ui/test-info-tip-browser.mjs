// The info icon in a browser (headless Chrome, no Studio): bundles src/InfoTip.jsx into a dialog, a label, a details and a narrow panel.
import { build } from 'esbuild';
import { chromium } from 'playwright-core';
import test, { after, before } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const entry = `
import { createRoot } from 'react-dom/client';
import { useState } from 'react';
import InfoTip from './src/InfoTip.jsx';
function App() {
  const [dialog, setDialog] = useState(true), [sent, setSent] = useState(0), [on, setOn] = useState(false);
  return <div>
    <p id="outside">outside</p><p id="sent">{sent}</p>
    {dialog && <div id="dialog" role="dialog" onKeyDown={event => { if (event.key === 'Escape') setDialog(false); }}>
      <form onSubmit={event => { event.preventDefault(); setSent(value => value + 1); }}>
        <p>Short line. <InfoTip about="the line">The long text with a <a id="link" href="#there">link</a>.</InfoTip></p>
        <label htmlFor="switch">Switch <InfoTip about="the switch">What the switch does.</InfoTip></label>
        <input id="switch" type="checkbox" checked={on} onChange={event => setOn(event.target.checked)} />
        <details id="fold"><summary>Fold <InfoTip about="the fold">What is in it.</InfoTip></summary>inside</details>
      </form></div>}
    <div id="narrow" style={{ position: 'fixed', right: 0, bottom: 0, width: 60, height: 30, overflow: 'hidden', transform: 'translateZ(0)' }}>
      <InfoTip about="the narrow panel">{'A long text in a narrow panel. '.repeat(8)}</InfoTip></div>
  </div>;
}
createRoot(document.getElementById('root')).render(<App />);`;
let browser, page;
const tip = about => page.getByRole('button', { name: `About ${about}`, exact: true });
const pops = () => page.locator('.info-tip-pop').count();

before(async () => {
  const bundle = await build({ stdin: { contents: entry, resolveDir: here, loader: 'jsx' }, bundle: true, write: false, outdir: 'out', format: 'iife', jsx: 'automatic',
    define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'error' });
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  page = await browser.newPage({ viewport: { width: 700, height: 500 } });
  page.setDefaultTimeout(5000);
  await page.setContent('<div id="root"></div>');
  await page.addStyleTag({ content: bundle.outputFiles.find(file => file.path.endsWith('.css')).text });
  await page.addScriptTag({ content: bundle.outputFiles.find(file => file.path.endsWith('.js')).text });
  await tip('the line').waitFor();
});
after(() => browser?.close());

test('a click opens it and says so, a second click closes it', async () => {
  assert.equal(await tip('the line').getAttribute('aria-expanded'), 'false');
  await tip('the line').click();
  assert.equal(await tip('the line').getAttribute('aria-expanded'), 'true');
  assert.match(await page.locator('.info-tip-pop').innerText(), /The long text/);
  await tip('the line').click();
  assert.equal(await pops(), 0);
});

test('the keyboard opens it without sending the form, reaches a link in it, and Escape closes only the text', async () => {
  await tip('the line').focus();
  await page.keyboard.press('Enter');
  assert.equal(await pops(), 1);
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'link');
  await page.keyboard.press('Escape');
  assert.equal(await pops(), 0);
  assert.equal(await page.locator('#dialog').count(), 1);
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute('aria-label')), 'About the line');   // focus is back on the icon
  assert.equal(await page.locator('#sent').innerText(), '0');
});

test('a click elsewhere closes it, and opening another closes the first', async () => {
  await tip('the line').click();
  await tip('the switch').click();
  assert.equal(await pops(), 1);
  await page.locator('#outside').click();
  assert.equal(await pops(), 0);
});

test('a click on the icon or its text does not work the label or the fold around it', async () => {
  await tip('the switch').click();
  await page.locator('.info-tip-pop').click();
  assert.equal(await page.locator('#switch').isChecked(), false);
  await page.keyboard.press('Escape');
  await tip('the fold').click();
  await page.locator('.info-tip-pop').click();
  assert.equal(await page.locator('#fold').evaluate(node => node.open), false);
  await page.keyboard.press('Escape');
});

test('in a narrow panel at the edge the whole text is inside the window and on top', async () => {
  await tip('the narrow panel').click();
  const box = await page.locator('.info-tip-pop').boundingBox();
  assert.ok(box.x >= 0 && box.y >= 0 && box.x + box.width <= 700 && box.y + box.height <= 500, JSON.stringify(box));
  assert.ok(box.width > 200);
  assert.equal(await page.evaluate(({ x, y }) => Boolean(document.elementFromPoint(x, y).closest('.info-tip-pop')), { x: box.x + 20, y: box.y + 20 }), true);
  await page.keyboard.press('Escape');
});

test('with no text open, Escape goes to the dialog as before', async () => {
  await tip('the line').focus();
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#dialog').count(), 0);
});
