import { StringStream } from '@codemirror/language';
import { mtStream } from './mtLanguage.js';
import { indexSource } from './mtSymbols.js';
import { semanticRanges } from './mtSemantics.js';

// MT text coloured the same way as the editor, without an editor: for previews, peeks and chat blocks that only show code.
// The classes are the editor's (cm-mt-*), so one palette in styles.css colours both.
const CLASS = {
  definitionKeyword: 'cm-mt-section', keyword: 'cm-mt-keyword', namespace: 'cm-mt-namespace', typeName: 'cm-mt-type', string: 'cm-mt-string',
  number: 'cm-mt-number', unit: 'cm-mt-unit', bool: 'cm-mt-constant', function: 'cm-mt-function', propertyName: 'cm-mt-property',
  variableName: 'cm-mt-variable', operator: 'cm-mt-operator', punctuation: 'cm-mt-punctuation', comment: 'cm-mt-comment',
};

// The lines of `text`, each a list of [piece, className or ''] that joins back to the line exactly.
// A name declared in the same text also gets its meaning (cm-mt-sem-input, ...), as in the editor.
export function highlightMt(text) {
  const source = String(text ?? ''), index = indexSource(source);
  const meaning = new Map(semanticRanges(index.masked, index).map(([from, , kind]) => [from, `cm-mt-sem-${kind}`]));
  const state = mtStream.startState(), lines = [];
  let offset = 0;
  for (const line of source.split('\n')) {
    const pieces = [], stream = new StringStream(line, 2, 2);
    while (!stream.eol()) {
      const style = mtStream.token(stream, state);
      if (stream.pos === stream.start) stream.next();   // never stall on a character the tokenizer skips
      const piece = line.slice(stream.start, stream.pos), sem = meaning.get(offset + stream.start);
      const cls = [CLASS[style] || '', sem || ''].filter(Boolean).join(' ');
      const last = pieces[pieces.length - 1];
      if (last && last[1] === cls) last[0] += piece; else pieces.push([piece, cls]);
      stream.start = stream.pos;
    }
    lines.push(pieces);
    offset += line.length + 1;
  }
  return lines;
}
