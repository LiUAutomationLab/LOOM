// The MT tokenizer without CodeMirror (split from mtLanguage.js for SPD-013): the 3D view, peeks and chat blocks colour code with it
// and need not load the code editor. mtLanguage.js wraps it for the editor.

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
  // tokenTable (the editor's highlight tags) is added in mtLanguage.js, so this file needs no CodeMirror.
  languageData: { commentTokens: { line: '//', block: { open: '/*', close: '*/' } }, closeBrackets: { brackets: ['(', '[', '{', '"'] } },
};
