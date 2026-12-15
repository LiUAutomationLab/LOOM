// The Studio's web browser for the Chat and the agents (mtstudio/harness/web_tools.py): one visit per call, headless Chrome.
//
//   node tools/web-browser.mjs < request.json > reply.json
//   request: { "url": "https://…", "clicks": ["Specifications", "#product-details"], "screenshot": true, "max_chars": 12000,
//              "search": "nydala handle" }   (search: a web search instead of a url)
//   reply:   { "url", "title", "text", "pictures": [{ "src", "alt", "width", "height" }], "links": [{ "text", "href" }],
//              "screenshot": "<base64 png>", "clicked": [...], "notes": [...] } or { "error": "…" }
//
// It opens the page as a person would: waits for it to settle, declines non-essential cookies where the banner offers it (never
// accepts), clicks what it was asked to by visible text or CSS selector, and reads the page as text (the main content first). It
// signs in to nothing, types nothing, downloads nothing and sends no form: a click on a button that would submit or buy is refused.
import { chromium } from 'playwright-core';
import { existsSync, readFileSync } from 'node:fs';
import { lookup } from 'node:dns/promises';
import { BlockList, isIP } from 'node:net';

const CHROMES = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe', `${process.env.LOCALAPPDATA}/ms-playwright/chromium-1234/chrome-win64/chrome.exe`,
  '/usr/bin/google-chrome', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].filter(Boolean);
const DECLINE = /^(reject( all)?|decline( all)?|only (necessary|essential|required)( cookies)?|necessary (cookies )?only|use necessary cookies only|refuse( all)?|deny( all)?|continue without accepting)$/i;
const RISKY = /\b(buy|order|checkout|check out|pay|purchase|add to (cart|bag|basket)|sign in|log ?in|register|subscribe|submit|send|delete|confirm)\b/i;

// Only the public web: not this PC, its network, or a name that points there (a page, its redirects and everything it loads).
const PRIVATE = new BlockList();
for (const [net, bits] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.168.0.0', 16], ['224.0.0.0', 3]]) PRIVATE.addSubnet(net, bits, 'ipv4');
for (const [net, bits] of [['::', 127], ['fc00::', 7], ['fe80::', 10], ['ff00::', 8]]) PRIVATE.addSubnet(net, bits, 'ipv6');
const hosts = new Map();
async function isPublic(url) {
  let target;
  try { target = new URL(url); } catch { return false; }
  if (['data:', 'blob:', 'about:'].includes(target.protocol)) return true;
  if (!/^(https?|wss?):$/.test(target.protocol)) return false;
  const host = target.hostname.replace(/^\[|\]$/g, '');
  if (!hosts.has(host)) hosts.set(host, (isIP(host) ? Promise.resolve([{ address: host }]) : lookup(host, { all: true }))
    .then(rows => rows.length > 0 && rows.every(row => !PRIVATE.check(row.address, isIP(row.address) === 6 ? 'ipv6' : 'ipv4'))).catch(() => false));
  return hosts.get(host);
}

const reply = value => { process.stdout.write(JSON.stringify(value)); };

async function declineCookies(page, notes) {
  for (const frame of page.frames()) {
    try {
      const buttons = await frame.$$('button, [role="button"], a');
      for (const button of buttons) {
        const text = ((await button.innerText().catch(() => '')) || '').trim().replace(/\s+/g, ' ');
        if (text && text.length < 60 && DECLINE.test(text) && await button.isVisible().catch(() => false)) {
          await button.click({ timeout: 2000 }).catch(() => {});
          notes.push(`Declined non-essential cookies ("${text}").`);
          await page.waitForTimeout(600);
          return;
        }
      }
    } catch { /* a frame that went away */ }
  }
}

async function click(page, target, notes) {
  if (RISKY.test(target)) { notes.push(`Did not click "${target}": it may buy, sign in, send or change something.`); return false; }
  const locator = /^[#.\[]|^[a-z]+[.#\[]/i.test(target) ? page.locator(target).first() : page.getByText(target, { exact: false }).first();
  try {
    const label = ((await locator.innerText({ timeout: 3000 }).catch(() => '')) || '').trim();
    if (RISKY.test(label)) { notes.push(`Did not click "${label}": it may buy, sign in, send or change something.`); return false; }
    await locator.scrollIntoViewIfNeeded({ timeout: 3000 }).catch(() => {});
    await locator.click({ timeout: 5000 });
    await page.waitForLoadState('domcontentloaded', { timeout: 8000 }).catch(() => {});
    await page.waitForTimeout(1200);
    return true;
  } catch (error) { notes.push(`Could not click "${target}": ${String(error.message || error).split('\n')[0].slice(0, 160)}`); return false; }
}

async function main() {
  let request;
  try { request = JSON.parse(readFileSync(0, 'utf8') || '{}'); } catch { reply({ error: 'The request was not JSON.' }); return; }
  const executablePath = CHROMES.find(path => existsSync(path));
  if (!executablePath) { reply({ error: 'No Chrome or Chromium was found on this computer (set CHROME_PATH).' }); return; }
  let url = String(request.url || '');
  if (request.search) url = `https://html.duckduckgo.com/html/?q=${encodeURIComponent(String(request.search).slice(0, 200))}`;
  if (!/^https?:\/\//i.test(url)) { reply({ error: 'Give a web address that starts with http:// or https://.' }); return; }
  const browser = await chromium.launch({ executablePath, headless: true });
  const notes = [], clicked = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'en-GB', acceptDownloads: false,
      userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36' });
    await context.route('**/*', async route => { if (await isPublic(route.request().url())) await route.continue().catch(() => {}); else await route.abort('blockedbyclient').catch(() => {}); });
    const page = await context.newPage();
    page.on('dialog', dialog => dialog.dismiss().catch(() => {}));
    const response = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
    if (response && response.status() >= 400) notes.push(`The site answered ${response.status()}.`);
    await declineCookies(page, notes);
    const opened = [];   // what each click showed: a later click can close the panel an earlier one opened ("Measurements", then "Product details")
    for (const target of (request.clicks || []).slice(0, 5)) {
      if (!await click(page, String(target), notes)) continue;
      clicked.push(String(target));
      opened.push(await page.evaluate(() => (document.querySelector('[role="dialog"], [aria-modal="true"]') || document.body).innerText || '').catch(() => ''));
    }
    const read = await page.evaluate(maxChars => {
      const main = document.querySelector('main, [role="main"], article') || document.body;
      const text = (main.innerText || '').replace(/\n{3,}/g, '\n\n').trim();
      const rest = main === document.body ? '' : (document.body.innerText || '').replace(/\n{3,}/g, '\n\n').trim();
      const seen = new Set(), pictures = [];
      const og = document.querySelector('meta[property="og:image"]')?.content;
      if (og) { seen.add(og); pictures.push({ src: og, alt: 'og:image', width: 0, height: 0 }); }
      for (const img of document.images) {
        const src = img.currentSrc || img.src;
        if (!src || seen.has(src) || src.startsWith('data:') || img.naturalWidth < 200 || img.naturalHeight < 200) continue;
        seen.add(src); pictures.push({ src, alt: (img.alt || '').slice(0, 120), width: img.naturalWidth, height: img.naturalHeight });
        if (pictures.length >= 12) break;
      }
      const links = [...document.querySelectorAll('a[href]')].map(a => ({ text: (a.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 100), href: a.href }))
        .filter(row => row.text && /^https?:/.test(row.href)).slice(0, 60);
      return { title: document.title, text: (text.length > 400 ? text : `${text}\n\n${rest}`).slice(0, maxChars), pictures, links };
    }, Math.min(Number(request.max_chars) || 12000, 40000));
    const shown = opened.map(text => text.replace(/\n{3,}/g, '\n\n').trim()).filter(text => text && !read.text.includes(text.slice(0, 200)));
    if (shown.length) read.text = `${shown.map((text, i) => `[After clicking ${clicked[i] || ''}]\n${text.slice(0, 6000)}`).join('\n\n')}\n\n${read.text}`;
    const out = { url: page.url(), ...read, clicked, notes };
    if (request.search) {   // DuckDuckGo's result links go through a redirect: give the real addresses
      out.results = read.links.map(row => { try { const u = new URL(row.href); return { ...row, href: u.searchParams.get('uddg') || row.href }; } catch { return row; } })
        .filter(row => !/duckduckgo\.com/.test(row.href)).slice(0, 10);
    }
    if (request.screenshot !== false) out.screenshot = (await page.screenshot({ type: 'png', fullPage: false })).toString('base64');
    reply(out);
  } catch (error) {
    reply({ error: String(error.message || error).split('\n')[0].slice(0, 300), clicked, notes });
  } finally { await browser.close().catch(() => {}); }
}

main();
