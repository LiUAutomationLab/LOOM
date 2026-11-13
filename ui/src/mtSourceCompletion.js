import {snippet} from '@codemirror/autocomplete';

const qualified = String.raw`[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)*`;
const nonCode = /\/\*[\s\S]*?(?:\*\/|$)|\/\/[^\n]*|"(?:\\[\s\S]|[^"\\])*(?:"|$)/g;
const parameterDeclarations = /\bparameter\s+(\w+(?:\s*<[^;{}]+>)?)\s+(\w+)\s+(?:default|domain|required|optional)\b/g;
const moduleDeclarations = new RegExp(String.raw`(?:^|(?<=[;{}]))\s*module\s+(${qualified})(?:\s*<[^;{}]+>)?\s+([A-Za-z_]\w*)\s*;`, 'g');
const replacementDeclarations = new RegExp(String.raw`(?:^|(?<=[;{}]))\s*replaceable\s+module\s+(${qualified})(?:\s+([A-Za-z_]\w*))?(?:\s+default\s+(${qualified}))?\s*;`, 'g');

function blockContents(code, name) {
  const opening = new RegExp(`\\b${name}\\s*\\{`).exec(code);
  if (!opening) return '';
  const start = opening.index + opening[0].length;
  let depth = 1;
  for (const match of code.slice(start).matchAll(/[{}]/g)) {
    depth += match[0] === '{' ? 1 : -1;
    if (depth === 0) return code.slice(start, start + match.index);
  }
  return code.slice(start);
}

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
  const implementation = tail.match(/^\s*implements\s+([\w.]*)(?:[ \t]+)?$/);
  if (implementation && /\bmethodSignature\s*\{(?:[^{}]|\{\})*$/.test(visibleCode(code))) {
    const result = query('interface', implementation);
    const trailingSpace = tail.length - tail.trimEnd().length;
    if (implementation[1]) {
      result.from -= trailingSpace;
      if (trailingSpace) result.to = position;
    }
    const fullCode = text.replace(nonCode, value => value.replace(/[^\n]/g, ' '));
    const configuration = blockContents(fullCode, 'configuration');
    const algorithm = blockContents(fullCode, 'algorithm');
    const modules = Object.fromEntries([...visibleCode(algorithm).matchAll(moduleDeclarations)]
      .map(match => [match[2], match[1]]));
    const locals = Object.fromEntries([...visibleCode(algorithm).matchAll(/\blet\s+(\w+(?:\s*<[^;{}]+>)?)\s+(\w+)\s*=/g)]
      .map(match => [match[2], match[1].replace(/\s/g, '')]));
    return {
      ...result,
      hasBlock: /^\s*\{/.test(fullCode.slice(result.to)),
      native: /^\s*operation\s+\w+\s*;/.test(algorithm || blockContents(fullCode, 'primitive')),
      parameters: Object.fromEntries([...configuration.matchAll(parameterDeclarations)]
        .map(match => [match[2], match[1].replace(/\s/g, '')])),
      modules, locals,
    };
  }
  const module = tail.match(/^\s*module\s+([\w.]*)$/);
  if (module) return query('module', module);
  const replaceable = tail.match(/^\s*replaceable\s+module\s+([\w.]*)$/);
  if (replaceable) return query('replaceable', replaceable);
  const slot = tail.match(/^\s*redeclare\s+(\w*)$/);
  if (slot) return query('slot', slot);
  const replacement = tail.match(/^\s*redeclare\s+(\w+)\s*=\s*([\w.]*)$/);
  if (replacement) return query('replacement', replacement, { alias: replacement[1] });
  const port = tail.match(/(?:^|[^\w.])(?:(?:algorithm|components)\.)?([A-Za-z_]\w*)\.(\w*)$/);
  if (!port) return null;
  const alias = port[1];
  const visible = visibleCode(code);
  const local = [...visible.matchAll(moduleDeclarations)].reverse().find(match => match[2] === alias);
  const replacementDeclaration = [...visible.matchAll(replacementDeclarations)].reverse()
    .find(match => (match[2] || match[1].split('.').at(-1)) === alias);
  const replaceableLocal = replacementDeclaration && (!local || replacementDeclaration.index > local.index)
    ? { className: replacementDeclaration[3] || replacementDeclaration[1],
        interfaceName: replacementDeclaration[3] ? replacementDeclaration[1] : null } : null;
  const binding = tail.trimStart() === port[0].trimStart() && !port[0].trimStart().startsWith('algorithm.');
  return query('port', port, { alias, localClass: local?.[1], replaceableLocal, side: binding ? 'inputs' : 'outputs' });
}

function interfaceOption(label, contract, query, context) {
  const portDetails = contract.fields.map(field => `${field.direction} ${field.type} ${field.id}`).join('\n');
  const option = {label, detail: 'Method interface', info: portDetails, type: 'interface'};
  if (query.hasBlock) return option;
  const rows = [...contract.fields].sort((a, b) => a.direction.localeCompare(b.direction));
  let placeholder = 0;
  const lines = rows.map(({id, type, direction}) => {
    const previous = context.signature_sources?.[id];
    const moduleOutput = context.classes[query.modules[id]]?.outputs?.filter(port => port.type === type) || [];
    const matchingPort = moduleOutput.find(port => port.name === id) || (moduleOutput.length === 1 ? moduleOutput[0] : null);
    let target;
    if (direction === 'input') {
      const previousParameter = previous?.source?.match(/^configuration\.(\w+)$/)?.[1];
      if (query.parameters[previousParameter] === type) target = previous.source;
      else if (query.parameters[id] === type) target = 'configuration.' + id;
      if (!target) return `\t${id};`;
    } else {
      if (query.native) return `\t${id};`;
      const previousOutput = previous?.type === type && /^algorithm\.[\w.]+$/.test(previous.source) ? previous.source : null;
      const [, alias, port] = previousOutput?.split('.') || [];
      const previousType = port ? context.classes[query.modules[alias]]?.outputs?.find(row => row.name === port)?.type : query.locals[alias];
      target = (previousType === type ? previousOutput : null)
        || (query.locals[id] === type ? 'algorithm.' + id : null)
        || (matchingPort ? `algorithm.${id}.${matchingPort.name}` : null)
        || '${' + (++placeholder) + ':algorithm.unconnected_' + id + '}';
    }
    return `\t${id} source ${target};`;
  });
  return {...option, apply: snippet([label + ' {', ...lines, '}${0}'].join('\n'))};
}

export function mtCompletionOptions(query, context) {
  const {kind, alias, side, localClass, replaceableLocal} = query;
  if (kind === 'interface') {
    return Object.entries(context.interfaces || {}).map(([label, contract]) => interfaceOption(label, contract, query, context));
  }
  const slot = context.slots.find(row => row.name === alias);
  if (kind === 'slot') {
    return context.slots.map(row => ({label: row.name, detail: row.interface, type: 'property'}));
  }
  if (kind === 'replacement') {
    return (slot?.options || []).map(row => ({label: row.class, info: row.summary || undefined, type: 'class'}));
  }
  if (kind === 'port') {
    const name = localClass || context.aliases[alias]?.split('<')[0];
    const implemented = context.classes[replaceableLocal?.className]?.interfaces;
    const interfaceName = replaceableLocal?.interfaceName || (implemented?.length === 1 ? implemented[0] : null);
    const interfacePorts = context.interfaces?.[interfaceName]?.fields
      .filter(field => field.direction + 's' === side).map(field => ({name: field.id, type: field.type}));
    const signature = localClass ? context.classes[name] : slot || context.classes[name];
    const ports = alias === 'inputs' || alias === 'configuration' ? context[alias]
      : replaceableLocal ? (slot?.interface === interfaceName ? slot[side] : interfacePorts) : signature?.[side];
    return (ports || []).map(row => ({label: row.name, detail: row.type, type: 'property'}));
  }
  return Object.entries(context.classes).filter(([, row]) => !row.current && (kind !== 'base' || row.extendable)
    && (kind !== 'replaceable' || row.interfaces?.length === 1))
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
