# Interface languages

English is the source: it is written in the code, and its text is the key. `languages.js` is the one list of languages.

## Add a language

1. Make `pl.js` in this folder (the language tag as its name) with the words you have. Copy the layout of `sv.js`, which splits them over `sv/`.

   ```js
   export const prefs = { 'Extend': 'Rozszerzenia' };   // words that read differently in the Preferences window; may be empty
   export default { 'Sketch': 'Szkic', 'Search commands': 'Szukaj poleceń' };
   ```

2. Add its row to `languages.js`:

   ```js
   { id: 'pl', label: 'Polski', load: () => import('./pl.js') },
   ```

Preferences > General > Language, the loader, the page's `lang` attribute and the tests read that row. Nothing else names a language.

In `ui/`, `node --test test-i18n.mjs` checks every language in the list and `node test-i18n.mjs --missing pl` prints the English texts that have no
entry yet. A gap shows English, so a partly done language works. Add `complete: true` to the row once all is translated: from then on a gap fails the tests.

## Writing entries

- Keep the `{holes}` of the English; their order is free.
- A counted text can have plural forms, named as in `Intl.PluralRules`. `other` is required and is used when no form fits:

  ```js
  '{n} in the library': { one: '{n} plik', few: '{n} pliki', many: '{n} plików', other: '{n} pliku' }
  ```

  The form follows the first whole number given to the text. With more than one number, name the one that counts: `by: 'n'`.
  Some sentences are still put together from pieces in the code ("3" + "steps were"). Those cannot take forms until the code says them as one text.
- The interface font (IBM Plex) has the Polish, Lithuanian and Kazakh letters, Cyrillic included.
- Command ids, saved values and the MT language stay English. Messages from the server are mostly English for now.
- The words around a document page ("Table", "Revision", the months) follow the document's language, not this one: `../documents/pageWords.js`, also with English for what is missing.
