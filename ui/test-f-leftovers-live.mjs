// F-c / F-h / F-l / F-m leftovers, in a real browser on a throwaway Studio (needs ui/dist built: cd ui && npx vite build):
//  1. a hole's wall is tinted green as a new face (exact preview difference), 2. the Fillet panel's Keep cuts field takes a body picked from the Browser,
//  3. the loft END tangent arrow is dragged, 4. a click on the Sweep's "End scale" label takes the row and shows its handle,
//  5. the pattern orbs sit where the kernel built the copies (a circular pattern about an axis that is not through the model centre).
// Run: cd ui && node --test --test-concurrency=1 test-f-leftovers-live.mjs   (SHOTS=<folder> saves screenshots)
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test, { after, before } from 'node:test';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';

const sketch = (name, plane, half) => `    module Geometry.Sketches.Sketch ${name};
    ${name}.plane = ${plane}.plane;
    ${name}.entities = ["point p1 -${half}mm -${half}mm", "point p2 ${half}mm -${half}mm", "point p3 ${half}mm ${half}mm", "point p4 -${half}mm ${half}mm", "line l1 p1 p2", "line l2 p2 p3", "line l3 p3 p4", "line l4 p4 p1"];
    ${name}.dimensions = [];
`;
const model = (name, output, body) => `MT ${name} {\n  descriptor { usage Template; }\n  naturalLanguage { summary "scratch"; }\n  methodSignature { output Solid s source algorithm.${output}.solid; }\n  configuration { }\n  algorithm {\n${body}  }\n}\n`;
const LOFT = model('LoftScratch', 'lo', `    module Geometry.Planes.StandardPlane pl;\n    pl.orientation = "XY";\n    module Geometry.Planes.OffsetPlane pl2;\n    pl2.plane = pl.plane;\n    pl2.distance = 60 mm;\n${sketch('r1', 'pl', 20)}${sketch('r2', 'pl2', 10)}    module Geometry.Solids.LoftOptions lo;\n    lo.profiles = [r1.profile, r2.profile];\n    lo.endTangent = 10 mm;\n`);
const SWEEP = model('SweepScratch', 'sw', `    module Geometry.Points.PointXYZ o1;\n    o1.x = 0 m; o1.y = 0 m; o1.z = 0 m;\n    module Geometry.Points.PointXYZ o2;\n    o2.x = 0 m; o2.y = 0 m; o2.z = 100 mm;\n    module Geometry.Points.PointXYZ o3;\n    o3.x = 30 mm; o3.y = 0 m; o3.z = 50 mm;\n    module Geometry.Curves.InterpolatedCurve path;\n    path.points = [o1.point, o3.point, o2.point];\n    module Geometry.Planes.StandardPlane pl;\n    pl.orientation = "XY";\n${sketch('r1', 'pl', 10)}    module Geometry.Solids.Sweep sw;\n    sw.profile = r1.profile; sw.path = path.curve;\n    sw.endScale = 1.5;\n`);
// a plate with a 10 mm square hole cut by a box tool, a fillet module and a circular pattern of a small cut about an axis at (70, 30)
const CUTS = model('CutScratch', 'fil', `    module Geometry.Points.PointXYZ c0;\n    c0.x = 0 m; c0.y = 0 m; c0.z = 0 m;\n    module Geometry.Solids.Box base;\n    base.corner = c0.point; base.sizeX = 100 mm; base.sizeY = 60 mm; base.sizeZ = 10 mm;\n    module Geometry.Points.PointXYZ c1;\n    c1.x = 40 mm; c1.y = 25 mm; c1.z = -5 mm;\n    module Geometry.Solids.Box hole;\n    hole.corner = c1.point; hole.sizeX = 10 mm; hole.sizeY = 10 mm; hole.sizeZ = 20 mm;\n    hole.operation = "cut"; hole.targets = [base.solid];\n    module Geometry.Points.PointXYZ c2;\n    c2.x = 80 mm; c2.y = 30 mm; c2.z = -5 mm;\n    module Geometry.Solids.Box pocket;\n    pocket.corner = c2.point; pocket.sizeX = 6 mm; pocket.sizeY = 6 mm; pocket.sizeZ = 20 mm;\n    pocket.operation = "cut"; pocket.targets = [hole.solid];\n    module Geometry.Points.PointXYZ a0;\n    a0.x = 70 mm; a0.y = 30 mm; a0.z = 0 m;\n    module Geometry.Points.PointXYZ a1;\n    a1.x = 70 mm; a1.y = 30 mm; a1.z = 1 m;\n    module Geometry.Curves.TwoPointLine ax;\n    ax.startPoint = a0.point; ax.endPoint = a1.point;\n    module Geometry.Operations.CircularFeaturePattern pat;\n    pat.feature = pocket.solid; pat.axis = ax.line; pat.count = 4;\n    module Geometry.Operations.FilletEdges fil;\n    fil.solid = pat.solid; fil.radius = 1 mm; fil.selector = "top";\n`);

let studio, browser;
const shots = process.env.SHOTS;
const shot = (page, name) => shots ? page.screenshot({ path: path.join(shots, `fleft-${name}.png`) }) : null;
before(async () => {
  studio = await startStudio();
  const folder = path.join(studio.library, 'User Library', 'HandBuilt');
  fs.mkdirSync(folder, { recursive: true });
  for (const [name, text] of [['LoftScratch', LOFT], ['SweepScratch', SWEEP], ['CutScratch', CUTS]]) fs.writeFileSync(path.join(folder, `${name}.mt`), text);
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
});
after(async () => { await browser?.close(); studio?.stop(); });

async function open(name, module) {
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto(studio.base);
  await openModel(page, `User Library/HandBuilt/${name}.mt`);
  await page.locator('.browser-tree').getByText(module, { exact: true }).first().waitFor({ timeout: 60000 });
  await page.waitForTimeout(2500);
  return { page, errors };
}

const ring = page => page.locator('.view-handle .vh-outer');
async function dragRing(page, dx, dy) {
  const box = await ring(page).boundingBox();
  assert.ok(box, 'the handle ring is drawn');
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + dx / 2, y + dy / 2, { steps: 6 }); await page.mouse.move(x + dx, y + dy, { steps: 6 }); await page.mouse.up();
  await page.waitForTimeout(600);
}
const field = (page, name) => page.locator(`.module-form input[aria-label="${name} expression"]`);

test('F-h: a click on the End scale label takes the row and shows its 3D handle; the handle drags', async () => {
  const { page, errors } = await open('SweepScratch', 'sw');
  await page.locator('.browser-tree').getByText('sw', { exact: true }).first().dblclick();
  const form = page.locator('.module-form');
  await form.waitFor({ timeout: 10000 });
  await form.locator('.step-name', { hasText: 'End scale' }).click();
  await page.waitForTimeout(500);
  assert.ok(await form.locator('.step-row[data-step="endScale"].now').count(), 'the End scale row is the active one');
  assert.ok(await ring(page).isVisible(), 'its handle is drawn');
  await shot(page, 'sweep-endscale');
  const before = await field(page, 'endScale').inputValue();
  await dragRing(page, 90, -40);
  const after = await field(page, 'endScale').inputValue();
  console.log(`end scale ${before} -> ${after}`);
  assert.notEqual(after, before, 'dragging the handle changed End scale');
  await form.locator('.step-name', { hasText: 'End twist' }).click(); await page.waitForTimeout(400);
  assert.ok(await form.locator('.step-row[data-step="endTwist"].now').count(), 'a click on the End twist label takes that row too');
  assert.deepEqual(errors, []);
  await page.close();
});

test('F-h: the loft END tangent arrow is dragged and the field follows', async () => {
  const { page, errors } = await open('LoftScratch', 'lo');
  await page.locator('.browser-tree').getByText('lo', { exact: true }).first().dblclick();
  const form = page.locator('.module-form');
  await form.waitFor({ timeout: 10000 });
  await form.locator('.step-name', { hasText: /End tangent/i }).click();
  await page.waitForTimeout(800);
  assert.ok(await form.locator('.step-row[data-step="endTangent"].now').count(), 'the End tangent row is active');
  assert.ok(await ring(page).isVisible(), 'the end arrow is drawn');
  await shot(page, 'loft-end-before');
  const before = await field(page, 'endTangent').inputValue();
  const where = await ring(page).boundingBox();
  await dragRing(page, 0, -25);
  const after = await field(page, 'endTangent').inputValue();
  console.log(`end tangent ${before} -> ${after} (ring at ${Math.round(where.x)}, ${Math.round(where.y)})`);
  assert.notEqual(after, before, 'the end arrow changed the field');
  await shot(page, 'loft-end-after');
  assert.deepEqual(errors, []);
  await page.close();
});

test('F-l: the Fillet panel Keep cuts takes a body picked in the Browser, and the fillet builds', async () => {
  const { page, errors } = await open('CutScratch', 'fil');
  await page.locator('.browser-tree').getByText('fil', { exact: true }).first().dblclick();
  const form = page.locator('.module-form');
  await form.waitFor({ timeout: 10000 });
  await form.getByText('More', { exact: true }).click().catch(() => {});
  await form.getByRole('checkbox', { name: 'Feature scope' }).check().catch(() => {});   // Keep features and Keep cuts sit in the optional Feature scope group (Audit PF-010)
  const head = form.locator('.step-head', { hasText: /Keep cuts/i }).first();
  await head.waitFor({ timeout: 5000 });
  await head.click();
  await page.waitForTimeout(500);
  await shot(page, 'keepcuts-open');
  await page.locator('.browser-tree').getByText('hole', { exact: true }).first().click();
  await page.waitForTimeout(1500);
  const text = await form.innerText();
  console.log(text.split(/\n/).filter(line => /keep/i.test(line)).join(' | '));
  assert.match(text, /hole\.solid/, 'the picked body is in the Keep cuts field');
  await shot(page, 'keepcuts-picked');
  assert.doesNotMatch(await form.innerText(), /Preview failed/i, 'the fillet previews with the cut kept');
  assert.deepEqual(errors, []);
  await page.close();
});

test('F-c: a bigger cut previews its new faces as well as the volume taken away', async () => {
  const { page, errors } = await open('CutScratch', 'hole');
  await page.locator('.browser-tree').getByText('hole', { exact: true }).first().dblclick();
  const form = page.locator('.module-form');
  await form.waitFor({ timeout: 10000 });
  const size = form.locator('input[aria-label="sizeX expression"]').first();
  await size.fill('16 mm'); await size.press('Tab');
  const note = page.locator('.preview-tint-note');
  let text = '';
  for (let i = 0; i < 80 && !/new face/.test(text); i += 1) { text = (await note.isVisible()) ? await note.innerText() : ''; await page.waitForTimeout(250); }
  console.log(text);
  await shot(page, 'faces-tint');
  assert.match(text, /takes away/); assert.match(text, /new face/);
  assert.deepEqual(errors, []);
  await page.close();
});

test('F-m: the orbs of a circular pattern sit where the kernel turned the copies (axis off the model centre)', async () => {
  const { page, errors } = await open('CutScratch', 'pat');
  await page.evaluate(() => window.addEventListener('mt-pattern-orbs', event => { window.__orbs = event.detail; }));
  await page.locator('.browser-tree').getByText('pat', { exact: true }).first().dblclick();
  await page.locator('.module-form').waitFor({ timeout: 10000 });
  await page.waitForTimeout(2000);
  const detail = await page.evaluate(() => window.__orbs);
  assert.equal(detail?.orbs?.length, 4, 'four orbs');
  const at = detail.orbs.map(orb => orb.at.map(value => Math.round(value * 1e4) / 1e4));
  console.log(JSON.stringify(at));
  // the pocket (80..86, 30..36 mm) centre is (83, 33, 5) mm; turned about the axis x=70, y=30: 90 degrees later (70 - 3, 30 + 13)
  assert.deepEqual(at[0], [0.083, 0.033, 0.005]);
  assert.deepEqual(at[1], [0.067, 0.043, 0.005]);
  assert.deepEqual(at[2], [0.057, 0.027, 0.005]);
  assert.deepEqual(at[3], [0.073, 0.017, 0.005]);
  await shot(page, 'orbs-circular');
  assert.deepEqual(errors, []);
  await page.close();
});
