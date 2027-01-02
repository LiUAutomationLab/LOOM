import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { unitParts } from './tableLayout.js';
import { languageOf } from '../i18n/languages.js';

// A document that is read in more than one language (mtstudio/documents/languages.py; docs/architecture/MT_DOCUMENT_LANGUAGES.md).
//
// A document is in one language unless it has a `languages` section; then it carries translations of its labels, keyed by the written label. This file gives the reader a switch and the page a way to
// say a label in the chosen language. A document without the section never reaches any of it: no switch, and `label` gives the text back unchanged.

const LanguageContext = createContext(null);
const NAMES = { de: 'Deutsch', fr: 'Français', nb: 'Norsk', da: 'Dansk', fi: 'Suomi', es: 'Español', it: 'Italiano', nl: 'Nederlands' };
export const languageName = code => languageOf(code)?.label || NAMES[code] || code.toUpperCase();

const bareName = text => String(text ?? '').replace(/\s*(\[[^\][]*\]|\([^()]*\))\s*$/, '').trim();   // "Measured [mA]" -> "Measured"
const storeKey = path => `mt-doc-language:${path}`;
const read = path => { try { return localStorage.getItem(storeKey(path)) || ''; } catch { return ''; } };

export function LanguageProvider({ block, path, children }) {
  const languages = useMemo(() => block?.translations && Object.keys(block.translations).length ? [block.written, ...Object.keys(block.translations)] : null, [block]);
  const first = block?.show || block?.written;
  const [mode, setMode] = useState(() => { const saved = read(path); return languages && (languages.includes(saved) || saved === 'both') ? saved : first; });
  useEffect(() => { const saved = read(path); setMode(languages && (languages.includes(saved) || saved === 'both') ? saved : first); }, [path, languages, first]);
  const choose = next => { setMode(next); try { localStorage.setItem(storeKey(path), next); } catch { /* the choice is kept for this visit only */ } };
  const value = useMemo(() => {
    if (!languages) return block?.written ? { languages: null, mode: block.written, code: block.written, otherCode: '', main: text => text, second: () => '', node: text => text } : null;   // one language, but said: the page's own words follow it (DOC-048)
    const other = languages[1];   // `both` shows the written language with the first translation under it
    const look = (language, text) => {   // the label's translation; a column named without its unit ("Measured", where a footnote points) through its heading "Measured [mA]" (DOC-049)
      const map = block.translations[language] || {};
      if (map[text] != null) return map[text];
      const heading = Object.keys(map).find(key => bareName(key) === text && key !== text);
      return heading ? bareName(map[heading]) : undefined;
    };
    const into = (language, text) => (language === block.written ? text : look(language, text) ?? text);
    const main = text => (mode === 'both' ? text : into(mode, text));
    const second = text => (mode === 'both' ? look(other, text) || '' : '');
    return { languages, mode, choose, written: block.written, other, code: mode === 'both' ? block.written : mode, otherCode: mode === 'both' ? other : '', main, second, node: text => { const a = main(text), b = second(text); return b ? <>{a}<small className="dc-tr">{b}</small></> : a; } };
  }, [languages, mode, block]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

// what a page says a label in the chosen language; the text itself when the document has one language
export const useLanguage = () => useContext(LanguageContext) || { languages: null, code: 'en', otherCode: '', main: text => text, second: () => '', node: text => text };

// A table heading in the chosen language, its [unit] kept out of a caps look (DOC-047: "Measured [mA]" must not print as "MEASURED [MA]")
const withUnits = text => { const parts = unitParts(text); return parts.some(part => part.unit) ? parts.map((part, index) => part.unit ? <span key={index} className="dc-unit">{part.text}</span> : <React.Fragment key={index}>{part.text}</React.Fragment>) : text; };
export function HeadingText({ text }) {
  const lang = useLanguage(), second = lang.second(text);
  return <>{withUnits(lang.main(text))}{second && <small className="dc-tr">{second}</small>}</>;
}

export function LanguageSwitch() {
  const lang = useContext(LanguageContext);
  if (!lang?.languages) return null;
  const options = [...lang.languages.map(code => [code, code.toUpperCase(), languageName(code)]), ['both', `${lang.written.toUpperCase()} + ${lang.other.toUpperCase()}`, `${languageName(lang.written)} and ${languageName(lang.other)} together`]];
  const step = event => {   // arrows move the choice, one tab stop for the group, as a radio group does (R2-U47)
    const keys = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
    if (!(event.key in keys)) return;
    event.preventDefault(); event.stopPropagation();
    const at = Math.max(0, options.findIndex(([code]) => code === lang.mode)), next = options[(at + keys[event.key] + options.length) % options.length][0];
    const group = event.currentTarget;
    lang.choose(next);
    window.setTimeout(() => group?.querySelector('[aria-checked="true"]')?.focus(), 0);
  };
  return <div className="dc-lang" role="radiogroup" aria-label="Language of the document" onKeyDown={step}>
    {options.map(([code, label, title]) => <button key={code} type="button" role="radio" aria-checked={lang.mode === code} tabIndex={lang.mode === code ? 0 : -1} className={lang.mode === code ? 'on' : ''} title={title}
      onClick={event => { event.stopPropagation(); lang.choose(code); }}>{label}</button>)}
  </div>;
}
