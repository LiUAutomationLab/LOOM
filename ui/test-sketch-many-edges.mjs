// An open sketch with 500 edges (lines and arcs in ten open chains, no profile) opens in the sketch editor: it is drawn, no error is thrown,
// and it is up within a sensible time and settles. It once opened to a blank page: several open chains fail the sketch's build ("not a
// closed profile"), a failed build has no planes, and the editor got a null plane and threw. Starts its own throwaway Studio:  node test-sketch-many-edges.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { openByName, startStudio } from './test-helpers.mjs';

// ten rows of 50 edges each, a line then a half-circle arc in turn, each row an open chain
function manyEdgesSketch(rows = 10, perRow = 50) {
  const entities = [];
  let edges = 0;
  for (let r = 0; r < rows; r++) {
    const y = r * 12;
    for (let i = 0; i <= perRow; i++) entities.push(`point r${r}p${i} ${i * 5}mm ${y}mm`);
    for (let i = 0; i < perRow; i++) {
      if (i % 2 === 0) entities.push(`line r${r}l${i} r${r}p${i} r${r}p${i + 1}`);
      else { entities.push(`point r${r}c${i} ${i * 5 + 2.5}mm ${y}mm`); entities.push(`arc r${r}a${i} r${r}c${i} r${r}p${i} r${r}p${i + 1}`); }
      edges++;
    }
  }
  const text = `MT ManyEdges {
  descriptor { usage Template; }
  naturalLanguage { summary "Test fixture: an open sketch of ${edges} line and arc edges."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane_xy.plane;
    sketch1.entities = [
${entities.map(e => `      "${e}"`).join(',\n')}
    ];
    sketch1.dimensions = [ ];
  }
}
`;
  return { text, edges };
}

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  const { text, edges } = manyEdgesSketch();
  assert.equal(edges, 500);
  const folder = path.join(studio.library, 'User Library', 'ManyEdges');
  fs.mkdirSync(folder, { recursive: true });
  fs.writeFileSync(path.join(folder, 'ManyEdges.mt'), text);
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(studio.base);
  await openByName(page, 'User Library/ManyEdges/ManyEdges.mt');
  const sketch = page.locator('.browser-module[data-module="sketch1"]');
  await sketch.waitFor({ timeout: 90000 });
  const began = Date.now();
  await sketch.dblclick();
  const editor = page.locator('.sketch-editor');
  await editor.waitFor({ timeout: 30000 });
  // every edge drawn: wait until the editor's drawing holds the 500 edges
  await page.waitForFunction(() => document.querySelectorAll('.sketch-editor .sk-edge:not(.axis):not(.derived)').length >= 500, null, { timeout: 30000 });
  const opened = Date.now() - began;
  // and it answers: a key and a hover come back promptly (no render storm)
  const box = await editor.boundingBox();
  const probe = Date.now();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.move(box.x + box.width / 2 + 40, box.y + box.height / 2 + 20);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const answered = Date.now() - probe;
  // left alone it settles: no render storm keeps rewriting the drawing
  const churn = await page.evaluate(() => new Promise(resolve => {
    let count = 0; const watch = new MutationObserver(list => { count += list.length; });
    watch.observe(document.querySelector('.sketch-editor'), { subtree: true, childList: true, attributes: true });
    setTimeout(() => { watch.disconnect(); resolve(count); }, 1500);
  }));
  assert.ok(churn < 50, `the drawing settles when left alone (${churn} changes in 1.5 s)`);
  assert.ok(await editor.isVisible(), 'the editor is still shown');
  assert.deepEqual(errors.filter(e => !/favicon|Failed to load resource/.test(e)), [], 'no errors while the sketch opened');
  assert.ok(opened < 15000, `the sketch opened in ${opened} ms`);
  assert.ok(answered < 3000, `the editor answered the pointer in ${answered} ms`);
  console.log(`sketch with ${edges} open edges: opened in ${opened} ms, pointer answered in ${answered} ms: ok`);
} finally {
  await browser.close();
  await studio.stop();
}
