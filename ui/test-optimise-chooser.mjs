import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';
import { openModel, startStudio } from './test-helpers.mjs';
import { filterModels } from './src/optimize/optimizeTarget.js';

// The Optimise screen never attaches to the open model: it asks which model to run on, and loads nothing until the user chooses.
//   node --test test-optimise-chooser.mjs      (starts its own throwaway Studio; build the UI first)
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

test('filterModels: every word must match the name, project or path', () => {
  const entries = [{ name: 'Table', project: 'Table', source_path: 'User Library/Table/SimpleTable.mt' }, { name: 'Wing', project: 'Aircraft', source_path: 'User Library/Aircraft/Wing.mt' }, { name: 'x', source_path: 'a/readme.md' }];
  assert.deepEqual(filterModels(entries, '').map(e => e.name), ['Table', 'Wing']);
  assert.deepEqual(filterModels(entries, 'air wing').map(e => e.name), ['Wing']);
  assert.deepEqual(filterModels(entries, 'nothing'), []);
  const classes = [{ name: 'StaticAnalysis', kind: 'Definition', source_path: 'Standard Library/Simulation/06Structural/StaticAnalysis.mt' },
    { name: 'AnalysisModel', kind: 'Interface', source_path: 'Standard Library/Simulation/01Interfaces/AnalysisModel.mt' }];
  assert.deepEqual(filterModels([...entries, ...classes], '').map(e => e.name), ['Table', 'Wing'], 'declarations and interfaces are never built, so they are not offered');
});

test('Optimise: nothing loads until a model is chosen; the choice survives a view change; Run refuses with a hint', async () => {
  const studio = await startStudio();
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
    const optimisationCalls = [];
    page.on('request', request => { if (request.url().includes('/api/optimization/')) optimisationCalls.push(request.url()); });
    await page.goto(studio.base);
    await openModel(page);
    const space = async name => {
      await page.locator('.ribbon-space-button').click();
      await page.locator('.ribbon-space-menu').getByRole('menuitemradio', { name: new RegExp(`^${name}`) }).click();
    };
    await space('Optimise');
    const chooser = page.getByRole('region', { name: 'Choose a model to optimise' });
    await chooser.waitFor();
    await page.waitForTimeout(800);
    // the start page lists studies and examples (/studies): it loads no model, study or run (OPT-066)
    assert.deepEqual(optimisationCalls.filter(url => !url.includes('/api/optimization/studies')), [], 'no model, study or run request before a choice');
    assert.equal(await page.locator('.opt-bar').count(), 0);
    // the choices stand in the Browser's Study tab, beside the 3D view, which stays on screen (no page over it)
    assert.equal(await page.locator('.browser-tree:visible .opt-chooser').count(), 1, 'the start choices are in the Browser');
    assert.equal(await page.locator('.browser-tabs:visible [role=tab][aria-selected="true"]').innerText(), 'Study');
    assert.ok(await page.locator('.three-scene canvas:visible').count(), 'the model is shown');
    assert.equal(await page.locator('.opt-strip').count(), 0, 'no results strip before a study');

    // Run with nothing chosen says so and starts nothing
    await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-opt-command', { detail: { command: 'run' } })));
    await page.getByText(/Choose a model first/).first().waitFor();
    assert.deepEqual(optimisationCalls.filter(url => url.includes('/start')), []);

    // search narrows the list; the open model is an explicit button
    await chooser.getByRole('button', { name: /Start a study/ }).waitFor();
    await chooser.getByLabel('Search models').fill('zzz-no-such-model');
    await chooser.getByText(/No model with parameters matches/).waitFor();
    await chooser.getByLabel('Search models').fill('Table');
    await chooser.locator('.opt-pick-row[title="User Library/Table/SimpleTable.mt"]').click();

    await page.locator('.opt-bar:visible').waitFor();
    assert.ok(optimisationCalls.some(url => url.includes('/api/optimization/study')), 'the study loads after the choice');
    assert.match(await page.locator('.opt-target:visible').innerText(), /Table\.mt/);

    // the choice is kept when the view or workspace changes
    await space('Design');
    await space('Optimise');
    await page.locator('.opt-bar:visible').waitFor();
    assert.match(await page.locator('.opt-target:visible').innerText(), /Table\.mt/);

    // Change returns to the chooser, with a way back
    await page.locator('.opt-target:visible').click();
    await chooser.waitFor();
    await chooser.getByRole('button', { name: /^Keep SimpleTable\.mt/ }).click();
    await page.locator('.opt-bar:visible').waitFor();
  } finally {
    await browser.close();
    studio.stop();
  }
});
