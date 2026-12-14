// P3: a pointer move over a 500-edge sketch re-renders only the layers that follow the pointer (cursor, snap marks, guides, the ghost of
// the shape being drawn), not the whole editor with its 500 paths. Starts its own Vite server on ui/demo/sketch-heavy.html (no studio
// needed; the solve is answered in the page) and drives it in headless Chrome:  node test-sketch-pointer-renders.mjs
// Prints the React render time per move (dev build, so slower than the app) for each case.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname } from 'node:path';
import { createServer } from 'vite';
import { chromium } from 'playwright-core';

const root = dirname(fileURLToPath(import.meta.url));
const server = await createServer({ root, logLevel: 'error', server: { host: '127.0.0.1', port: 0 } });
await server.listen();
const url = `http://127.0.0.1:${server.httpServer.address().port}/demo/sketch-heavy.html`;
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const median = rows => { const sorted = [...rows].sort((a, b) => a - b); return sorted.length ? sorted[Math.floor(sorted.length / 2)] : 0; };
try {
  const page = await browser.newPage({ viewport: { width: 1300, height: 900 } });
  await page.goto(url);
  await page.locator('.sketch-editor path.sk-edge').nth(499).waitFor({ timeout: 60000 });
  await page.waitForTimeout(800);
  await page.keyboard.press('l'); await page.waitForTimeout(100);      // a saved sketch opens on Select (as Edit Sketch does): pick Line
  const box = await page.locator('.sketch-editor').boundingBox();
  const editor = page.locator('.sketch-editor');
  const centre = async locator => { const r = await locator.boundingBox(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  // a hand moving the mouse: small steps (3 px) across the drawing, so the line or point under it changes now and then. Each move is
  // awaited to the next frame, so every move is its own commit.
  const smooth = i => [box.x + 160 + i * 3, box.y + 130 + i * 1.7];
  const sweep = async (label, moves = 150, at = smooth) => {
    await page.evaluate(() => window.__bench.reset());
    for (let i = 0; i < moves; i++) {
      const [x, y] = at(i); await page.mouse.move(x, y);
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => resolve())));
    }
    const { commits, editor: renders, pointer } = await page.evaluate(() => ({ commits: [...window.__bench.commits], editor: window.__bench.renders.editor, pointer: window.__bench.renders.pointer }));
    const total = commits.reduce((sum, ms) => sum + ms, 0);
    console.log(`${label}: ${moves} moves, ${renders} editor renders, ${pointer} pointer-layer renders, ${commits.length} commits, React ${(total / moves).toFixed(2)} ms per move (median commit ${median(commits).toFixed(2)} ms)`);
    return { moves, editor: renders, pointer, perMove: total / moves };
  };
  const rows = [];
  // Line tool, nothing drawn yet: the snap marks and guides follow the pointer
  rows.push(['line tool, idle', await sweep('line tool, idle')]);
  // over a point: the snap ring and the point badge; the point itself shows hover, and the editor says so (its cursor shape)
  await page.mouse.move(...await centre(page.locator('.sk-point').nth(3))); await page.waitForTimeout(100);
  assert.equal(await page.locator('.sk-snap').count(), 1, 'the snap ring is on the point');
  assert.equal(await page.locator('.sk-point.hover').count(), 1);
  assert.equal(await editor.getAttribute('data-hover'), 'point');
  assert.equal(await editor.getAttribute('data-grab'), 'on', 'a press here would grab the point');
  // empty paper: nothing hovered
  await page.mouse.move(box.x + 850, box.y + 620); await page.waitForTimeout(100);
  assert.equal(await page.locator('.sk-snap').count(), 0);
  assert.equal(await page.locator('.sk-point.hover, .sk-edge.hover').count(), 0);
  assert.equal(await editor.getAttribute('data-hover'), null);
  assert.equal(await editor.getAttribute('data-grab'), null);
  // a line started: its ghost follows the pointer
  await page.mouse.click(box.x + 850, box.y + 620); await page.waitForTimeout(300);
  assert.equal(await editor.getAttribute('data-drafting'), 'on');
  rows.push(['line tool, drawing', await sweep('line tool, drawing')]);
  assert.equal(await page.locator('.sk-preview').count(), 1, 'the ghost of the line is drawn');
  await page.mouse.move(box.x + 820, box.y + 560); await page.waitForTimeout(100);
  const ghost = await page.locator('.sk-preview').getAttribute('d');
  assert.match(ghost, /^M[-\d.e ]+L[-\d.e ]+$/, ghost);
  // the coordinates in the status line follow the pointer too
  const coords = await page.locator('.sk-coords').innerText();
  await page.mouse.move(box.x + 700, box.y + 600); await page.waitForTimeout(100);
  assert.notEqual(await page.locator('.sk-coords').innerText(), coords, 'the coordinates moved with the pointer');
  // a second click places the line (500 edges become 501), as before
  await page.mouse.click(box.x + 700, box.y + 600); await page.waitForTimeout(400);
  assert.equal(await page.locator('.sketch-editor path.sk-edge').count(), 501, 'the click placed the line');
  // the chain goes on: a number typed opens the size box beside the pointer, the box follows the pointer, Enter makes the line
  await page.keyboard.press('3'); await page.waitForTimeout(200);
  const typedBox = page.locator('.sk-typed');
  assert.equal(await typedBox.count(), 1, 'the typed-size box is open');
  const left = await typedBox.evaluate(el => el.style.left);
  await page.mouse.move(box.x + 640, box.y + 560); await page.waitForTimeout(100);
  assert.notEqual(await typedBox.evaluate(el => el.style.left), left, 'the box followed the pointer');
  assert.equal(await page.locator('.sk-typed input').first().inputValue(), '3', 'and kept what was typed');
  await page.keyboard.press('Enter'); await page.waitForTimeout(400);
  assert.equal(await page.locator('.sketch-editor path.sk-edge').count(), 502, 'Enter made the typed line');
  await page.keyboard.press('Escape'); await page.waitForTimeout(200);
  await page.keyboard.press('Escape'); await page.waitForTimeout(200);
  // Select: the line under the pointer shows hover
  await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'select' } })));
  await page.waitForTimeout(300);
  assert.equal(await editor.getAttribute('data-tool'), 'select');
  rows.push(['select tool', await sweep('select tool')]);
  await page.mouse.move(box.x + 800, box.y + 613); await page.waitForTimeout(100);      // on the line drawn above, well away from its ends
  assert.equal(await page.locator('.sk-edge.hover').count(), 1, 'the line under the pointer shows hover');
  assert.equal(await editor.getAttribute('data-hover'), 'line');
  // dragging a point changes the sketch, so the editor renders on every step; only the edges that moved redraw (printed, not checked)
  const [px, py] = await centre(page.locator('.sk-point').nth(40));
  await page.mouse.move(px, py); await page.mouse.down();
  await sweep('select tool, dragging a point', 40, i => [px + 4 + i * 2, py + 3 + i]);
  await page.mouse.up(); await page.waitForTimeout(300);
  // the sketch changes under a pointer that does not move (Delete here; a trim click or Ctrl+Z alike): the snap ring and hover are worked
  // out again, not left on the point that has gone (21 Nov: the ring of a trimmed-away end stayed until the mouse moved)
  const before = await page.locator('.sk-point').count();
  const [dx, dy] = await centre(page.locator('.sk-point').nth(60));
  await page.mouse.move(dx, dy); await page.waitForTimeout(100);
  assert.equal(await page.locator('.sk-snap').count(), 1, 'the snap ring is on the point');
  await page.mouse.down(); await page.mouse.up(); await page.waitForTimeout(200);
  await page.keyboard.press('Delete'); await page.waitForTimeout(400);
  assert.ok(await page.locator('.sk-point').count() < before, 'Delete took the point away');
  const ring = await page.locator('.sk-snap').evaluateAll(rings => rings.map(el => [Number(el.getAttribute('cx')), Number(el.getAttribute('cy'))]));
  const host = await editor.boundingBox();
  for (const [cx, cy] of ring) assert.ok(Math.hypot(host.x + cx - dx, host.y + cy - dy) > 1, `no snap ring left where the deleted point was (${cx}, ${cy})`);
  const hovered = await page.locator('.sk-point.hover').evaluateAll(dots => dots.map(el => [Number(el.getAttribute('cx')), Number(el.getAttribute('cy'))]));
  console.log('after delete', JSON.stringify({ ring, hovered, at: [dx - host.x, dy - host.y] }));
  for (const [cx, cy] of hovered) assert.ok(Math.hypot(host.x + cx - dx, host.y + cy - dy) > 1, 'no point shows hover where the deleted one was');
  // the editor with its 500 paths did not render for any of the moves; the small pointer layers did, on every move
  for (const [name, row] of rows) {
    assert.ok(row.editor <= 2, `${name}: ${row.editor} editor renders for ${row.moves} moves`);
    assert.ok(row.pointer >= row.moves, `${name}: the pointer layers rendered on every move (${row.pointer})`);
  }
  console.log('sketch pointer renders: ok');
} finally {
  await browser.close();
  await server.close();
}
