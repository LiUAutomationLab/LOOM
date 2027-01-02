// The interface language (Preferences > General > Language). English is the source: every word is written in English in the code, and
// t('English text') returns it in the chosen language, or the English itself when the table has no word for it yet. So nothing ever shows
// a key or a blank, and a new English string works at once; test-i18n.mjs lists what is still untranslated.
//
//   t('Search commands')                      -> 'Sök kommandon'
//   t('{n} more commands', { n: 3 })          -> '3 kommandon till'   (the {name} holes are filled in both languages)
//
// Command ids, data-label, tab ids and saved values stay English: only what is shown is translated. Words inside a document page follow
// the document's own language (documents/Languages.jsx), not this one. Messages from the server are English for now.
import { useSyncExternalStore } from 'react';
import { getValues, setValues, subscribe } from '../settings.js';
import { LANGUAGES, SOURCE, languageOf } from './languages.js';

export { LANGUAGES };
// The words of a language are fetched only when it is chosen, not with the first page: English shows until they land.
export const TABLES = { [SOURCE]: {} };
// Words of the Preferences window, looked up there before the main table: a word can read differently there (Extend, Size, Bottom ...).
export const PREFS_TABLES = { [SOURCE]: {} };
const SETTING = 'general.language';

const loading = {};
export function loadLanguage(id) {
  if (TABLES[id]) return Promise.resolve(true);
  const load = languageOf(id)?.load;
  if (!load) return Promise.resolve(false);
  loading[id] ||= load().then(module => {
    TABLES[id] = module.default;
    PREFS_TABLES[id] = module.prefs || {};
    // the page draws again as after a change of language: every part that shows words follows the settings (a new object, not saved)
    if (getValues()?.[SETTING] === id) setValues({ ...getValues() }, { persist: false });
    return true;
  }, () => { delete loading[id]; return false; });
  return loading[id];
}

// A language whose words have not landed yet reads as English, and starts fetching them.
export const currentLanguage = () => {
  const id = getValues()?.[SETTING];
  if (TABLES[id]) return id;
  loadLanguage(id);
  return SOURCE;
};

// Words asked for in a language that has no entry for them, for the test and for `window.mtMissingWords()` in the console.
const missing = new Set();
const fill = (text, vars) => vars ? text.replace(/\{(\w+)\}/g, (hole, name) => (name in vars ? String(vars[name]) : hole)) : text;

// An entry is a text, or the forms of a counted one, for languages with more than one plural (Polish, Lithuanian):
//   '{n} files': { one: '{n} plik', few: '{n} pliki', many: '{n} plików', other: '{n} pliku' }
// The names are those of Intl.PluralRules. The form follows the first value given that is a whole number; `by: 'name'` picks another.
const rules = {};
const counts = value => typeof value === 'number' || /^\d+$/.test(value);
function form(entry, vars, language) {
  if (typeof entry !== 'object') return entry;
  const value = entry.by ? vars?.[entry.by] : Object.values(vars || {}).find(counts);
  rules[language] ||= new Intl.PluralRules(language);
  return (counts(value) && entry[rules[language].select(Number(value))]) || entry.other;
}

export function translate(text, vars, language = currentLanguage()) {
  if (typeof text !== 'string' || !text) return text;
  if (language === SOURCE) return fill(text, vars);
  const word = TABLES[language]?.[text];
  if (word === undefined) missing.add(text);
  return fill(form(word ?? text, vars, language), vars);
}
export const t = (text, vars) => translate(text, vars);
export function tPrefs(text, vars, language = currentLanguage()) {
  const word = typeof text === 'string' ? PREFS_TABLES[language]?.[text] : undefined;
  return word === undefined ? translate(text, vars, language) : fill(form(word, vars, language), vars);
}
export const missingWords = () => [...missing].sort();
if (typeof window !== 'undefined') window.mtMissingWords = missingWords;

// The language in a component: it renders again when the language changes, so a switch needs no reload.
export function useLanguage() {
  return useSyncExternalStore(subscribe, currentLanguage, currentLanguage);
}
export function useT() {
  const language = useLanguage();
  return (text, vars) => translate(text, vars, language);
}
