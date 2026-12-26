// Source checks read the English: the interface wraps shown text in t() for the second language
// (docs/I18N.md), and tests that look for words in the code should not care. readSource() reads a
// file like readFileSync and undoes the wrapping: {t('Text')} -> Text, title={t('Text')} -> title="Text",
// t('{n} parts', { n: count }) -> `${count} parts`, t('Text') -> 'Text'.
import { readFileSync } from 'node:fs';

const STR = "'((?:[^'\\\\]|\\\\.)*)'";
const unq = s => s.replace(/\\(['\\])/g, '$1');
// { a: expr, b: other(x, y) } -> Map a -> expr (split at ", name: " only)
function vars(body) {
  const out = new Map();
  for (const part of body.split(/,\s*(?=[A-Za-z_$][\w$]*\s*:)/)) {
    const m = part.match(/^\s*([A-Za-z_$][\w$]*)\s*:\s*([\s\S]*?)\s*$/);
    if (m) out.set(m[1], m[2]);
  }
  return out;
}
const fill = (text, map, wrap) => text.replace(/\{(\w+)\}/g, (all, name) => (map.has(name) ? wrap(map.get(name)) : all));

export function plainSource(source) {
  if (typeof source !== 'string' || !source.includes("t('")) return source;
  return source
    // attribute: name={t('Text')} -> name="Text"
    .replace(new RegExp(`=\\{t\\(${STR}\\)\\}`, 'g'), (all, text) => `="${unq(text)}"`)
    // attribute with values: name={t('A {n}', { n: x })} -> name={`A ${x}`}
    .replace(new RegExp(`=\\{t\\(${STR},\\s*\\{([^{}]*(?:\\{[^{}]*\\}[^{}]*)*)\\}\\s*\\)\\}`, 'g'), (all, text, body) => '={`' + fill(unq(text), vars(body), expr => '${' + expr + '}') + '`}')
    // JSX child with values: {t('A {n} B', { n: x })} -> A {x} B
    .replace(new RegExp(`\\{t\\(${STR},\\s*\\{([^{}]*(?:\\{[^{}]*\\}[^{}]*)*)\\}\\s*\\)\\}`, 'g'), (all, text, body) => fill(unq(text), vars(body), expr => `{${expr}}`))
    // JSX child: {t('Text')} -> Text
    .replace(new RegExp(`\\{t\\(${STR}\\)\\}`, 'g'), (all, text) => unq(text))
    // expression with values: t('A {n}', { n: x }) -> `A ${x}`
    .replace(new RegExp(`\\bt\\(${STR},\\s*\\{([^{}]*(?:\\{[^{}]*\\}[^{}]*)*)\\}\\s*\\)`, 'g'), (all, text, body) => '`' + fill(unq(text), vars(body), expr => '${' + expr + '}') + '`')
    // expression: t('Text') -> 'Text'
    .replace(new RegExp(`\\bt\\(${STR}\\)`, 'g'), (all, text) => `'${text}'`);
}

export function readSource(...args) {
  return plainSource(readFileSync(...args));
}
