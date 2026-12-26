import { StreamLanguage, HighlightStyle, foldService, syntaxHighlighting } from '@codemirror/language';
import { tags } from '@lezer/highlight';
import { mtStream } from './mtStream.js';
export { CONSTANTS, KEYWORDS, NAMESPACES, OLD_SECTIONS, SECTIONS, mtStream } from './mtStream.js';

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

const tokenTable = {
  unit: tags.unit, namespace: tags.namespace, propertyName: tags.propertyName, function: tags.function(tags.variableName),
  typeName: tags.typeName, operator: tags.operator, bool: tags.bool, punctuation: tags.punctuation,
};
export const mtLanguage = [StreamLanguage.define({ ...mtStream, tokenTable }), syntaxHighlighting(highlight), braceFolding];
