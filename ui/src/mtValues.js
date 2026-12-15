import { StateEffect } from '@codemirror/state';
import { Decoration, ViewPlugin, WidgetType } from '@codemirror/view';
import { importedClasses } from './mtSymbols.js';
import { everyParameterIsAnInput, sectionId } from './mtWords.js';

// Value hints: the number a `let` works out to, shown faintly after its line (`= 0.274 m`), like VS Code's inlay hints.
// It follows MT's own arithmetic (mt_compute.py): Length and Angle carry units, + and - need the same unit, * needs one
// side without a unit, / gives a plain number for like units, sin and cos take an Angle. Anything else (a call to a
// module, a list, a loop) gives no hint rather than a guess. Values come from the defaults written in the file.

import { ANGLE_UNITS as ANGLE, LENGTH_UNITS as LENGTH, UNIT_WORDS, unitOf } from './mtLexicon.js';
const DIMENSION = { Length: 'length', Area: 'area', Volume: 'volume', Angle: 'angle', Real: 'scalar', Integer: 'scalar', Number: 'scalar' };
// powers of length, as mt_compute.py keeps them: length x length is an area, area x length a volume
const POWER = { scalar: 0, length: 1, area: 2, volume: 3 }, OF_POWER = ['scalar', 'length', 'area', 'volume'];
const fail = () => { throw new Error('no hint'); };

const NUMBER_OR_WORD = new RegExp(String.raw`\s*(?:((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)(?:\s*(${UNIT_WORDS.join('|')})(?![\w.]))?|([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)|([<>=!]=|[-+*/(),<>%])|"([^"]*)")`, 'y');
const WORD_OPS = ['if', 'then', 'else', 'and', 'or', 'not', 'true', 'false'];
// How tightly each binds, as the MT parser has it (mt_descriptor.py expression): `if a + b > c and d then e else f`.
const PRECEDENCE = { or: 1, and: 2, '==': 5, '!=': 5, '<': 5, '<=': 5, '>': 5, '>=': 5, '+': 10, '-': 10, '*': 20, '/': 20, '%': 20 };
const truth = value => ({ value, dimension: 'truth' });      // a yes or no, and a text: what an `if` asks, never a size
const isTrue = quantity => (quantity.dimension === 'truth' ? quantity.value : fail());
function compare(op, a, b) {      // two sizes closer than a rounding error are equal (mt_math.compare)
  if (a.dimension !== b.dimension) fail();
  if (a.dimension === 'truth' || a.dimension === 'text') return op === '==' ? a.value === b.value : op === '!=' ? a.value !== b.value : fail();
  const same = Math.abs(a.value - b.value) <= Math.max({ area: 1e-15, volume: 1e-18 }[a.dimension] || 1e-12, 1e-9 * Math.max(Math.abs(a.value), Math.abs(b.value)));
  return { '==': same, '!=': !same, '<': a.value < b.value && !same, '<=': a.value < b.value || same, '>': a.value > b.value && !same, '>=': a.value > b.value || same }[op];
}
function tokenize(text) {
  const out = [], pattern = NUMBER_OR_WORD;
  let at = 0;
  while (at < text.length) {
    if (!text.slice(at).trim()) break;
    pattern.lastIndex = at;
    const match = pattern.exec(text);
    if (!match) fail();
    at = pattern.lastIndex;
    if (match[1] !== undefined) out.push({ number: Number(match[1]), unit: match[2] && unitOf(match[2]) });
    else if (match[3]) out.push(WORD_OPS.includes(match[3]) ? { op: match[3] } : { name: match[3] });
    else if (match[4]) out.push({ op: match[4] });
    else out.push({ text: match[5] });
  }
  return out;
}

// The maths functions, the same table as mtstudio/language/mt_math.py: unit-aware, so a mistake gives no hint (the server says why).
const ANGLE_IN = ['sin', 'cos', 'tan'], ANGLE_OUT = ['asin', 'acos', 'atan'], NUMBER = ['sinh', 'cosh', 'tanh', 'asinh', 'acosh', 'atanh', 'exp', 'ln', 'log', 'log10', 'sqrt'];
const WHOLE = ['floor', 'ceil', 'round', 'trunc'], LIKE = ['min', 'max', 'hypot'];
const out = (value, dimension) => ({ value, dimension });
function callFunction(name, args) {
  const dims = args.map(arg => arg.dimension), v = args.map(arg => arg.value), n = args.length;
  if (ANGLE_IN.includes(name) && n === 1 && dims[0] === 'angle') return out(Math[name](v[0]), 'scalar');
  if (ANGLE_OUT.includes(name) && n === 1 && dims[0] === 'scalar') return out(Math[name](v[0]), 'angle');
  if (name === 'sqrt' && n === 1 && dims[0] === 'area') return out(Math.sqrt(v[0]), 'length');
  if (NUMBER.includes(name) && n === 1 && dims[0] === 'scalar') return out({ ln: Math.log, log: Math.log10 }[name]?.(v[0]) ?? Math[name](v[0]), 'scalar');
  if (name === 'sign' && n === 1) return out(Math.sign(v[0]), 'scalar');
  if (name === 'abs' && n === 1) return out(Math.abs(v[0]), dims[0]);
  if (WHOLE.includes(name) && n === 1 && dims[0] === 'scalar') {      // a length is refused: it would round in metres. 0.3 / 0.1 is 2.9999999999999996: it counts as 3
    const nearest = Math.floor(v[0] + 0.5);
    return out(name === 'round' || Math.abs(v[0] - nearest) <= 1e-9 * Math.max(1, Math.abs(v[0])) ? nearest : Math[name](v[0]), 'scalar');
  }
  if (LIKE.includes(name) && n >= 2 && dims.every(d => d === dims[0])) return out(name === 'hypot' ? Math.hypot(...v) : Math[name](...v), dims[0]);
  if (name === 'atan2' && n === 2 && dims[0] === dims[1]) return out(Math.atan2(v[0], v[1]), 'angle');
  if (name === 'mod' && n === 2 && dims[0] === dims[1] && v[1] !== 0) return out(((v[0] % v[1]) + v[1]) % v[1], dims[0]);
  if (name === 'pow' && n === 2 && dims[0] === 'scalar' && dims[1] === 'scalar') return out(Math.pow(v[0], v[1]), 'scalar');
  // degrees(an Angle) is its number of degrees, radians(an Angle) its number of radians; a plain number is read in the other unit (degrees(pi) = 180)
  if (name === 'degrees' && n === 1 && (dims[0] === 'angle' || dims[0] === 'scalar')) return out(v[0] * 180 / Math.PI, 'scalar');
  if (name === 'radians' && n === 1 && (dims[0] === 'angle' || dims[0] === 'scalar')) return out(dims[0] === 'angle' ? v[0] : v[0] * Math.PI / 180, 'scalar');
  return fail();
}

// Evaluate an MT arithmetic expression to { value (SI), dimension } or throw. `lookup(name)` gives a known quantity.
export function evaluateExpression(text, lookup) {
  const tokens = tokenize(text);
  let at = 0, idle = 0;
  const beside = (skipped, read) => { if (skipped) idle++; const got = read(); if (skipped) idle--; return got; };
  const peek = () => tokens[at], take = op => (tokens[at]?.op === op ? (at++, true) : false);
  const combine = (a, op, b) => {
    if (op in PRECEDENCE && PRECEDENCE[op] === 5) return truth(compare(op, a, b));
    if (op === '%') { if (a.dimension !== 'scalar' || b.dimension !== 'scalar' || !Number.isInteger(a.value) || !Number.isInteger(b.value) || b.value <= 0) fail(); return { value: ((a.value % b.value) + b.value) % b.value, dimension: 'scalar' }; }
    if (a.dimension === 'truth' || b.dimension === 'truth' || a.dimension === 'text' || b.dimension === 'text') fail();
    if (op === '+' || op === '-') { if (a.dimension !== b.dimension) fail(); return { value: op === '+' ? a.value + b.value : a.value - b.value, dimension: a.dimension }; }
    const pa = POWER[a.dimension], pb = POWER[b.dimension];
    if (op === '*') {
      if (a.dimension === 'scalar' || b.dimension === 'scalar') return { value: a.value * b.value, dimension: a.dimension === 'scalar' ? b.dimension : a.dimension };
      if (pa === undefined || pb === undefined || pa + pb > 3) fail();
      return { value: a.value * b.value, dimension: OF_POWER[pa + pb] };
    }
    if (b.value === 0) return idle ? { value: 0, dimension: combine(a, '/', { ...b, value: 1 }).dimension } : fail();
    if (b.dimension === 'scalar') return { value: a.value / b.value, dimension: a.dimension };
    if (a.dimension === b.dimension) return { value: a.value / b.value, dimension: 'scalar' };
    if (pa === undefined || pb === undefined || pa < pb) fail();
    return { value: a.value / b.value, dimension: OF_POWER[pa - pb] };
  };
  const primary = () => {
    const token = tokens[at++];
    if (!token) fail();
    if (token.number !== undefined) {
      if (token.unit in LENGTH) return { value: token.number * LENGTH[token.unit], dimension: 'length' };
      if (token.unit in ANGLE) return { value: token.number * ANGLE[token.unit], dimension: 'angle' };
      return { value: token.number, dimension: 'scalar' };
    }
    if (token.text !== undefined) return { value: token.text, dimension: 'text' };
    if (token.op === 'true' || token.op === 'false') return truth(token.op === 'true');
    if (token.op === 'not') return truth(!isTrue(whole(3)));
    if (token.op === 'if') {      // both sides are read, so a mistake in the one not taken shows too; its numbers are not worked out (10 / n where n is 0)
      const asked = isTrue(whole()); if (!take('then')) fail();
      const yes = beside(!asked, whole); if (!take('else')) fail();
      const no = beside(asked, whole);
      return yes.dimension === no.dimension ? (asked ? yes : no) : fail();
    }
    if (token.op === '(') { const inner = whole(); if (!take(')')) fail(); return inner; }
    if (token.op === '-') { const inner = primary(); return inner.dimension === 'truth' || inner.dimension === 'text' ? fail() : { value: -inner.value, dimension: inner.dimension }; }
    if (token.name) {
      if (take('(')) {
        const args = [];
        if (!take(')')) { do args.push(whole()); while (take(',')); if (!take(')')) fail(); }
        return callFunction(token.name, args);
      }
      return lookup(token.name) || fail();
    }
    return fail();
  };
  const whole = (least = 0) => {
    let left = primary();
    while (peek() && PRECEDENCE[peek().op] >= Math.max(least, 1)) {
      const op = tokens[at++].op, known = (op === 'and' || op === 'or') && isTrue(left) === (op === 'or'), right = beside(known, () => whole(PRECEDENCE[op] + 1));
      left = op === 'and' ? truth(isTrue(left) && isTrue(right)) : op === 'or' ? truth(isTrue(left) || isTrue(right)) : combine(left, op, right);
    }
    return left;
  };
  const result = whole();
  if (at !== tokens.length || (typeof result.value === 'number' && !Number.isFinite(result.value))) fail();
  return result;
}

const round = number => String(Number(number.toPrecision(5)));
export function formatQuantity({ value, dimension }, lengthUnit = 'm') {
  if (dimension === 'length') return `${round(value / LENGTH[lengthUnit])} ${lengthUnit}`;
  if (dimension === 'angle') return `${round(value / ANGLE.deg)} deg`;
  if (dimension === 'area') return `${round(value / LENGTH[lengthUnit] ** 2)} ${lengthUnit}²`;
  if (dimension === 'volume') return `${round(value / LENGTH[lengthUnit] ** 3)} ${lengthUnit}³`;
  return typeof value === 'number' ? round(value) : String(value);
}

// The value of every top-level `let` in `steps` that can be worked out: [{ name, at (offset after its `;`), text }].
// `index` is indexSource's result.
export function letValues(index) {
  const masked = index.masked, algorithm = index.sections.find(section => section.id === 'algorithm');
  if (!algorithm) return [];
  const body = masked.indexOf('{', algorithm.to);
  const literal = (text, type) => { try { const q = evaluateExpression(text, () => null); return DIMENSION[type] === q.dimension ? q : null; } catch { return null; } };
  const parameters = new Map(), inputs = new Map();
  for (const match of masked.matchAll(/\bparameter\s+(\w+)\s+([A-Za-z_]\w*)\b[^;]*?\bdefault\s+([^;]+);/g)) {
    const q = literal(match[3], match[1]);
    if (q) parameters.set(match[2], q);
  }
  if (everyParameterIsAnInput(masked)) {
    for (const [name, value] of parameters) inputs.set(name, value);
  }
  for (const match of masked.matchAll(/\bvalue\s+\w+\s+([A-Za-z_]\w*)\s+source\s+(?:parameters|configuration)\.([A-Za-z_]\w*)/g)) {
    if (parameters.has(match[2])) inputs.set(match[1], parameters.get(match[2]));
  }
  // the length unit the file writes most, so hints read like the source
  const units = {};
  for (const match of masked.matchAll(/\d\s*(mm|cm|m|ft|in)(?![\w.])/g)) units[match[1]] = (units[match[1]] || 0) + 1;
  const lengthUnit = Object.entries(units).sort((a, b) => b[1] - a[1])[0]?.[0] || 'm';
  const lets = new Map(), out = [];
  const lookup = name => {
    const [head, field, ...rest] = name.split('.');
    if (rest.length) return null;
    if (head === 'inputs' && field) return inputs.get(field) || null;
    if (sectionId(head) === 'configuration' && field) return parameters.get(field) || null;
    return field ? null : lets.get(head) || null;
  };
  for (const symbol of index.symbols) {
    if (symbol.kind !== 'let' || symbol.scope !== body) continue;
    const equals = masked.indexOf('=', symbol.to), end = masked.indexOf(';', equals);
    if (equals < 0 || end < 0) continue;
    const type = /let\s+(\w+)\s+[A-Za-z_]\w*$/.exec(masked.slice(Math.max(0, symbol.from - 60), symbol.to))?.[1];
    try {
      const q = evaluateExpression(masked.slice(equals + 1, end), lookup);
      if (!type || DIMENSION[type] !== q.dimension) continue;
      lets.set(symbol.name, q);
      out.push({ name: symbol.name, at: end + 1, text: `= ${formatQuantity(q, lengthUnit)}` });
    } catch { /* not plain arithmetic: no hint */ }
  }
  return out;
}

export class HintWidget extends WidgetType {
  constructor(text, className = 'cm-mt-value-hint', title = '') { super(); this.text = text; this.className = className; this.title = title; }
  eq(other) { return other.text === this.text && other.className === this.className; }
  toDOM() {
    const span = document.createElement('span');
    span.className = this.className; if (this.title) span.title = this.title; span.textContent = this.text; span.setAttribute('aria-hidden', 'true');
    return span;
  }
  // A click on the hint is a click on its line: let the editor place the caret there (beside the hint), as on plain
  // text. Ignoring the mousedown left the caret where it was, so the caret->3D link never saw the statement chosen.
  ignoreEvent(event) { return event.type !== 'mousedown'; }
}

// `indexOf(state)` gives the symbol index the rest of the editor keeps up to date.
export const valueHints = indexOf => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged) this.decorations = this.build(update.view); }
  build(view) {
    try {
      return Decoration.set(letValues(indexOf(view.state)).map(hint => Decoration.widget({ widget: new HintWidget(hint.text), side: 1 }).range(hint.at)));
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });

// ---- the defaults a module leaves out
// Inserting a tool writes the values you would tune and leaves the rest at their class default (kind "simple", fit "normal", a slot length of 0 mm), so the
// code stays short. This shows what was left out, dim at the end of the module's line, so you can type one in when you want to change it.
export const refreshDefaults = StateEffect.define();
const SHOWN = 3;

// The inputs of each module that nothing binds and that have a plain default: [{ at (end of the module's line), items: ['kind = "simple"', ...], more }].
export function omittedDefaults(text, index, classes) {
  classes = importedClasses(classes, text);
  const bound = new Map();
  for (const match of index.masked.matchAll(/^[ \t]*([A-Za-z_]\w*)\.(\w+)[ \t]*=/gm)) {
    if (!bound.has(match[1])) bound.set(match[1], new Set());
    bound.get(match[1]).add(match[2]);
  }
  const out = [];
  for (const symbol of index.instances.values()) {
    if (symbol.mateLine) continue;      // a mate line says what it is given; the rest stays out of the way
    const row = classes.get(String(symbol.className || '').split('<')[0]);
    if (!row || !Array.isArray(row.inputs)) continue;
    const mine = bound.get(symbol.name) || new Set();
    const left = row.inputs.filter(input => input.kind === 'value' && input.default != null && String(input.default).trim() !== '' && !/^List</.test(input.type || '') && !mine.has(input.name));
    if (!left.length) continue;
    const lineEnd = text.indexOf('\n', symbol.to);
    out.push({ at: lineEnd < 0 ? text.length : lineEnd, items: left.map(input => `${input.name} = ${String(input.default).trim()}`), module: symbol.name });
  }
  return out;
}

export const defaultHints = (indexOf, classesOf, enabledOf) => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) {
    if (update.docChanged || update.transactions.some(transaction => transaction.effects.some(effect => effect.is(refreshDefaults)))) this.decorations = this.build(update.view);
  }
  build(view) {
    try {
      if (!enabledOf()) return Decoration.none;
      const text = view.state.doc.toString();
      return Decoration.set(omittedDefaults(text, indexOf(view.state), classesOf()).map(hint => {
        const shown = hint.items.slice(0, SHOWN).join(', '), extra = hint.items.length - SHOWN;
        return Decoration.widget({ widget: new HintWidget(`defaults: ${shown}${extra > 0 ? ` +${extra} more` : ''}`, 'cm-mt-defaults-hint', `Not written, so the class default applies: ${hint.items.join('; ')}`), side: 1 }).range(hint.at);
      }), true);
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });

