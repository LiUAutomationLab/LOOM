// A file in the words MT had before 2026-12-14 (`algorithm`, `configuration`, an Extrude's `reverse`) is still read. The Problems list says so once, at the
// first one, with a fix that writes the new words (the command file.new_words; mtstudio/language/mt_words.py does the same for a whole library).
import { OLD_INPUTS, OLD_SECTIONS } from './mtLexicon.js';

const BARE = Object.fromEntries(Object.entries(OLD_INPUTS).map(([name, renamed]) => [name.split('.').at(-1), renamed]));      // after `use Geometry.Solids.*;`
const renamedInputs = className => { const name = String(className || '').split('<')[0]; return OLD_INPUTS[name] || (name.includes('.') ? null : BARE[name]); };

/** The older words of a file: { from, to, words: [[old, new]], count }, or null. `index`: indexSource of the text. */
export function oldWords(index) {
  const masked = index?.masked || '', found = [];
  const take = (pattern, now) => { for (const hit of masked.matchAll(pattern)) found.push({ from: hit.index + hit[1].length, old: hit[2], now: now(hit[2]) }); };
  const document = /\brole\s+Document\s*;/.test(masked);      // a drawing has other sections: only its summary had another name
  take(document ? /(^|[\s;{}])(naturalLanguage)(?=\s*\{)/g : /(^|[\s;{}])(naturalLanguage|methodSignature|configuration|algorithm)(?=\s*\{)/g, word => OLD_SECTIONS[word]);
  if (!document) take(/(^|[^\w.])(algorithm|configuration)(?=\s*\.\s*[A-Za-z_])/g, word => OLD_SECTIONS[word]);
  for (const symbol of index?.instances?.values() || []) for (const [old, now] of Object.entries(renamedInputs(symbol.className) || {})) take(new RegExp(`((?:^|[^\\w.])${symbol.name}\\.)(${old})(?=\\s*=)`, 'g'), () => now);
  if (!found.length) return null;
  found.sort((a, b) => a.from - b.from);
  return { from: found[0].from, to: found[0].from + found[0].old.length, words: [...new Map(found.map(row => [row.old, row.now]))], count: found.length };
}

/** The line of the Problems list. */
export function oldWordsText({ words, count }) {
  return `Older words: ${words.map(([old, now]) => `${old} is now ${now}`).join(', ')} (${count} place${count === 1 ? '' : 's'}). The file still works.`;
}
export const NEW_WORDS_FIX = { id: 'new-words', label: 'Use the new words', command: 'file.new_words', params: {} };
