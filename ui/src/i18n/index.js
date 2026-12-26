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

export const LANGUAGES = [{ id: 'en', label: 'English' }, { id: 'sv', label: 'Svenska' }];
// The Swedish words (360 KB) are fetched only when Swedish is chosen, not with the first page: English shows until they land.
const LOADERS = { sv: () => import('./sv.js') };
export const TABLES = { en: {}, sv: null };
// Words of the Preferences window, looked up there before the main table: a word can read differently there (Extend, Size, Bottom ...).
export const PREFS_TABLES = { en: {}, sv: null };
const SETTING = 'general.language';

const loading = {};
export function loadLanguage(id) {
  if (TABLES[id]) return Promise.resolve(true);
  if (!LOADERS[id]) return Promise.resolve(false);
  loading[id] ||= LOADERS[id]().then(module => {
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
  if (LOADERS[id]) loadLanguage(id);
  return 'en';
};

// Words asked for in a language that has no entry for them, for the test and for `window.mtMissingWords()` in the console.
const missing = new Set();
const fill = (text, vars) => vars ? text.replace(/\{(\w+)\}/g, (hole, name) => (name in vars ? String(vars[name]) : hole)) : text;

export function translate(text, vars, language = currentLanguage()) {
  if (typeof text !== 'string' || !text) return text;
  if (language === 'en') return fill(text, vars);
  const word = TABLES[language]?.[text];
  if (word === undefined) missing.add(text);
  return fill(word ?? text, vars);
}
export const t = (text, vars) => translate(text, vars);
export function tPrefs(text, vars, language = currentLanguage()) {
  const word = typeof text === 'string' ? PREFS_TABLES[language]?.[text] : undefined;
  return word === undefined ? translate(text, vars, language) : fill(word, vars);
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
