// Expression fields in the feature panel: what the text works out to as you type ("= 42 mm"), and what could come next (a parameter, a function, a constant, a unit).
// The arithmetic is the code view's (mtValues.js, the same rules as mtstudio/language/mt_compute.py); nothing here is sent to the server.
import { evaluateExpression, formatQuantity } from './mtValues.js';
import { fractionLength } from './format.js';
import { commaNote, typedSize } from './typedSizes.js';

const NUMERIC = new Set(['Length', 'Angle', 'Integer', 'Real', 'Number']);
export const isNumericType = type => NUMERIC.has(type);
export const CONSTANTS = [{ name: 'pi', note: '3.14159', value: Math.PI }, { name: 'tau', note: '2 x pi', value: 2 * Math.PI }, { name: 'e', note: '2.71828', value: Math.E }];
export const FUNCTIONS = [
  { name: 'sqrt', note: 'square root' }, { name: 'sin', note: 'of an angle' }, { name: 'cos', note: 'of an angle' }, { name: 'tan', note: 'of an angle' },
  { name: 'atan2', note: 'angle from y, x' }, { name: 'min', note: 'smallest' }, { name: 'max', note: 'largest' }, { name: 'hypot', note: 'length of a diagonal' },
  { name: 'abs', note: 'without the sign' }, { name: 'round', note: 'nearest whole number (a length: round(x / 1 mm) * 1 mm)' }, { name: 'pow', note: 'base, exponent' }, { name: 'mod', note: 'remainder' },
  { name: 'degrees', note: 'angle as a number of degrees' }, { name: 'radians', note: 'angle as a number of radians' },
];
const UNITS = { Length: ['mm', 'cm', 'm', 'in', 'ft'], Angle: ['deg', 'rad'] };

// The quantity a parameter row holds: its default as written ("40 mm", "2"), or one that reads other parameters (`parameters.w / 2`), or null.
function parameterQuantity(row, parameters, depth) {
  if (depth > 8) return null;      // parameters that read each other in a ring
  try { return evaluateExpression(String(row.value ?? row.default ?? ''), lookupFor(parameters, depth + 1)); } catch { return null; }
}

// `parameters`: [{ name, type, default }] or suggestion rows ({ text: 'inputs.width', value }) of the document. Returns the quantity of a name or null.
export function lookupFor(parameters, depth = 0) {
  return name => {
    const constant = CONSTANTS.find(item => item.name === name);
    if (constant) return { value: constant.value, dimension: 'scalar' };
    const wanted = name.replace(/^(inputs|parameters|configuration)\./, '');      // a feature reads inputs.w, another parameter parameters.w
    const row = parameters.find(item => (item.name ?? item.text?.replace(/^inputs\./, '')) === wanted && !(item.size && wanted !== name));      // `size`: a size of the sketch, read by its bare name
    return row ? parameterQuantity(row, parameters, depth) : null;
  };
}

// Plain literals ("40", "40 mm", "-5 deg") need no hint: the box already says it.
const LITERAL = /^\s*-?\d+(\.\d+)?([eE][-+]?\d+)?\s*(mm|cm|m|in|ft|deg|rad|°)?\s*$/;

// A bare number added or subtracted at the top level (not inside brackets, not multiplying or dividing) takes the field's unit. In `if C then A
// else B` that goes for A and B; what C compares is left as typed (a count has no unit).
export function addUnits(text, unit) {
  const pattern = /(\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(\s*(?:mm|cm|m|in|ft|deg|rad)(?![\w.]))?|[A-Za-z_][\w.]*|[<>=!]=|[-+*/(),<>%]|"[^"]*"|\s+/y;
  text = (unit !== 'deg' && unit !== 'rad' && fractionLength(text, unit)) || typedSize(text);      // 60,5 and 1 3/8 in and 5' 6" (typedSizes.js)
  let out = '', depth = 0, last = '', at = 0, asking = 0;
  while (at < text.length) {
    pattern.lastIndex = at;
    const match = pattern.exec(text);
    if (!match) return text;
    at = pattern.lastIndex;
    const token = match[0];
    if (match[1] !== undefined && !match[2]) {
      const rest = text.slice(at).trimStart();
      out += depth === 0 && !asking && !/^[*/]/.test(rest) && !/[*/]$/.test(last) ? `${token} ${unit}` : token;
    } else out += token;
    if (token === '(') depth++; else if (token === ')') depth--; else if (token === 'if') asking++; else if (token === 'then') asking--;
    if (token.trim()) last = token;
  }
  return out;
}

// A parameter typed by its bare name is written as a feature reads it: `w*2` -> `inputs.w*2`. The hint already worked the bare name out, and then
// Enter refused it (gap audit 2026-12-13). A new size's name (`wall = w/4`) stays.
export function withPrefix(text, parameters = []) {
  const names = new Set(parameters.filter(item => !item.size && !parameters.some(row => row.size && row.name === item.name)).map(item => item.name).filter(Boolean)), source = String(text ?? '');
  const named = /^(\s*#?[A-Za-z_]\w*\s*:?=(?!=))([\s\S]*)$/.exec(source), body = named ? named[2] : source;
  return (named ? named[1] : '') + body.replace(/(^|[^\w.])([A-Za-z_]\w*)(?![\w.]|\s*\()/g, (all, before, name, at) => names.has(name) && !/\d\s*$/.test(body.slice(0, at) + before) ? `${before}inputs.${name}` : all);
}

// "thickness = 15 mm": the field's value, kept as a size of this name (studio_commands.TYPED_NAME does it on OK).
const NAMED = /^\s*#?([A-Za-z_]\w*)\s*=(?!=)\s*(.*)$/s;

// { value: '= 42 mm' } when the text is an expression that works out, { error } when it looks like one but does not (an unknown name, mixed units), else null.
// A bare number typed into a Length or Angle field (alone, or added or subtracted) is read in the document's units / degrees, as the panel sends it; one that multiplies or divides stays a plain number.
export function evaluateHint(text, type, parameters = [], units = 'mm') {
  const named = NAMED.exec(String(text ?? ''));
  if (named && isNumericType(type)) {
    if (!named[2].trim()) return { value: `type the value of ${named[1]}` };
    const inner = evaluateHint(named[2], type, parameters, units);
    if (inner?.error) return inner;
    const known = parameters.some(item => (item.name ?? item.text?.replace(/^inputs\./, '')) === named[1]);
    return { value: `${inner ? `${inner.value}, ` : ''}${known ? 'sets the size' : 'kept as a new size,'} ${named[1]}` };
  }
  const typed = String(text ?? '').trim(), value = typedSize(typed);
  if (!value || !isNumericType(type) || LITERAL.test(typed)) return null;
  const note = commaNote(typed);
  if (note) return { error: note };
  if (value !== typed && LITERAL.test(value)) {
    const unit = /[A-Za-z]/.test(value) ? '' : type === 'Length' ? units : type === 'Angle' ? 'deg' : '';
    return { value: `= ${unit ? `${value} ${unit}` : value}` };
  }
  const withUnits = addUnits(value, type === 'Length' ? units : 'deg');
  const looksLikeArithmetic = /[-+*/()]|[A-Za-z_]/.test(value.replace(/\d\s*(mm|cm|m|in|ft|deg|rad)\b/g, ''));
  if (!looksLikeArithmetic) return null;
  try {
    const quantity = evaluateExpression(type === 'Length' || type === 'Angle' ? withUnits : value, lookupFor(parameters));
    const dimension = { Length: 'length', Angle: 'angle' }[type] || 'scalar';
    if (quantity.dimension !== dimension) return { error: `gives ${quantity.dimension === 'scalar' ? 'a plain number' : `a ${quantity.dimension}`}, the field wants ${type === 'Integer' || type === 'Real' || type === 'Number' ? 'a number' : `a ${dimension}`}` };
    return { value: `= ${formatQuantity(quantity, units)}` };
  } catch { return { error: 'cannot be worked out here (a module value, an unknown name or mixed units)' }; }
}

// What could be typed next, from the word being typed at the end of the text: parameters of the right type, functions, constants; after a number, its units.
// Each is { label, insert (the new whole text), note }. At most `limit`.
export function suggestNext(text, type, parameters = [], limit = 6) {
  const value = String(text ?? '');
  if (!isNumericType(type)) return [];
  const afterNumber = /(\d)\s*$/.exec(value) && UNITS[type];
  if (afterNumber) return UNITS[type].map(unit => ({ label: unit, insert: `${value.replace(/\s+$/, '')} ${unit}`, note: 'unit' }));
  const word = /([A-Za-z_][\w.]*)$/.exec(value)?.[1] ?? '';
  if (!word && value.trim() && !/[-+*/(,]\s*$/.test(value)) return [];
  const head = value.slice(0, value.length - word.length), want = word.toLowerCase();
  const matches = name => !want || name.toLowerCase().startsWith(want) || name.toLowerCase().includes(`.${want}`);
  const fromParameters = parameters.filter(item => (item.type || '') === type || (type === 'Integer' && item.type === 'Real')).map(item => ({ name: item.name ?? item.text.replace(/^inputs\./, ''), size: item.size, note: item.default ?? item.value ?? '' }))
    .filter(item => matches(item.name) || matches(`inputs.${item.name}`)).map(item => ({ label: item.size ? item.name : `inputs.${item.name}`, insert: `${head}${item.size ? '' : 'inputs.'}${item.name}`, note: item.note }));
  const fromFunctions = FUNCTIONS.filter(item => matches(item.name)).map(item => ({ label: `${item.name}(`, insert: `${head}${item.name}(`, note: item.note }));
  const fromConstants = CONSTANTS.filter(item => matches(item.name)).map(item => ({ label: item.name, insert: `${head}${item.name}`, note: item.note }));
  if (!want) return fromParameters.slice(0, limit);
  return [...fromParameters, ...fromConstants, ...fromFunctions].filter(item => item.insert !== value).slice(0, limit);
}
