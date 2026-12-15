import { studioForTests } from './studioForTests.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { chromium } from 'playwright-core';

// Helpers asking each other, in the real page with the server's answers stubbed (so it does not depend on what the helper knows today):
//   STUDIO_URL=http://127.0.0.1:3099/ node test-helper-handoff-browser.mjs
const base = studioForTests();
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const GAP = { mood: 'confused', kind: 'gap', confidence: 'none', title: 'I do not know that one yet', answer: 'Nothing in the tutorials answers this.', sources: [], question: 'blorple', error: null, can_reword: false };
const FOUND = { mood: 'happy', kind: 'answer', confidence: 'medium', title: 'A box has a corner and sizes', answer: 'Press B and set the sizes in the Inspect panel.', read: 'FAQ', sources: [], question: 'blorple', second_opinion: true, can_reword: false };
const SURE = { mood: 'happy', kind: 'answer', confidence: 'high', title: 'How do I make a box?', answer: 'Press B.', read: 'FAQ', sources: [], question: 'how do I make a box', can_reword: false };
const ERROR = { mood: 'happy', kind: 'error', title: 'Known problem', answer: 'Do this.', read: 'FAQ', sources: [], error: 'x' };

async function open(browser, { first, second = FOUND, settings = {}, random } = {}) {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  await context.addInitScript(([values, fixed]) => {
    try { window.localStorage.setItem('mt-studio.settings.v1', JSON.stringify({ version: 1, values })); } catch { /* blocked */ }
    if (fixed !== null) Math.random = () => fixed;
  }, [settings, random ?? null]);
  const page = await context.newPage();
  const calls = [];
  await page.route('**/api/help/answer', async route => {
    const body = JSON.parse(route.request().postData() || '{}');
    calls.push(body);
    const reply = body.second_opinion ? second : (body.error ? ERROR : first);
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(reply) });
  });
  await page.goto(base);
  await page.locator('.hb-launcher').waitFor();
  await page.locator('.hb-launcher').click();
  return { context, page, calls };
}
const ask = async (page, text) => { await page.locator('.hb-ask input').fill(text); await page.locator('.hb-ask button[type="submit"]').click(); };
const headName = page => page.locator('.hb-head b').innerText();

test('an unsure helper asks a colleague, who answers, and then the helper in the corner is back', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page, calls } = await open(browser, { first: GAP, random: 0 });
    assert.equal(await headName(page), 'Oscar');
    await ask(page, 'blorple');
    await page.locator('.hb-handoff').waitFor();
    assert.match(await page.locator('.hb-handoff').innerText(), /^Oscar .*Aref/, 'Oscar says he is asking Aref');
    await page.waitForFunction(() => document.querySelector('.hb-head b')?.textContent === 'Aref', null, { timeout: 8000 });
    await page.locator('.hb-by').waitFor();
    assert.equal(await page.locator('.hb-by').innerText(), 'Aref, asked by Oscar');
    assert.match(await page.locator('.hb-a').innerText(), /Press B and set the sizes/);
    assert.equal(calls.length, 2);
    assert.equal(calls[1].second_opinion, true);
    assert.equal(calls[1].first_title, 'I do not know that one yet', 'the colleague is told what the first helper offered');
    assert.equal(calls[1].use_model, true);
    assert.equal(calls[0].second_opinion, undefined);
    await page.waitForFunction(() => document.querySelector('.hb-head b')?.textContent === 'Oscar', null, { timeout: 20000 });   // the guest goes home after a while
    assert.equal(await page.evaluate(() => (JSON.parse(localStorage.getItem('mt-studio.settings.v1') || '{}').values || {})['assistant.helper'] ?? 'oscar'), 'oscar', 'the choice in Settings was never changed');
    await context.close();
  } finally { await browser.close(); }
});

test('with the switch off the helper answers alone', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page, calls } = await open(browser, { first: GAP, settings: { 'assistant.helpersAsk': false }, random: 0 });
    await ask(page, 'blorple');
    await page.locator('.hb-a.gap').waitFor();
    assert.equal(await page.locator('.hb-handoff').count(), 0);
    assert.equal(await headName(page), 'Oscar');
    assert.equal(calls.length, 1);
    await context.close();
  } finally { await browser.close(); }
});

test('a helper never asks about an error explanation', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page, calls } = await open(browser, { first: GAP, random: 0 });
    await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-help', { detail: { error: 'Something failed' } })));
    await page.locator('.hb-a.error').waitFor();
    assert.equal(await page.locator('.hb-handoff').count(), 0);
    assert.equal(calls.length, 1);
    assert.equal(await headName(page), 'Oscar');
    await context.close();
  } finally { await browser.close(); }
});

test('now and then a helper hands over an answer they already have, and then nothing is asked again', async () => {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const { context, page, calls } = await open(browser, { first: SURE, random: 0 });   // a roll of 0 is always under the chance
    await ask(page, 'how do I make a box');
    await page.locator('.hb-handoff').waitFor();
    await page.waitForFunction(() => document.querySelector('.hb-by'), null, { timeout: 8000 });
    assert.equal(await page.locator('.hb-by').innerText(), 'Aref, asked by Oscar');
    assert.match(await page.locator('.hb-a').innerText(), /Press B\./, 'the same good answer, from the colleague');
    assert.equal(calls.length, 1, 'no second lookup: the answer was already good');
    // the next sure answer is within the cooldown, so the helper answers alone (the guest has gone home as the new question starts)
    await ask(page, 'how do I make a box again');
    await page.waitForFunction(() => document.querySelectorAll('.hb-item').length === 2 && !document.querySelector('.hb-item:last-child .hb-wait'));
    assert.equal(await page.locator('.hb-item:last-child .hb-handoff').count(), 0);
    assert.equal(await headName(page), 'Oscar');
    await context.close();
  } finally { await browser.close(); }
});
