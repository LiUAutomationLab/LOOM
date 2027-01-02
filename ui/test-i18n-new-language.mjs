// Adding a language takes one row in i18n/languages.js and its words. A Polish and a Kazakh made up here, never shipped, are added the
// way a contributor would: Preferences offers them, the words show, counted texts take their plural form, a gap shows English.
// Run: node --test test-i18n-new-language.mjs
import test from 'node:test';
import assert from 'node:assert/strict';

const store = new Map();
globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)), removeItem: key => store.delete(key) };
globalThis.window = { localStorage: globalThis.localStorage, dispatchEvent() {}, addEventListener() {}, removeEventListener() {} };

const { LANGUAGES, languageTag } = await import('./src/i18n/languages.js');
const row = (id, label, words, prefs) => { const at = LANGUAGES.findIndex(language => language.id === id); if (at >= 0) LANGUAGES.splice(at, 1); LANGUAGES.push({ id, label, load: async () => ({ default: words, prefs }) }); };
row('pl', 'Polski', {
  Sketch: 'Szkic',
  '{n} in the library': { one: '{n} plik w bibliotece', few: '{n} pliki w bibliotece', many: '{n} plików w bibliotece', other: '{n} pliku w bibliotece' },
  '{name}: {done} of {all}': { by: 'all', few: '{name}: {done} z {all} (few)', other: '{name}: {done} z {all}' },
}, { Language: 'Język' });
row('kk', 'Қазақша', { Sketch: 'Эскиз', Search: 'Іздеу' });

const { SETTINGS, updateSetting, loadValues } = await import('./src/settings.js');
const { currentLanguage, loadLanguage, t, tPrefs } = await import('./src/i18n/index.js');

test('one row is enough: Preferences offers the language, the choice is saved and the page tag follows', () => {
  const options = SETTINGS.find(item => item.id === 'general.language').options;
  for (const [value, label] of [['pl', 'Polski'], ['kk', 'Қазақша']]) {
    assert.ok(options.some(option => option.value === value && option.label === label), label);
    updateSetting('general.language', value);
    assert.equal(loadValues()['general.language'], value);
    assert.equal(languageTag(value), value);
  }
});

test('English shows until the words land, then the language, and English again where it has no word', async () => {
  updateSetting('general.language', 'pl');
  assert.equal(currentLanguage(), 'en');
  assert.equal(t('Sketch'), 'Sketch');
  assert.equal(await loadLanguage('pl'), true);
  assert.equal(t('Sketch'), 'Szkic');
  assert.equal(tPrefs('Language'), 'Język');
  assert.equal(t('Fillet'), 'Fillet');
  await loadLanguage('kk');
  updateSetting('general.language', 'kk');
  assert.equal(t('Search'), 'Іздеу');
});

test('a counted text takes the plural form of its number', () => {
  updateSetting('general.language', 'pl');
  const say = n => t('{n} in the library', { n });
  assert.deepEqual([1, 3, 5, 12, 22].map(say), ['1 plik w bibliotece', '3 pliki w bibliotece', '5 plików w bibliotece', '12 plików w bibliotece', '22 pliki w bibliotece']);
  assert.equal(say('3'), '3 pliki w bibliotece');       // a number already made into text
  assert.equal(say('many'), 'many pliku w bibliotece');   // not a number: the `other` form
  assert.equal(t('{name}: {done} of {all}', { name: 'A', done: 1, all: 3 }), 'A: 1 z 3 (few)');   // `by` names the hole that counts
  assert.equal(t('{name}: {done} of {all}', { name: 'A', done: 3, all: 5 }), 'A: 3 z 5');
  updateSetting('general.language', 'en');
  assert.equal(say(3), '3 in the library');
});
