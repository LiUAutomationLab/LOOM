// The interface languages: the one list. The loader and t() (index.js), Preferences > General > Language (settings.js), the lang
// attribute of the page (applySettings.js) and the tests (test-i18n.mjs) all read it, so a new language is one row here and its words.
// How to add one: README.md in this folder. Nothing is imported here, so settings.js can read it.
//
//   id        the language tag (BCP 47): saved as the setting, and the page's lang attribute
//   label     the language's own name for itself, shown in Preferences
//   load      fetches the words, only when the language is chosen (Swedish is 360 KB). English is the source and has none
//   complete  the tests fail when an English text has no entry. Leave it out while a translation is under way: a gap shows English
export const SOURCE = 'en';
export const LANGUAGES = [
  { id: 'en', label: 'English' },
  { id: 'sv', label: 'Svenska', load: () => import('./sv.js'), complete: true },
];
export const languageOf = id => LANGUAGES.find(language => language.id === id);
/** The lang attribute for a saved choice: a language no longer in the list reads as English. */
export const languageTag = id => languageOf(id)?.id ?? SOURCE;
