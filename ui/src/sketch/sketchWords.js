// What a size says in a text of the sketch, {width}: the same as kernel/sketch_sizes.in_words. A size can be words too, for a text only: `part = inputs.number`.
import { sizeBody } from './sizeName.js';

export const inWords = (sign, value) => (Number.isFinite(value) ? `${Number((sign === '#' ? value * 1000 : sign === '@' ? value * 180 / Math.PI : value).toFixed(4))}${sign === '#' ? ' mm' : sign === '@' ? '\u00b0' : ''}` : '');
const quoted = text => { const found = /^\s*"((?:[^"\\]|\\.)*)"\s*$/.exec(String(text ?? '')); return found ? found[1].replace(/\\(.)/g, '$1') : null; };
// The words a size stands for (a text in quotes, or a String parameter), or null when it is none.
export function wordsValue(text, parameters = []) {
  const body = sizeBody(text).trim(), own = quoted(body);
  if (own !== null) return own;
  const row = /^inputs\.\w+$/.test(body) && parameters.find(item => !item.size && item.name === body.slice(7));
  return row && (row.type === 'String' || row.type === 'Text') ? quoted(row.default) ?? String(row.default ?? '') : null;
}
export const usedInWords = texts => new Set(texts.flatMap(text => (/^\s*text\s/.test(text) ? [...String(text).matchAll(/\{([A-Za-z_]\w*)\}/g)].map(found => found[1]) : [])));
// A size given another name: the texts that show it follow.
export const renamedInWords = (items, was, name) => items.map(item => (item.t === 'raw' && /^\s*text\s/.test(item.text) && item.text.includes(`{${was}}`) ? { ...item, text: item.text.replaceAll(`{${was}}`, `{${name}}`) } : item));
