const qualified = String.raw`[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)*`;
const nonCode = /\/\*[\s\S]*?(?:\*\/|$)|\/\/[^\n]*|"(?:\\[\s\S]|[^"\\])*(?:"|$)/g;

function visibleCode(text) {
  const scopes = [''];
  let start = 0;
  for (const match of text.matchAll(/[{}]/g)) {
    scopes[scopes.length - 1] += text.slice(start, match.index);
    if (match[0] === '{') {
      scopes.push('{');
    } else if (scopes.length > 1) {
      scopes.pop();
      scopes[scopes.length - 1] += '{}';
    }
    start = match.index + 1;
  }
  return scopes.join('') + text.slice(start);
}

export function mtCompletionContext(text, position) {
  let inNonCode = false;
  const code = text.slice(0, position).replace(nonCode, (value, index) => {
    if (index + value.length === position) inNonCode = true;
    return value.replace(/[^\n]/g, ' ');
  });
  if (inNonCode) return null;

  const tail = code.slice(Math.max(code.lastIndexOf(';'), code.lastIndexOf('{'), code.lastIndexOf('}')) + 1);
  const query = (kind, match, extra = {}) => {
    const fragment = match.at(-1);
    const suffix = text.slice(position).match(kind === 'port' || kind === 'slot' ? /^\w*/ : /^[\w.]*/)[0];
    return { kind, from: position - fragment.length, to: position + suffix.length, ...extra };
  };
  const base = tail.match(/^\s*\uFEFF?MT\s+\w+\s+extends\s+([\w.]*)$/);
  if (base) return query('base', base);
  const module = tail.match(/^\s*module\s+([\w.]*)$/);
  if (module) return query('module', module);
  const slot = tail.match(/^\s*redeclare\s+(\w*)$/);
  if (slot) return query('slot', slot);
  const replacement = tail.match(/^\s*redeclare\s+(\w+)\s*=\s*([\w.]*)$/);
  if (replacement) return query('replacement', replacement, { alias: replacement[1] });
  const port = tail.match(/(?:^|[^\w.])(?:(?:algorithm|components)\.)?([A-Za-z_]\w*)\.(\w*)$/);
  if (!port) return null;
  const alias = port[1];
  const declarations = new RegExp(String.raw`(?:^|(?<=[;{}]))\s*module\s+(${qualified})(?:\s*<[^;{}]+>)?\s+([A-Za-z_]\w*)\s*;`, 'g');
  const local = [...visibleCode(code).matchAll(declarations)].reverse().find(match => match[2] === alias);
  const binding = tail.trimStart() === port[0].trimStart() && !port[0].trimStart().startsWith('algorithm.');
  return query('port', port, { alias, localClass: local?.[1], side: binding ? 'inputs' : 'outputs' });
}

export function mtCompletionOptions(query, context) {
  const {kind, alias, side, localClass} = query;
  const slot = context.slots.find(row => row.name === alias);
  if (kind === 'slot') {
    return context.slots.map(row => ({label: row.name, detail: row.interface, type: 'property'}));
  }
  if (kind === 'replacement') {
    return (slot?.options || []).map(row => ({label: row.class, info: row.summary || undefined, type: 'class'}));
  }
  if (kind === 'port') {
    const name = localClass || context.aliases[alias]?.split('<')[0];
    const signature = localClass ? context.classes[name] : slot || context.classes[name];
    const ports = alias === 'inputs' || alias === 'configuration' ? context[alias] : signature?.[side];
    return (ports || []).map(row => ({label: row.name, detail: row.type, type: 'property'}));
  }
  return Object.entries(context.classes).filter(([, row]) => !row.current && (kind !== 'base' || row.extendable))
    .map(([label, row]) => ({label, info: row.summary || undefined, detail: row.generic ? 'generic' : undefined, type: 'class'}));
}

export function mtCompletionSource(load) {
  return async context => {
    if (context.state.readOnly) return null;
    const query = mtCompletionContext(context.state.doc.toString(), context.pos);
    if (!query) return null;
    const index = await load();
    if (!index || context.aborted) return null;
    const options = mtCompletionOptions(query, index);
    const validFor = query.kind === 'slot' || query.kind === 'port' ? /^\w*$/ : /^[\w.]*$/;
    return options.length ? {from: query.from, to: query.to, options, validFor} : null;
  };
}
