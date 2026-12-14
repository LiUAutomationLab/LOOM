// Expression fields in the feature panel: what the text works out to as you type ("= 42 mm"), and what could come next (a parameter, a function, a constant, a unit).
// The arithmetic is the code view's (mtValues.js, the same rules as mtstudio/language/mt_compute.py); nothing here is sent to the server.
import { evaluateExpression, formatQuantity } from './mtValues.js';

const NUMERIC = new Set(['Length', 'Angle', 'Integer', 'Real', 'Number']);
export const isNumericType = type => NUMERIC.has(type);
export const CONSTANTS = [{ name: 'pi', note: '3.14159', value: Math.PI }, { name: 'tau', note: '2 x pi', value: 2 * Math.PI }, { name: 'e', note: '2.71828', value: Math.E }];
export const FUNCTIONS = [
  { name: 'sqrt', note: 'square root' }, { name: 'sin', note: 'of an angle' }, { name: 'cos', note: 'of an angle' }, { name: 'tan', note: 'of an angle' },
  { name: 'atan2', note: 'angle from y, x' }, { name: 'min', note: 'smallest' }, { name: 'max', note: 'largest' }, { name: 'hypot', note: 'length of a diagonal' },
  { name: 'abs', note: 'without the sign' }, { name: 'round', note: 'nearest whole number' }, { name: 'pow', note: 'base, exponent' }, { name: 'mod', note: 'remainder' },
  { name: 'degrees', note: 'angle as a number of degrees' }, { name: 'radians', note: 'angle as a number of radians' },
];
const UNITS = { Length: ['mm', 'cm', 'm', 'in', 'ft'], Angle: ['deg', 'rad'] };

// The quantity a parameter row holds: its default as written ("40 mm", "2"), or null.
function parameterQuantity(row) {
  try { return evaluateExpression(String(row.value ?? row.default ?? ''), () => null); } catch { return null; }
}

// `parameters`: [{ name, type, default }] or suggestion rows ({ text: 'inputs.width', value }) of the document. Returns the quantity of a name or null.
export function lookupFor(parameters) {
  return name => {
    const constant = CONSTANTS.find(item => item.name === name);
    if (constant) return { value: constant.value, dimension: 'scalar' };
    const wanted = name.replace(/^inputs\./, '');
    const row = parameters.find(item => (item.name ?? item.text?.replace(/^inputs\./, '')) === wanted);
    return row ? parameterQuantity(row) : null;
  };
}

// Plain literals ("40", "40 mm", "-5 deg") need no hint: the box already says it.
const LITERAL = /^\s*-?\d+(\.\d+)?([eE][-+]?\d+)?\s*(mm|cm|m|in|ft|deg|rad|°)?\s*$/;

// A bare number added or subtracted at the top level (not inside brackets, not multiplying or dividing) takes the field's unit.
export function addUnits(text, unit) {
  const pattern = /(\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(\s*(?:mm|cm|m|in|ft|deg|rad)(?![\w.]))?|[A-Za-z_][\w.]*|[-+*/(),]|\s+/y;
  let out = '', depth = 0, last = '', at = 0;
  while (at < text.length) {
    pattern.lastIndex = at;
    const match = pattern.exec(text);
    if (!match) return text;
    at = pattern.lastIndex;
    const token = match[0];
    if (match[1] !== undefined && !match[2]) {
      const rest = text.slice(at).trimStart();
      out += depth === 0 && !/^[*/]/.test(rest) && !/[*/]$/.test(last) ? `${token} ${unit}` : token;
    } else out += token;
    if (token === '(') depth++; else if (token === ')') depth--;
    if (token.trim()) last = token;
  }
  return out;
}

// { value: '= 42 mm' } when the text is an expression that works out, { error } when it looks like one but does not (an unknown name, mixed units), else null.
// A bare number typed into a Length or Angle field (alone, or added or subtracted) is read in the document's units / degrees, as the panel sends it; one that multiplies or divides stays a plain number.
export function evaluateHint(text, type, parameters = [], units = 'mm') {
  const value = String(text ?? '').trim();
  if (!value || !isNumericType(type) || LITERAL.test(value)) return null;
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
  const fromParameters = parameters.filter(item => (item.type || '') === type || (type === 'Integer' && item.type === 'Real')).map(item => ({ name: item.name ?? item.text.replace(/^inputs\./, ''), note: item.default ?? item.value ?? '' }))
    .filter(item => matches(item.name) || matches(`inputs.${item.name}`)).map(item => ({ label: `inputs.${item.name}`, insert: `${head}inputs.${item.name}`, note: item.note }));
  const fromFunctions = FUNCTIONS.filter(item => matches(item.name)).map(item => ({ label: `${item.name}(`, insert: `${head}${item.name}(`, note: item.note }));
  const fromConstants = CONSTANTS.filter(item => matches(item.name)).map(item => ({ label: item.name, insert: `${head}${item.name}`, note: item.note }));
  if (!want) return fromParameters.slice(0, limit);
  return [...fromParameters, ...fromConstants, ...fromFunctions].filter(item => item.insert !== value).slice(0, limit);
}
