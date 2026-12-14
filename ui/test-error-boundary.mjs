// An error while a panel draws stays inside ErrorBoundary: the rest of the window is kept, a notice shows the error, and Close clears it.
// Browser test (headless Chrome): bundles src/ErrorBoundary.jsx with a child that throws, as the sketch editor did on a null plane.
import { build } from 'esbuild';
import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const entry = `
import { createRoot } from 'react-dom/client';
import { useState } from 'react';
import ErrorBoundary from './src/ErrorBoundary.jsx';
function Broken({ session }) { return <div>{session.plane.normal.join(',')}</div>; }
function App() {
  const [open, setOpen] = useState(true);
  return <div><p id="kept">rest of the window</p>
    {open ? <ErrorBoundary label="The sketch editor" closeText="Close the sketch" onClose={() => setOpen(false)}><Broken session={{ plane: null }} /></ErrorBoundary> : <p id="closed">closed</p>}</div>;
}
createRoot(document.getElementById('root')).render(<App />);`;
const bundle = await build({ stdin: { contents: entry, resolveDir: here, loader: 'jsx' }, bundle: true, write: false, format: 'iife', jsx: 'automatic',
  define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'error' });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
let pass = 0, fail = 0;
try {
  const page = await browser.newPage();
  const errors = [];
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.setContent('<div id="root"></div>');
  await page.addScriptTag({ content: bundle.outputFiles[0].text });
  await page.waitForSelector('[role=alert]', { timeout: 5000 });
  const check = async (name, fn) => { try { await fn(); pass++; console.log('ok -', name); } catch (error) { fail++; console.log('not ok -', name, error.message); } };
  await check('the rest of the window is kept', async () => assert.equal(await page.textContent('#kept'), 'rest of the window'));
  await check('the notice names the panel and the error', async () => {
    const text = await page.textContent('[role=alert]');
    assert.match(text, /The sketch editor stopped because of an error/);
    assert.match(text, /normal/);
  });
  await check('the error is logged', async () => assert.ok(errors.some(line => line.includes('The sketch editor failed while drawing'))));
  await check('Close runs onClose', async () => { await page.click('text=Close the sketch'); await page.waitForSelector('#closed', { timeout: 3000 }); });
} finally { await browser.close(); }
console.log(`# pass ${pass}\n# fail ${fail}`);
if (fail) process.exit(1);
