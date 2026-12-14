// Find and Go To in the Browser tree: step through the rows whose text matches (Enter next, Shift+Enter previous), or jump to a feature by name.
// Rows are the features in the file's order: { name, class, tags?, bindings? }. Pure helpers, tested in test-browser-find.mjs.
import { bindingsText, matchesQuery } from './browserFilter.js';

// a row is found by its name, class and tags, and by what is written inside it: its inputs and their values ("sizeX 0.2 m", "boxCorner")
const textOf = row => `${row.name} ${row.class || ''} ${(row.tags || []).join(' ')} ${bindingsText(row.bindings)}`;

// The names of the rows matching the text, in order (every word must appear; case does not matter). No text, no matches.
export const findMatches = (rows, text) => String(text || '').trim() ? rows.filter(row => matchesQuery(textOf(row), text)).map(row => row.name) : [];

// The match after (or before) the current one, wrapping round; with no current match, the first from the top (or the last, going back).
export function stepFind(matches, current, direction = 1) {
  if (!matches.length) return null;
  const at = matches.indexOf(current);
  if (at < 0) return direction < 0 ? matches.at(-1) : matches[0];
  return matches[(at + direction + matches.length) % matches.length];
}

// "3 of 7", "No match" or nothing while the box is empty.
export function findStatus(matches, current, text) {
  if (!String(text || '').trim()) return '';
  if (!matches.length) return 'No match';
  const at = matches.indexOf(current);
  return `${at < 0 ? '-' : at + 1} of ${matches.length}`;
}

// Go To by name: the exact name (any case), else the one name that starts with the text, else the one that contains it; null when none or when it is ambiguous.
export function goTo(rows, text) {
  const wanted = String(text || '').trim().toLowerCase();
  if (!wanted) return null;
  const names = rows.map(row => row.name), exact = names.find(name => name.toLowerCase() === wanted);
  if (exact) return exact;
  for (const test of [name => name.toLowerCase().startsWith(wanted), name => name.toLowerCase().includes(wanted)]) {
    const hits = names.filter(test);
    if (hits.length === 1) return hits[0];
    if (hits.length > 1) return null;
  }
  return null;
}
