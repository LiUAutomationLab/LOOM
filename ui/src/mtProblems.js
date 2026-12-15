import { findingText, isStage, unmatedNote } from './unmatedParts.js';
import { NEW_WORDS_FIX, oldWords, oldWordsText } from './mtOldWords.js';
import { diagnosticsFrom } from './diagnosticsFrom.js';
import { localDiagnostics } from './mtSymbols.js';
import { efficiencyDiagnostics } from './mtEfficiency.js';
import { moduleBuildStatus } from './mtBuildStatus.js';
import { friendlyWarning } from './workspaceMessages.js';
import { limitFix, offsetFlipFix } from './jointLimitFix.js';

// One list of everything that is wrong with the open model: the MT's own error, the checks the editor runs while you
// type (unknown names, missing inputs ...), what each module did when it built (failed, warning, not built), and the
// hints about unused code. The Problems panel, the status bar chip and the code's squiggles all read this list, so
// they never disagree. Pure: no DOM, no React.
//
//   { id, severity: 'error' | 'warning' | 'info' | 'hint', source: 'syntax' | 'check' | 'build' | 'efficiency',
//     message, line (1-based, 0 = none), from, to (offsets, or null), module (the feature it is about, or ''), fixes: [{ id, label, ... }] }

const RANK = { error: 0, warning: 1, info: 2, hint: 3 };

// Edit distance, for "did you mean ...".
export function distance(a, b) {
  a = a.toLowerCase(); b = b.toLowerCase();
  if (a === b) return 0;
  const row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    let previous = row[0]; row[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const keep = row[j];
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, previous + (a[i - 1] === b[j - 1] ? 0 : 1));
      previous = keep;
    }
  }
  return row[b.length];
}

// The candidates close enough to `word` to be what was meant, best first (at most `limit`).
export function closest(word, candidates, limit = 3) {
  const seen = new Set(), scored = [];
  for (const name of candidates) {
    if (!name || seen.has(name) || name === word) continue;
    seen.add(name);
    const d = distance(word, name), longest = Math.max(word.length, name.length), reach = longest <= 4 ? 1 : longest <= 8 ? 2 : 3;
    const near = d <= reach || name.toLowerCase().startsWith(word.toLowerCase()) && word.length >= 3 || word.toLowerCase().startsWith(name.toLowerCase()) && name.length >= 3;
    if (near) scored.push([d, name]);
  }
  return scored.sort((x, y) => x[0] - y[0] || x[1].length - y[1].length).slice(0, limit).map(row => row[1]);
}

const lineOfOffset = (index, offset) => {
  const starts = index.lineStarts;
  let low = 0, high = starts.length - 1;
  while (low < high) { const mid = (low + high + 1) >> 1; if (starts[mid] <= offset) low = mid; else high = mid - 1; }
  return low + 1;
};

// The module a place in the text is about: the one declared on its line, or the one whose input the line sets (`top.ax = 0 m;`).
function moduleAt(index, offset) {
  const line = lineOfOffset(index, offset) - 1;
  const declared = index.symbols.find(symbol => symbol.kind === 'instance' && symbol.line === line);
  if (declared) return declared.name;
  const owner = /^\s*([A-Za-z_]\w*)\s*\./.exec(index.masked.split('\n')[line] || '');
  return owner && index.instances.has(owner[1]) ? owner[1] : '';
}

// A value to put in a new input line: the class's own default, else a placeholder of the input's type.
function placeholder(input) {
  const given = input.default != null ? String(input.default).trim() : '';
  if (given) return given;
  const type = String(input.type || '');
  if (/length|distance|radius|width|height|thickness/i.test(type + input.name)) return '10 mm';
  if (/angle/i.test(type)) return '0 deg';
  if (/^Bool/i.test(type)) return 'false';
  if (/^(Int|Real|Number|Float)/i.test(type)) return '1';
  if (/^String/i.test(type)) return '""';
  return '0';
}

// The fixes for one problem: each is { id, label, edit?: { from, to, insert } | edits: [...], command?, ... }. An edit is a text change
// the caller applies to the source; a command is something else (suppress the feature, ask the helper) the panel runs itself.
export function fixesFor(problem, ctx) {
  const { index, classes, text } = ctx, found = [];
  const edit = (id, label, from, to, insert) => found.push({ id, label, edits: [{ from, to, insert }] });
  const names = kinds => kinds.flatMap(kind => [...(index[kind] || new Map()).keys()]);
  if (problem.kind === 'unknown-name') {
    const word = text.slice(problem.from, problem.to);
    const near = closest(word, [...names(['instances', 'lets', 'parameters', 'values', 'loops'])]);
    // a parameter or value is read as inputs.name; a module, let or loop variable by its bare name
    const written = name => (index.parameters.has(name) || index.values.has(name)) && !index.instances.has(name) && !index.lets.has(name) && !index.loops.has(name) ? `inputs.${name}` : name;
    for (const name of near) edit(`rename:${name}`, `Change to ${written(name)}`, problem.from, problem.to, written(name));
  } else if (problem.kind === 'unknown-class') {
    const word = text.slice(problem.from, problem.to), base = word.split('<')[0];
    const short = base.split('.').pop();
    const pool = [...(classes?.keys?.() || [])];
    const near = [...pool.filter(name => name.split('.').pop() === short), ...closest(base, pool)].filter((name, at, all) => all.indexOf(name) === at && name !== base).slice(0, 3);
    for (const name of near) edit(`class:${name}`, `Change to ${name}`, problem.from, problem.from + base.length, name);
  } else if (problem.kind === 'unknown-input') {
    const word = text.slice(problem.from, problem.to), owner = problem.owner && classes?.get(index.instances.get(problem.owner)?.className.split('<')[0]);
    const near = closest(word, (owner?.inputs || []).map(input => input.name));
    for (const name of near) edit(`input:${name}`, `Change to ${name}`, problem.from, problem.to, name);
  } else if (problem.kind === 'missing-input') {
    const symbol = index.instances.get(problem.instance), row = symbol && classes?.get(symbol.className.split('<')[0]);
    if (symbol && row) {
      const line = lineOfOffset(index, symbol.to), start = index.lineStarts[line - 1], end = text.indexOf('\n', start) < 0 ? text.length : text.indexOf('\n', start);
      const indent = (text.slice(start, end).match(/^\s*/) || [''])[0];
      const inputs = row.inputs.filter(input => problem.missing.includes(input.name));
      const lines = inputs.map(input => `${indent}${symbol.name}.${input.name} = ${placeholder(input)};`);
      if (lines.length) edit('add-inputs', `Add ${inputs.length === 1 ? `${symbol.name}.${inputs[0].name}` : `the ${inputs.length} missing inputs`}`, end, end, '\n' + lines.join('\n'));
    }
  } else if (problem.kind === 'duplicate') {
    const symbol = index.symbols.find(item => item.kind === 'instance' && item.from === problem.from);
    if (symbol) {
      const taken = new Set(names(['instances', 'lets', 'parameters', 'values', 'outputs']));
      let n = 2; while (taken.has(`${symbol.name}_${n}`)) n++;   // box_2: the number apart
      edit('rename-duplicate', `Rename this one to ${symbol.name}_${n}`, symbol.from, symbol.to, `${symbol.name}_${n}`);
    }
  } else if (problem.kind === 'unused' && problem.actions) {
    found.push({ id: 'remove-unused', label: problem.actions[0].name, apply: problem.actions[0].apply });
  }
  else if (problem.kind === 'not mated') found.push(unmatedNote(ctx.findings || []).fix);
  else if (problem.kind === 'old-words') found.push(NEW_WORDS_FIX);
  // the evaluator's own suggestion: "no declared field or input named 'tableLenth'. Did you mean 'tableLength'?"
  const mean = problem.source === 'build' && problem.line ? /named '([^']+)'[\s\S]*?Did you mean '([^']+)'/.exec(problem.message) : null;
  if (mean) {
    const start = index.lineStarts[problem.line - 1], stop = text.indexOf('\n', start) < 0 ? text.length : text.indexOf('\n', start);
    const at = new RegExp(`(?<![\\w])${mean[1].replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\w])`).exec(text.slice(start, stop));
    if (at) edit(`mean:${mean[2]}`, `Change ${mean[1]} to ${mean[2]}`, start + at.index, start + at.index + mean[1].length, mean[2]);
  }
  // A sheet feature added after the flat pattern (SM-006 live check, 2026-12-09): the warning names the module to unfold; one click points
  // the flat's sheet at it, the edit SolidWorks makes by keeping the flat pattern last
  // (the Problems list shows the message without its `flat: ` prefix, the module apart: either gives the flat's name)
  const flatAt = /^(?:(\w+): )?[\s\S]*after the flat pattern[\s\S]*\(set its sheet to (\w+)\.solid\)/.exec(problem.message || '');
  const flat = flatAt && (flatAt[1] || problem.module) ? [flatAt[0], flatAt[1] || problem.module, flatAt[2]] : null;
  if (flat) {
    const line = new RegExp(`(^|[^\\w.])(${flat[1]}\\.sheet[ \t]*=[ \t]*)([^;\n]+)`).exec(text);   // also after the module on its line: `module ... flat; flat.sheet = tray.solid;`
    if (line) { const from = line.index + line[1].length + line[2].length; edit('flat-to-end', `Unfold ${flat[2]} too (${flat[1]}.sheet = ${flat[2]}.solid)`, from, from + line[3].length, `${flat[2]}.solid`); }
  }
  // a sketch typed as text, or by an agent, uses a linked edge by its number only: the server writes what each was beside it (audit SK-078)
  if (/is known only by its number, and the solid can number its edges/.test(problem.message || '')) found.push({ id: 'keep-edges', label: 'Keep edges by place', command: 'sketch.keep_edges', params: {} });
  const flip = problem.module && offsetFlipFix(problem.message, problem.module, text);
  if (flip) found.push(flip);
  if (problem.module && problem.source === 'build' && problem.severity === 'error') {
    const stop = limitFix(problem.message, problem.module, text);   // a joint value typed past its stop: set it at the stop (Audit AS-018)
    if (stop) found.push(stop);
    found.push({ id: 'suppress', label: `Suppress ${problem.module} (build the rest without it)`, command: 'module.suppress', params: { name: problem.module } });
    found.push({ id: 'rollback', label: `Roll the model back to before ${problem.module}`, rollBefore: problem.module });
  }
  if (problem.severity === 'error' || (problem.source === 'build' && problem.severity === 'warning')) found.push({ id: 'ask-helper', label: 'Ask the helper to explain this', ask: problem.message });
  return found;
}

// Classify what localDiagnostics said, from its message (it has no kind of its own), so a fix can be offered.
function kindOfCheck(item) {
  const message = item.message || '';
  if (/is not declared in this file/.test(message)) return { kind: 'unknown-name' };
  if (/^Unknown module class/.test(message)) return { kind: 'unknown-class' };
  if (/is already declared in this file/.test(message)) return { kind: 'duplicate' };
  if (/^Required inputs? not set on/.test(message)) return { kind: 'missing-input', instance: item.instance, missing: item.missing };
  if (/ has no input /.test(message)) return { kind: 'unknown-input' };
  return { kind: '' };
}

// Everything wrong with the model, ranked errors first then by place in the text.
//   text, classes (Map class -> catalog row), validationError (the MT's own message), evaluation ({ module_states?, warnings, wireframe, module_timings }),
//   modules (the file's modules), sourcePath, hints (include the unused-code hints)
export function collectProblems({ text = '', index, classes = new Map(), validationError = '', evaluation = null, modules = [], sourcePath = '', hints = false, diagnosticsOverride = null, warnings = [], assemblyFindings = [] } = {}) {
  const list = [];
  const push = problem => list.push({ line: 0, from: null, to: null, module: '', fixes: [], ...problem });
  for (const item of diagnosticsFrom(validationError)) push({ severity: 'error', source: 'syntax', message: item.message, line: item.line, column: item.column });
  const old = oldWords(index);
  if (old) push({ severity: 'warning', source: 'words', kind: 'old-words', message: oldWordsText(old), from: old.from, to: old.to, line: lineOfOffset(index, old.from) });
  const checks = diagnosticsOverride || localDiagnostics(text, index, classes);
  for (const item of checks) {
    const kind = kindOfCheck(item);
    let owner = '';
    if (kind.kind === 'unknown-input') {   // the owner is the module whose input line this is: `top.w = ...`
      const line = index.masked.split('\n')[lineOfOffset(index, item.from) - 1] || '', hit = /^\s*([A-Za-z_]\w*)\s*\./.exec(line);
      if (hit) owner = hit[1];
    }
    push({ severity: item.severity === 'warning' ? 'warning' : 'error', source: 'check', message: item.message, from: item.from, to: item.to, line: lineOfOffset(index, item.from), module: moduleAt(index, item.from), ...kind, ...(owner ? { owner } : {}) });
  }
  if (evaluation && modules.length) {
    const status = moduleBuildStatus({ modules, evaluation, sourcePath, source: text });
    for (const [name, state] of status) {
      if (state.state === 'failed' || state.state === 'warning' || state.state === 'blocked') {
        const symbol = index.instances.get(name);
        push({ severity: state.state === 'failed' ? 'error' : state.state === 'warning' ? 'warning' : 'info', source: 'build', message: state.state === 'blocked' ? state.text : state.title.replace(/^\S+ (failed|built with a warning|was not built): ?/, '').replace(/^failed: /, '') || state.text,
          from: symbol ? symbol.from : null, to: symbol ? symbol.to : null, line: symbol ? lineOfOffset(index, symbol.from) : 0, module: name, state: state.state });
      }
    }
  }
  // the server's assembly check (studio/assembly_mates.py findings): each says what to change; it goes to the module it names (audit AS-004)
  const open = unmatedNote(assemblyFindings || []);      // parts not mated yet: one quiet line, not a warning for each (GAP-053)
  if (open) push({ severity: 'info', source: 'assembly', kind: 'not mated', message: open.names.length ? `${open.text}: ${open.names.join(', ')}` : open.text });
  for (const finding of assemblyFindings || []) {
    if (!finding?.detail || isStage(finding)) continue;
    const name = finding.item && finding.item !== 'assembly' ? finding.item : '', symbol = name ? index.instances.get(name) : null;
    // the build may have told it already: "mate_2: no longer holds ..." and "mate_2 no longer holds ..." are one fault, one row
    const bare = message => String(message || '').replace(new RegExp(`^${name}\\W+`), '').trim();
    if (symbol && list.some(row => row.module === name && bare(row.message) === bare(finding.detail))) continue;
    push({ severity: 'warning', source: 'assembly', kind: finding.kind, message: findingText(finding), module: symbol ? name : '', from: symbol ? symbol.from : null, to: symbol ? symbol.to : null, line: symbol ? lineOfOffset(index, symbol.from) : 0 });
  }
  if (hints) for (const item of efficiencyDiagnostics(text, index, evaluation?.module_timings)) {
    push({ severity: item.severity === 'info' ? 'info' : 'hint', source: 'efficiency', message: item.message, from: item.from, to: item.to, line: lineOfOffset(index, item.from), module: moduleAt(index, item.from), kind: item.actions ? 'unused' : 'repeat', actions: item.actions });
  }
  // the messages the workspace shows over the 3D view (its warnings list) that no row above says yet: a failure with its line, or a plain note
  const FAILED = /^(Unresolved inputs?|Build error|Build stopped|Sketch error|Not built because)\b/;
  const bare = value => String(value).replace(/\b[\w .\-/]+\.mt:\d+:\s*/g, '').replace(/^[A-Za-z ]+:\s*/, '').trim().toLowerCase();
  for (const raw of warnings) {
    if (typeof raw !== 'string' || !raw.trim()) continue;
    const message = raw.trim(), core = bare(message);
    if (!core || list.some(item => bare(item.message) === core || item.message.toLowerCase().includes(core) || core.includes(bare(item.message)) && bare(item.message).length > 12)) continue;
    const at = /\.mt:(\d+):/.exec(message), line = at ? Number(at[1]) : 0, offset = line && index.lineStarts[line - 1] != null ? index.lineStarts[line - 1] : null;
    const module = offset != null ? moduleAt(index, offset) : (/^(\w+):\s/.exec(message)?.[1] && index.instances.has(/^(\w+):\s/.exec(message)[1]) ? /^(\w+):\s/.exec(message)[1] : '');
    // a class opened on its own has no inputs yet: that is how it is meant to be, so it is a note, worded as the banner words it
    const reusable = message.includes('unresolved value input');
    push({ severity: reusable ? 'info' : FAILED.test(message) ? 'error' : 'warning', source: 'build', message: reusable ? friendlyWarning(message) : message.replace(/\b[\w .\-/]+\.mt:\d+:\s*/g, ''), line, from: offset != null ? offset + (text.slice(offset).match(/^\s*/)?.[0].length || 0) : null, to: null, module });
  }
  // the MT's own message about a name it could not find (no line) is the same problem as the check that marks it in the code
  const tokens = list.filter(item => item.source === 'check' && (item.kind === 'unknown-class' || item.kind === 'unknown-name') && item.from != null).map(item => text.slice(item.from, item.to).trim()).filter(Boolean);
  for (let at = list.length - 1; at >= 0; at--) if (list[at].source === 'syntax' && !list[at].line && tokens.some(token => list[at].message.includes(token))) list.splice(at, 1);
  // the same message in the same place is one problem (a build failure can also be a check)
  const seen = new Set(), unique = list.filter(item => { const key = `${item.severity}|${item.message}|${item.from}|${item.line}`; if (seen.has(key)) return false; seen.add(key); return true; });
  unique.sort((a, b) => RANK[a.severity] - RANK[b.severity] || (a.line || 1e9) - (b.line || 1e9));
  unique.forEach((item, at) => { item.id = `${item.source}:${item.severity}:${at}`; });
  for (const item of unique) item.fixes = fixesFor(item, { index, classes, text, findings: assemblyFindings || [] });
  return unique;
}

export function countProblems(list) {
  return { errors: list.filter(item => item.severity === 'error').length, warnings: list.filter(item => item.severity === 'warning').length, infos: list.filter(item => item.severity === 'info' || item.severity === 'hint').length };
}

// Apply an edit fix to a text: edits are applied from the end so earlier offsets stay right.
export function applyEdits(text, edits) {
  let out = text;
  for (const edit of [...edits].sort((a, b) => b.from - a.from)) out = out.slice(0, edit.from) + edit.insert + out.slice(edit.to);
  return out;
}
