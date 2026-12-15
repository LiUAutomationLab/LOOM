import { StreamLanguage, HighlightStyle, foldService, syntaxHighlighting } from '@codemirror/language';
import { tags } from '@lezer/highlight';

// The words MT uses, the same lists as the parser (mtLexicon.js is written from mtstudio/language/mt_lexicon.py).
import { mateWordAt } from './mtMateLines.js';
import { CONSTANTS, KEYWORDS, NAMESPACES, OLD_SECTIONS, SECTIONS, UNIT_WORDS, MATE_JOINS } from './mtLexicon.js';
export { CONSTANTS, KEYWORDS, NAMESPACES, OLD_SECTIONS, SECTIONS };
const sectionSet = new Set([...SECTIONS, ...Object.keys(OLD_SECTIONS)]), keywordSet = new Set(KEYWORDS), unitSet = new Set(UNIT_WORDS);
const namespaceSet = new Set([...NAMESPACES, 'configuration', 'algorithm']), constantSet = new Set(CONSTANTS), mateJoins = new Set(MATE_JOINS);

// A small tokenizer: comments, strings, numbers with their unit, reserved words, class paths, calls, members and operators.
// The editor's semantic layer (mtSemantics.js) then colours declared names by what they are.
export const mtStream = {
  name: 'mt',
  // classPath: 1 just after `module`, 2 inside its class path; generic: depth of `<...>` after a type name
  startState: () => ({ afterNumber: false, afterDot: false, afterType: false, classPath: 0, generic: 0, inComment: false, mate: false }),
  token(stream, state) {
    if (state.inComment) { if (stream.skipTo('*/')) { stream.match('*/'); state.inComment = false; } else stream.skipToEnd(); return 'comment'; }
    if (stream.eatSpace()) { if (state.classPath === 2 && !state.generic) state.classPath = 0; state.afterType = false; return null; }
    if (stream.match('//')) { stream.skipToEnd(); return 'comment'; }
    if (stream.match('/*')) { state.inComment = true; if (stream.skipTo('*/')) { stream.match('*/'); state.inComment = false; } else stream.skipToEnd(); return 'comment'; }
    if (stream.match(/^"(?:[^"\\]|\\.)*"?/)) { state.afterNumber = state.afterDot = false; return 'string'; }
    if (!state.afterDot && stream.match(/^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?/)) { state.afterNumber = true; return 'number'; }
    // `hinge door.pin in frame.barrel turn 30 deg;`: the first word and the words between the faces are keywords in that line only
    if (!state.mate && !state.classPath && /(?:^|[;{}])\s*$/.test(stream.string.slice(0, stream.pos))) {
      const mate = mateWordAt(stream.string.slice(stream.pos));
      if (mate) { stream.match(mate); state.mate = true; state.afterNumber = state.afterDot = false; return 'keyword'; }
    }
    if (stream.match(/^[A-Za-z_][A-Za-z0-9_]*/)) {
      const word = stream.current(), unit = state.afterNumber, member = state.afterDot;
      state.afterNumber = state.afterDot = state.afterType = false;
      if (unit && unitSet.has(word)) return 'unit';   // `3 kg` is not a model unit: it is not coloured as one
      if (state.classPath) { state.classPath = 2; state.afterType = true; return 'typeName'; }   // every segment of `module Geometry.Solids.Box`
      if (member) return stream.match(/^\s*\(/, false) ? 'function' : 'propertyName';
      if (sectionSet.has(word) && stream.match(/^\s*\{/, false)) return 'definitionKeyword';
      if (state.mate && mateJoins.has(word)) return 'keyword';
      if (namespaceSet.has(word) && stream.match(/^\s*\./, false)) return 'namespace';
      if (word === 'module') { state.classPath = 1; return 'keyword'; }
      if (keywordSet.has(word)) return 'keyword';
      if (constantSet.has(word)) return 'bool';
      if (stream.match(/^\s*\(/, false)) return 'function';
      if (/^[A-Z]/.test(word)) { state.afterType = true; return 'typeName'; }
      return 'variableName';
    }
    state.afterNumber = false;
    // the angle brackets of `List<Solid>` are punctuation, not comparisons
    if (state.afterType && stream.eat('<')) { state.generic++; state.afterType = false; return 'punctuation'; }
    if (state.generic && stream.eat('>')) { state.generic--; return 'punctuation'; }
    if (state.generic && stream.eat(',')) return 'punctuation';
    state.afterType = false;
    if (stream.match(/^[=+\-*\/<>!&|%^?:]+/)) { state.afterDot = false; state.classPath = 0; return 'operator'; }
    const char = stream.next();
    if (char === ';') state.mate = false;
    state.afterDot = char === '.';
    if (char !== '.') state.classPath = 0;
    return char === '.' ? 'punctuation' : null;
  },
  tokenTable: {
    unit: tags.unit, namespace: tags.namespace, propertyName: tags.propertyName, function: tags.function(tags.variableName),
    typeName: tags.typeName, operator: tags.operator, bool: tags.bool, punctuation: tags.punctuation,
  },
  languageData: { commentTokens: { line: '//', block: { open: '/*', close: '*/' } }, closeBrackets: { brackets: ['(', '[', '{', '"'] } },
};

// Colours live in CSS variables (styles.css) so the light and dark themes both read well.
const highlight = HighlightStyle.define([
  { tag: tags.definitionKeyword, class: 'cm-mt-section' },
  { tag: tags.keyword, class: 'cm-mt-keyword' },
  { tag: tags.namespace, class: 'cm-mt-namespace' },
  { tag: tags.typeName, class: 'cm-mt-type' },
  { tag: tags.string, class: 'cm-mt-string' },
  { tag: tags.number, class: 'cm-mt-number' },
  { tag: tags.unit, class: 'cm-mt-unit' },
  { tag: tags.bool, class: 'cm-mt-constant' },
  { tag: tags.function(tags.variableName), class: 'cm-mt-function' },
  { tag: tags.propertyName, class: 'cm-mt-property' },
  { tag: tags.variableName, class: 'cm-mt-variable' },
  { tag: tags.operator, class: 'cm-mt-operator' },
  { tag: tags.punctuation, class: 'cm-mt-punctuation' },
  { tag: tags.comment, class: 'cm-mt-comment' },
]);

// Fold a block from the end of the line that opens `{` to the line that closes it.
const braceFolding = foldService.of((state, lineStart, lineEnd) => {
  const text = state.doc.sliceString(lineStart, lineEnd).replace(/\/\/.*$/, '').trimEnd();
  if (!text.endsWith('{')) return null;
  const rest = state.doc.sliceString(lineEnd, state.doc.length);
  let depth = 1;
  for (let index = 0; index < rest.length; index++) {
    const char = rest[index];
    if (char === '/' && rest[index + 1] === '/') { while (index < rest.length && rest[index] !== '\n') index++; continue; }
    if (char === '"') { index++; while (index < rest.length && rest[index] !== '"' && rest[index] !== '\n') index++; continue; }
    if (char === '{') depth++;
    if (char === '}' && --depth === 0) return index > 0 ? { from: lineEnd, to: lineEnd + index } : null;
  }
  return null;
});

export const mtLanguage = [StreamLanguage.define(mtStream), syntaxHighlighting(highlight), braceFolding];
