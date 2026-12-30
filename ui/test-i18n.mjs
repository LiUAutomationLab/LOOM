// The interface language (i18n/index.js): every word the app asks for has a Swedish entry, the {holes} match, and switching the
// setting changes the ribbon's words at once. Run: node --test test-i18n.mjs  (or node test-i18n.mjs --missing to list the gaps)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const store = new Map();
globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)), removeItem: key => store.delete(key) };
globalThis.window = globalThis.window || { localStorage: globalThis.localStorage, dispatchEvent() {}, addEventListener() {}, removeEventListener() {} };
globalThis.CustomEvent = globalThis.CustomEvent || class extends Event { constructor(type, init) { super(type); this.detail = init?.detail; } };

const { COMMAND_TABS, WORKSPACES } = await import('./src/commandMap.js');
const { GROUP_ORDER, GROUP_CAPTIONS } = await import('./src/ribbonLayout.js');
const { PAGES, SETTINGS, updateSetting } = await import('./src/settings.js');
const { STEPS } = await import('./src/walkthrough.js');
const { TABLES, PREFS_TABLES, t, tPrefs, currentLanguage, LANGUAGES, loadLanguage } = await import('./src/i18n/index.js');
await loadLanguage('sv');   // the Swedish words are fetched on demand in the page

// The words of the ribbon: workspaces, tabs, groups, buttons, captions, sections and kinds.
export function ribbonWords() {
  const words = new Set([...WORKSPACES.map(space => space.label), ...GROUP_ORDER, ...Object.values(GROUP_CAPTIONS)]);
  for (const tab of COMMAND_TABS) {
    words.add(tab.label);
    for (const panel of tab.panels) {
      words.add(panel.label);
      for (const command of panel.commands.flatMap(command => [command, ...(command.more || [])])) for (const word of [command.label, command.caption, command.group, command.section]) if (word) words.add(word);
    }
  }
  for (const step of STEPS) { words.add(step.title); words.add(step.hint); }   // Get started on the Start page, shown through t(step.title)
  return [...words].filter(Boolean);
}
// The ribbon tips: the line under a button's name in its tooltip and in the menus.
export function ribbonTips() {
  const tips = new Set();
  for (const tab of COMMAND_TABS) for (const panel of tab.panels) for (const command of panel.commands.flatMap(command => [command, ...(command.more || [])])) if (command.tip) tips.add(command.tip);
  return [...tips];
}
// The words of the Preferences window: pages, groups, sections, labels and choices (help texts are a later step).
export function settingsWords() {
  const words = new Set(PAGES.flatMap(page => [page.label, page.group]));
  for (const row of SETTINGS) { words.add(row.label); words.add(row.section); for (const option of row.options || []) words.add(String(option.label)); }
  return [...words].filter(Boolean);
}
// Every literal the code hands to t(): t('…'), t("…") and both sides of t(test ? '…' : '…').
const quoted = `'((?:[^'\\\\\\n]|\\\\.)*)'|"((?:[^"\\\\\\n]|\\\\.)*)"`;
const unescape = text => text.replace(/\\(['"\\])/g, '$1');
export function codeWords(root = 'src') {
  const files = [], walk = dir => { for (const name of readdirSync(dir)) { const path = join(dir, name); if (statSync(path).isDirectory()) { if (name !== 'i18n') walk(path); } else if (/\.(jsx?|mjs)$/.test(name)) files.push(path); } };
  walk(root);
  const words = new Map();
  const plain = new RegExp(`\\bt\\(\\s*(?:${quoted})`, 'g');
  const ternary = new RegExp(`\\bt\\((?:[^'"()\\n]|\\([^()\\n]*\\))*?\\?\\s*(?:${quoted})\\s*:\\s*(?:${quoted})`, 'g');
  for (const file of files) {
    const source = readFileSync(file, 'utf8');
    if (!/i18n\/index\.js/.test(source)) continue;
    for (const match of source.matchAll(plain)) { const word = unescape(match[1] ?? match[2]); if (!words.has(word)) words.set(word, file); }
    for (const match of source.matchAll(ternary)) for (const word of [match[1] ?? match[2], match[3] ?? match[4]].map(unescape)) if (!words.has(word)) words.set(word, file);
  }
  return words;
}

const holes = text => [...String(text).matchAll(/\{(\w+)\}/g)].map(match => match[1]).sort().join(',');
const sv = TABLES.sv, svPrefs = PREFS_TABLES.sv;

if (process.argv.includes('--missing')) {
  const gaps = [...ribbonWords().filter(word => !(word in sv)), ...ribbonTips().filter(tip => !(tip in sv)), ...settingsWords().filter(word => !(word in svPrefs) && !(word in sv)), ...[...codeWords().keys()].filter(word => !(word in sv) && !(word in svPrefs))];
  console.log([...new Set(gaps)].map(word => JSON.stringify(word)).join('\n'));
  process.exit(0);
}

test('two languages, English and Svenska', () => {
  assert.deepEqual(LANGUAGES.map(language => language.id), ['en', 'sv']);
  const row = SETTINGS.find(item => item.id === 'general.language');
  assert.ok(row, 'Preferences > General has a Language setting');
  assert.deepEqual(row.options.map(option => option.label), ['English', 'Svenska']);
  assert.equal(row.default, 'en');
});

test('every ribbon word has a Swedish entry', () => {
  const missing = ribbonWords().filter(word => !(word in sv));
  assert.deepEqual(missing, [], `${missing.length} ribbon words have no Swedish`);
});

test('every ribbon tip has a Swedish entry', () => {
  const tips = ribbonTips();
  assert.ok(tips.length > 1000, `found ${tips.length} tips`);
  const missing = tips.filter(tip => !(tip in sv));
  assert.deepEqual(missing, [], `${missing.length} ribbon tips have no Swedish`);
});

test('every Preferences word has a Swedish entry', () => {
  const missing = settingsWords().filter(word => !(word in svPrefs) && !(word in sv));
  assert.deepEqual(missing, [], `${missing.length} Preferences words have no Swedish`);
});

test('every word the code passes to t() has a Swedish entry', () => {
  const words = codeWords();
  assert.ok(words.size > 150, `found ${words.size} t() words: the scan still sees the code`);
  const missing = [...words].filter(([word]) => !(word in sv) && !(word in svPrefs)).map(([word, file]) => `${file}: ${word}`);
  assert.deepEqual(missing, [], `${missing.length} words have no Swedish`);
});

test('what the server says about Flow is shown in Swedish, numbers and all', async () => {
  const { SENTENCES, WORDS, flowText } = await import('./src/simulation/flowText.js');
  assert.deepEqual([...SENTENCES, ...WORDS, 'at {place}, {width} mm wide'].filter(word => !(word in sv)), []);
  const drag = 'The Reynolds number is 199. Round a compact body like this the flow is only sure to be steady and laminar up to about 90. Above that no drag is given: the turbulent drag of a car body came out about 35 % wrong in our own test.';
  assert.equal(flowText(drag), drag);      // English as it came
  updateSetting('general.language', 'sv');
  try {
    assert.match(flowText(drag), /^Reynoldstalet är 199\. .* ungefär 90\./);
    assert.equal(flowText('mesh 1 of 2, 82,111 cells: round 653, still changing 0.19 % (168 s)'), 'nät 1 av 2, 82,111 celler: varv 653, ändras fortfarande 0.19 % (168 s)');
    assert.equal(flowText('mesh 2 of 2, 82,111 cells: round 12 (9 s)'), 'nät 2 av 2, 82,111 celler: varv 12 (9 s)');
    assert.equal(flowText('The channel has 1 more opening that is not picked: at (50.0, 0.0, 20.0) mm, 8.0 mm wide. Pick each as an outlet, or close it in the model.'), 'Kanalen har 1 öppning till som inte är vald: vid (50.0, 0.0, 20.0) mm, 8.0 mm bred. Välj den som utlopp, eller stäng den i modellen.');
    assert.match(flowText('The mesh lost the outlet2: the cells are too large for it. Give a smaller cell size.'), /^Nätet tappade utloppet 2:/);
    assert.equal(flowText('Something new'), 'Something new');
  } finally { updateSetting('general.language', 'en'); }
});

test('the names the Optimise pages look up from their model have a Swedish entry', async () => {
  const { ALGORITHMS, ALGORITHM_NOTES, CLASS_LABEL, DOE_METHODS } = await import('./src/optimize/optimizeModel.js');
  const words = [...ALGORITHMS.map(row => row[1]), ...DOE_METHODS.map(row => row[1]), ...Object.values(ALGORITHM_NOTES), ...Object.values(CLASS_LABEL)];
  assert.deepEqual(words.filter(word => !(word in sv)), []);
});

test('a Swedish entry keeps the {holes} of its English, and is not empty', () => {
  const bad = Object.entries({ ...svPrefs, ...sv }).filter(([english, swedish]) => typeof swedish !== 'string' || !swedish.trim() || holes(english) !== holes(swedish)).map(([english]) => english);
  assert.deepEqual(bad, []);
});

test('switching the setting changes the ribbon words at once, and a missing word falls back to English', () => {
  assert.equal(currentLanguage(), 'en');
  assert.equal(t('Sketch'), 'Sketch');
  assert.equal(t('Search commands'), 'Search commands');
  updateSetting('general.language', 'sv');
  assert.equal(currentLanguage(), 'sv');
  assert.equal(t('Sketch'), 'Skiss');
  assert.equal(t('Fillet'), 'Rundning');
  assert.equal(t('Design'), 'Konstruktion');
  assert.equal(t('Search commands'), 'Sök kommandon');
  assert.equal(tPrefs('Language'), 'Språk');
  assert.equal(t('{n} in the library', { n: 12 }), '12 i biblioteket');
  assert.equal(t('A word nobody has translated'), 'A word nobody has translated');   // English, never a key or a blank
  const labels = COMMAND_TABS.find(tab => tab.id === 'sketch').panels[0].commands.map(command => t(command.label));
  assert.deepEqual(labels.slice(0, 2), ['Ny skiss', 'Redigera skiss']);
  assert.equal(COMMAND_TABS.find(tab => tab.id === 'sketch').label, 'Sketch', 'the command map itself stays English (ids, data-label)');
  updateSetting('general.language', 'en');
  assert.equal(t('Sketch'), 'Sketch');
  assert.ok(JSON.parse(store.get('mt-studio.settings.v1') || '{}').values !== undefined, 'the choice is saved with the other settings');
});
