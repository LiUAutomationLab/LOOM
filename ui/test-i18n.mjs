// The interface languages (i18n/languages.js). Every language in the list is checked the same way: the words the app asks for have an
// entry, the {holes} match, a gap shows English, the page's lang attribute follows and command ids stay. Then Swedish word by word.
// Run: node --test test-i18n.mjs  (or node test-i18n.mjs --missing pl to list the gaps of a language; without one, Swedish)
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
const { PAGES, SETTINGS, updateSetting, getValues, loadValues } = await import('./src/settings.js');
const { STEPS } = await import('./src/walkthrough.js');
const { TABLES, PREFS_TABLES, t, tPrefs, translate, currentLanguage, LANGUAGES, loadLanguage } = await import('./src/i18n/index.js');
const { languageTag } = await import('./src/i18n/languages.js');
const { applyValues } = await import('./src/applySettings.js');
const unloaded = LANGUAGES.filter(language => language.load).map(language => translate('{n} in the library', { n: 12 }, language.id));
for (const language of LANGUAGES) if (language.load) await loadLanguage(language.id);   // fetched on demand in the page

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
// The words of the Preferences window: pages, groups, sections, labels and choices (help texts are a later step). The languages keep their own names.
export function settingsWords() {
  const words = new Set(PAGES.flatMap(page => [page.label, page.group]));
  for (const row of SETTINGS) { words.add(row.label); words.add(row.section); if (row.id !== 'general.language') for (const option of row.options || []) words.add(String(option.label)); }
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
const sv = TABLES.sv;
// What a language has no entry for, by kind of word.
function gaps(id) {
  const words = TABLES[id], prefs = PREFS_TABLES[id], none = word => !(word in words), nowhere = word => none(word) && !(word in prefs);
  return { ribbon: ribbonWords().filter(none), tips: ribbonTips().filter(none), Preferences: settingsWords().filter(nowhere), 't()': [...codeWords()].filter(([word]) => nowhere(word)) };
}

if (process.argv.includes('--missing')) {
  const id = process.argv[process.argv.indexOf('--missing') + 1] || 'sv';
  if (!TABLES[id]) { console.error(`No language ${id} in src/i18n/languages.js`); process.exit(1); }
  const { 't()': code, ...rest } = gaps(id);
  console.log([...new Set([...Object.values(rest).flat(), ...code.map(([word]) => word)])].map(word => JSON.stringify(word)).join('\n'));
  process.exit(0);
}

test('the list of languages: English first, each with a tag, a name and words, and Preferences offers them all', () => {
  assert.equal(LANGUAGES[0].id, 'en');
  assert.equal(new Set(LANGUAGES.map(language => language.id)).size, LANGUAGES.length, 'no language twice');
  for (const { id, label, load } of LANGUAGES) {
    assert.deepEqual(Intl.getCanonicalLocales(id), [id], `${id} is a language tag`);
    assert.ok(label?.trim(), `${id} has a name`);
    assert.equal(typeof load, id === 'en' ? 'undefined' : 'function');
  }
  const row = SETTINGS.find(item => item.id === 'general.language');
  assert.ok(row, 'Preferences > General has a Language setting');
  assert.deepEqual(row.options, LANGUAGES.map(({ id, label }) => ({ value: id, label })));
  assert.equal(row.default, 'en');
});

test('the scan for words still sees the code', () => {
  assert.ok(ribbonTips().length > 1000, `found ${ribbonTips().length} tips`);
  assert.ok(codeWords().size > 150, `found ${codeWords().size} t() words`);
});

test('before its words have landed a language reads as English', () => {
  assert.ok(unloaded.length);
  for (const text of unloaded) assert.equal(text, '12 in the library');
});

const page = { dataset: {}, style: { setProperty() {}, removeProperty() {} }, classList: { toggle() {} }, setAttribute() {}, removeAttribute() {} };
const withPage = work => {   // applyValues writes to the page: a stand-in, for these checks only
  const before = globalThis.document;
  globalThis.document = { documentElement: page, getElementById: () => null, querySelector: () => null, createElement: () => ({ remove() {} }), head: { append() {}, appendChild() {} } };
  try { work(); } finally { if (before === undefined) delete globalThis.document; else globalThis.document = before; }
};

for (const { id, label, load, complete } of LANGUAGES) {
  test(`${label}: the page's lang attribute is ${id}`, () => {
    updateSetting('general.language', id);
    try { withPage(() => applyValues(getValues())); } finally { updateSetting('general.language', 'en'); }
    assert.equal(page.lang, id);
  });
  if (!load) continue;

  test(`${label}: every ribbon word, tip, Preferences word and t() text has an entry${complete ? '' : ' (under way: counted, not required)'}`, context => {
    const open = gaps(id), count = Object.entries(open).map(([kind, rows]) => `${rows.length} ${kind}`).join(', ');
    if (complete) for (const [kind, rows] of Object.entries(open)) assert.deepEqual(rows, [], `${rows.length} ${kind} texts have no ${label}`);
    else context.diagnostic(`no ${label} yet: ${count}`);
  });

  test(`${label}: an entry keeps the {holes} of its English, and is not empty`, () => {
    const kinds = new Intl.PluralRules(id).resolvedOptions().pluralCategories;
    const fits = (english, text) => typeof text === 'string' && text.trim() && holes(english) === holes(text);
    const good = ([english, entry]) => {
      if (typeof entry === 'string') return fits(english, entry);
      const { by, ...forms } = entry || {};   // the forms of a counted text: `other` is the one always used when no form fits
      return 'other' in forms && Object.entries(forms).every(([kind, text]) => kinds.includes(kind) && fits(english, text)) && (by === undefined || holes(english).split(',').includes(by));
    };
    const bad = [TABLES[id], PREFS_TABLES[id]].flatMap(table => Object.entries(table)).filter(row => !good(row)).map(([english]) => english);
    assert.deepEqual(bad, []);
  });

  test(`${label}: a text with no entry shows its English, and command ids and names in the code stay`, () => {
    const before = JSON.stringify([COMMAND_TABS, WORKSPACES, SETTINGS]);
    updateSetting('general.language', id);
    try {
      assert.equal(currentLanguage(), id);
      assert.equal(t('A word nobody has translated, {n}', { n: 3 }), 'A word nobody has translated, 3');   // English, never a key or a blank
      assert.equal(tPrefs('A word nobody has translated'), 'A word nobody has translated');
      for (const word of [...ribbonWords(), ...ribbonTips()]) assert.ok(t(word), word);
      assert.equal(JSON.stringify([COMMAND_TABS, WORKSPACES, SETTINGS]), before);
    } finally { updateSetting('general.language', 'en'); }
  });
}

test('a saved language that is not in the list reads as English', () => {
  assert.equal(languageTag('xx'), 'en');
  assert.equal(languageTag(undefined), 'en');
  const { values } = JSON.parse(store.get('mt-studio.settings.v1') || '{"values":{}}');
  store.set('mt-studio.settings.v1', JSON.stringify({ values: { ...values, 'general.language': 'xx' } }));
  assert.equal(loadValues()['general.language'], 'en');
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
