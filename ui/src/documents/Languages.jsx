import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';

// A document that is read in more than one language (mtstudio/documents/languages.py; docs/architecture/MT_DOCUMENT_LANGUAGES.md).
//
// A document is in one language unless it has a `languages` section; then it carries translations of its labels, keyed by the written label. This file gives the reader a switch and the page a way to
// say a label in the chosen language. A document without the section never reaches any of it: no switch, and `label` gives the text back unchanged.

const LanguageContext = createContext(null);
const NAMES = { en: 'English', sv: 'Svenska', de: 'Deutsch', fr: 'Français', nb: 'Norsk', da: 'Dansk', fi: 'Suomi', es: 'Español', it: 'Italiano', nl: 'Nederlands' };
export const languageName = code => NAMES[code] || code.toUpperCase();

const storeKey = path => `mt-doc-language:${path}`;
const read = path => { try { return localStorage.getItem(storeKey(path)) || ''; } catch { return ''; } };

export function LanguageProvider({ block, path, children }) {
  const languages = useMemo(() => block?.translations && Object.keys(block.translations).length ? [block.written, ...Object.keys(block.translations)] : null, [block]);
  const first = block?.show || block?.written;
  const [mode, setMode] = useState(() => { const saved = read(path); return languages && (languages.includes(saved) || saved === 'both') ? saved : first; });
  useEffect(() => { const saved = read(path); setMode(languages && (languages.includes(saved) || saved === 'both') ? saved : first); }, [path, languages, first]);
  const choose = next => { setMode(next); try { localStorage.setItem(storeKey(path), next); } catch { /* the choice is kept for this visit only */ } };
  const value = useMemo(() => {
    if (!languages) return null;
    const other = languages[1];   // `both` shows the written language with the first translation under it
    const into = (language, text) => (language === block.written ? text : block.translations[language]?.[text] ?? text);
    const main = text => (mode === 'both' ? text : into(mode, text));
    const second = text => (mode === 'both' && block.translations[other]?.[text] ? block.translations[other][text] : '');
    return { languages, mode, choose, written: block.written, other, main, second, node: text => { const a = main(text), b = second(text); return b ? <>{a}<small className="dc-tr">{b}</small></> : a; } };
  }, [languages, mode, block]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

// what a page says a label in the chosen language; the text itself when the document has one language
export const useLanguage = () => useContext(LanguageContext) || { languages: null, main: text => text, second: () => '', node: text => text };

export function LanguageSwitch() {
  const lang = useContext(LanguageContext);
  if (!lang) return null;
  const options = [...lang.languages.map(code => [code, code.toUpperCase(), languageName(code)]), ['both', `${lang.written.toUpperCase()} + ${lang.other.toUpperCase()}`, `${languageName(lang.written)} and ${languageName(lang.other)} together`]];
  return <div className="dc-lang" role="radiogroup" aria-label="Language of the document">
    {options.map(([code, label, title]) => <button key={code} type="button" role="radio" aria-checked={lang.mode === code} className={lang.mode === code ? 'on' : ''} title={title}
      onClick={event => { event.stopPropagation(); lang.choose(code); }}>{label}</button>)}
  </div>;
}
