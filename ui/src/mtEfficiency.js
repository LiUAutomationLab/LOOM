
// Efficiency in the Code view, as VS Code shows it for other languages: code that nothing reads is faded (with a quick
// fix that removes it), a call that repeats another one exactly is pointed out, and the build time of each module comes
// from the evaluator (module_timings) so the slow lines stand out.

import { sectionId } from './mtWords.js';

// The statement around `offset` in masked text: from the start of the statement to its `;` (or the `}` closing a
// `module X name { ... }` block). [from, to]
export function statementAt(masked, offset) {
  let from = offset;
  while (from > 0 && !';{}'.includes(masked[from - 1])) from--;
  while (/\s/.test(masked[from] || '')) from++;
  let to = offset, depth = 0;
  for (; to < masked.length; to++) {
    const char = masked[to];
    if (char === '{') depth++;
    else if (char === '}') { if (depth === 0) break; if (--depth === 0) { to++; break; } }
    else if (char === ';' && depth === 0) { to++; break; }
  }
  return [from, to];
}

// The changes that delete statements: each span widened to its whole line when nothing else is on it.
export function removalChanges(text, spans) {
  const changes = [];
  for (const [start, end] of [...spans].sort((a, b) => a[0] - b[0])) {
    let from = start, to = end;
    const lineStart = text.lastIndexOf('\n', from - 1) + 1, lineEnd = text.indexOf('\n', to) < 0 ? text.length : text.indexOf('\n', to);
    if (!text.slice(lineStart, from).trim() && !text.slice(to, lineEnd).trim()) { from = lineStart; to = Math.min(text.length, lineEnd + 1); }
    else while (text[to] === ' ') to++;
    const last = changes[changes.length - 1];
    if (last && from <= last.to) last.to = Math.max(last.to, to); else changes.push({ from, to, insert: '' });
  }
  return changes;
}

// `name.input = ...` sets an input of `name`; any other use of `name` reads it.
const setsInput = (masked, end) => /^\s*\.\s*[A-Za-z_]\w*\s*(?:\[[^\]]*\])?\s*=(?!=)/.test(masked.slice(end, end + 80));

// Every use of a declared name in one pass, sorted by the declaration it means (the same rules as declarationAt in
// mtSymbols.js, without asking it once per use: that took half a second on a 1,200-line file).
// Map("kind:name" -> [[from, to], ...]); a declaration's own name is not a use.
export function usesByDeclaration(index) {
  const masked = index.masked, own = new Set(), uses = new Map();
  for (const symbol of index.symbols) own.add(symbol.from);
  const add = (key, from, to) => { if (!uses.has(key)) uses.set(key, []); uses.get(key).push([from, to]); };
  const kindOf = name => index.instances.has(name) ? 'instance' : index.lets.has(name) ? 'let' : index.parameters.has(name) ? 'parameter' : index.values.has(name) ? 'value' : null;
  for (const match of masked.matchAll(/(?<![\w.])[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*/g)) {
    const parts = match[0].split('.'), at = match.index;
    const second = at + parts[0].length + 1, head = index.instances.has(parts[0]) ? parts[0] : sectionId(parts[0]);
    if (parts[0] === 'inputs' && parts[1]) {
      if (index.values.has(parts[1])) add(`value:${parts[1]}`, second, second + parts[1].length);
      // where every parameter is an input the value IS its parameter: reading inputs.x reads parameter x (or every parameter showed as unused)
      if (index.values.get(parts[1])?.implied) add(`parameter:${parts[1]}`, second, second + parts[1].length);
      continue;
    }
    if (head === 'configuration' && parts[1]) { if (index.parameters.has(parts[1])) add(`parameter:${parts[1]}`, second, second + parts[1].length); continue; }
    if (head === 'algorithm' && parts[1]) {
      const kind = index.instances.has(parts[1]) ? 'instance' : index.lets.has(parts[1]) ? 'let' : null;
      if (kind) add(`${kind}:${parts[1]}`, second, second + parts[1].length);
      continue;
    }
    if (own.has(at)) continue;
    const kind = kindOf(parts[0]);
    if (kind) add(`${kind}:${parts[0]}`, at, at + parts[0].length);
  }
  return uses;
}

// Declarations nothing reads: [{ symbol, kind, statement: [from, to], also: [[from, to]] (statements that only set its
// inputs, removed with it) }]. Only what computes counts: modules and lets inside `steps`, and the parameters of a
// file that has one (a declaration file's parameters are facts about the part, not inputs). Outputs and `value`s are
// the class's interface (what a caller sets and reads), never unused; loop variables are left alone.
export function unusedDeclarations(index) {
  const found = [], masked = index.masked, all = usesByDeclaration(index), duplicates = new Set(index.duplicates || []);
  const at = index.sections.findIndex(section => section.id === 'algorithm');
  if (at < 0) return found;
  const algorithm = [index.sections[at].line, at + 1 < index.sections.length ? index.sections[at + 1].line : Infinity];
  for (const symbol of index.symbols) {
    if (!['let', 'instance', 'parameter'].includes(symbol.kind) || duplicates.has(symbol) || symbol.mateLine) continue;      // a mate line moves its part: it is never unused
    if (symbol.kind !== 'parameter' && (symbol.line < algorithm[0] || symbol.line >= algorithm[1])) continue;
    const uses = all.get(`${symbol.kind}:${symbol.name}`) || [];
    const reads = symbol.kind === 'instance' ? uses.filter(([, to]) => !setsInput(masked, to)) : uses;
    if (reads.length) continue;
    const statement = statementAt(masked, symbol.from);
    const also = symbol.kind === 'instance' ? uses.map(([from]) => statementAt(masked, from)).filter(([from]) => from < statement[0] || from >= statement[1]) : [];
    found.push({ symbol, kind: symbol.kind, statement, also });
  }
  return found;
}

// The inputs set on each module, as normalised text: Map(name -> Map(input -> expression)). Positions come from the
// masked text (no braces or semicolons inside strings), values from the real text ("above" is not "below").
function inputsOf(index, text) {
  // everything between the statement's `=` and its `;`, from the real text (a masked string is blank, so a regex group
  // would see "above" and "below" both as nothing)
  const value = match => {
    const end = match.index + match[0].length - 1, start = match.index + match[0].search(/[^=!<>]=(?!=)/) + 2;
    return text.slice(start, end).replace(/\s+/g, ' ').trim();
  };
  const masked = index.masked, inputs = new Map([...index.instances.keys()].map(name => [name, new Map()]));
  for (const match of masked.matchAll(/(?:^|[;{}\s])([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*((?:\[[^\]]*\])?)\s*=(?!=)\s*([^;]*);/g)) {
    inputs.get(match[1])?.set(match[2] + match[3], value(match));
  }
  for (const symbol of index.instances.values()) {
    let at = symbol.to;
    while (/\s/.test(masked[at] || '')) at++;
    if (masked[at] !== '{') continue;
    const [, end] = statementAt(masked, symbol.from);
    const block = /(?:^|[;{\s])([A-Za-z_]\w*)\s*((?:\[[^\]]*\])?)\s*=(?!=)\s*([^;]*);/g;
    block.lastIndex = at + 1;
    for (let match; (match = block.exec(masked)) && match.index < end;) inputs.get(symbol.name)?.set(match[1] + match[2], value(match));
  }
  return inputs;
}

// Calls that repeat an earlier one exactly (same class, same inputs, set the same way): [{ symbol, same }]. Only
// top-level calls count: inside a loop or a branch the same text can mean different values.
export function repeatedCalls(index, text) {
  const inputs = inputsOf(index, text), seen = new Map(), found = [];
  for (const symbol of [...index.instances.values()].sort((a, b) => a.from - b.from)) {
    if (symbol.scope !== undefined && symbol.scope !== -1 && index.masked.slice(0, symbol.scope).match(/\b(for|if|else)\b[^;{}]*$/)) continue;
    // points cost nothing and a second named point at the same place is usually a deliberate reference
    if (symbol.className.startsWith('Geometry.Points.')) continue;
    const set = inputs.get(symbol.name);
    if (!set?.size) continue;   // nothing set: a default call, often deliberate
    const key = symbol.className + '|' + [...set].sort(([a], [b]) => a.localeCompare(b)).map(([name, value]) => `${name}=${value}`).join(';');
    if (seen.has(key)) found.push({ symbol, same: seen.get(key) }); else seen.set(key, symbol);
  }
  return found;
}

// How each module's build time reads: Map(name -> { ms, share, slow }). Slow is a module that takes at least 10% of
// the build and 20 ms, or one of the three slowest at 50 ms or more.
export function moduleCosts(timings) {
  const rows = Object.entries(timings || {}).filter(([, ms]) => Number.isFinite(ms));
  const total = rows.reduce((sum, [, ms]) => sum + ms, 0), ranked = [...rows].sort((a, b) => b[1] - a[1]);
  const result = new Map();
  rows.forEach(([name, ms]) => {
    const share = total ? ms / total : 0, rank = ranked.findIndex(([other]) => other === name);
    result.set(name, { ms, share, slow: (share >= 0.1 && ms >= 20) || (rank < 3 && ms >= 50), total });
  });
  return result;
}

export const formatMs = ms => (ms >= 1000 ? `${(ms / 1000).toFixed(ms >= 10000 ? 0 : 1)} s` : ms >= 10 ? `${Math.round(ms)} ms` : `${ms.toFixed(1)} ms`);

const KIND_WORD = { let: 'let', instance: 'module', parameter: 'parameter', value: 'value' };

// Editor diagnostics for all of it. Unused code is a faded hint with a Remove fix; a repeated call is an info note.
export function efficiencyDiagnostics(text, index, timings = null) {
  const costs = moduleCosts(timings), found = [];
  for (const item of unusedDeclarations(index)) {
    const { symbol, statement, also } = item, cost = item.kind === 'instance' ? costs.get(symbol.name) : null;
    const message = `${KIND_WORD[item.kind]} ${symbol.name} is never read${item.kind === 'instance' ? ': it is built but nothing uses what it makes' : ''}${cost ? ` (costs ${formatMs(cost.ms)} per build)` : ''}.`;
    found.push({ from: statement[0], to: statement[1], severity: 'hint', markClass: 'cm-mt-unused', source: 'efficiency', message,
      actions: [{ name: also.length ? `Remove ${symbol.name} and its ${also.length} input line${also.length === 1 ? '' : 's'}` : `Remove ${symbol.name}`,
        apply(view) {
          const fresh = view.state.doc.toString();
          if (fresh !== text) return;   // the text moved on since: the next check offers it again
          view.dispatch({ changes: removalChanges(fresh, [statement, ...also]), userEvent: 'delete.unused' });
        } }] });
  }
  for (const { symbol, same } of repeatedCalls(index, text)) {
    const cost = costs.get(symbol.name);
    found.push({ from: symbol.from, to: symbol.to, severity: 'info', source: 'efficiency',
      message: `${symbol.name} repeats ${same.name}: same class, same inputs. Read ${same.name}'s outputs instead and save a build${cost ? ` (${formatMs(cost.ms)})` : ''}.` });
  }
  return found;
}
