// F-h step 1: the guide curves of an open Sweep or GuidedLoft, and where their points are, read from the MT text (see docs/proposals/FH_GUIDE_HANDLES.md).
// A guide is a curve module (GuideCurve, InterpolatedCurve, Polyline, ...) whose `points` list names point modules. A point whose x, y and z are plain
// lengths in the text is free (its spot is known here and, later, can be dragged); any other point (an expression, a module that reads something) has no spot
// here and is reported with `at: null`.

const UNIT_M = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
// The fields that hold guides, by class.
const GUIDE_FIELDS = { Sweep: ['guide', 'rails'], GuidedLoft: ['guides'] };

export const guideFieldsFor = className => GUIDE_FIELDS[String(className || '').split('.').pop()] || null;

// "[g.curve, h.curve]" or "g.curve" -> ['g', 'h'] (the module names, in order, without repeats).
export function curveNamesIn(text) {
  const names = [];
  for (const match of String(text ?? '').matchAll(/([A-Za-z_]\w*)\.[A-Za-z_]\w*/g)) if (!names.includes(match[1])) names.push(match[1]);
  return names;
}

// A plain length written as a number with a unit ("0.1 m", "20 mm", "-3e-2 m"); a bare number is metres. Anything else: null.
export function plainLength(text) {
  const match = /^\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(mm|cm|m|in|ft)?\s*$/.exec(String(text ?? ''));
  return match ? Number(match[1]) * (match[2] ? UNIT_M[match[2]] : 1) : null;
}

const escapeName = name => name.replace(/[^\w]/g, '');
// The right-hand side of `name.field = ...;` in the text, or null.
function assigned(source, name, field) {
  const match = new RegExp(String.raw`(?:^|[;{}\s])${escapeName(name)}\.${field}\s*=\s*([^;]+);`).exec(source);
  return match ? match[1] : null;
}

// The point modules a curve module lists in `points`, with their spots: [{ curve, name, at: [x, y, z] | null }].
export function guidePoints(source, curve) {
  const text = String(source ?? ''), list = assigned(text, curve, 'points');
  if (list === null) return [];
  const names = readNames(text), rows = [];
  for (const match of list.matchAll(/([A-Za-z_]\w*)\.[A-Za-z_]\w*/g)) {
    const raw = ['x', 'y', 'z'].map(field => assigned(text, match[1], field));
    const free = raw.every(value => value !== null && plainLength(value) !== null);
    const at = raw.map(value => value === null ? NaN : evaluateLength(value, names));      // a written number, or an expression of lets and configuration defaults
    rows.push({ curve, name: match[1], at: at.every(Number.isFinite) ? at : null, free });
  }
  return rows;
}

// ---- expressions: lengths in metres, angles in radians, `let` names and the defaults of configuration parameters (inputs.size). Not every MT expression: a point that
// reads another point, a loop variable or a call this does not know has no spot here (at: null) and no dot.
export function readNames(source) {
  const lets = new Map(), inputs = new Map();
  for (const match of String(source ?? '').matchAll(/\blet\s+\w+\s+([A-Za-z_]\w*)\s*=\s*([^;]+);/g)) lets.set(match[1], match[2]);
  for (const match of String(source ?? '').matchAll(/\bparameter\s+\w+\s+([A-Za-z_]\w*)[^;]*?\bdefault\s+([^;]+);/g)) inputs.set(match[1], match[2]);
  return { lets, inputs, source: String(source ?? '') };
}
const UNIT_FACTOR = { ...UNIT_M, deg: Math.PI / 180, rad: 1 };
const FUNCTIONS = { sin: Math.sin, cos: Math.cos, tan: Math.tan, sqrt: Math.sqrt, abs: Math.abs, atan: Math.atan, asin: Math.asin, acos: Math.acos };
export function evaluateLength(text, names = { lets: new Map(), inputs: new Map() }, depth = 0) {
  if (depth > 20) return NaN;
  const tokens = String(text ?? '').match(/\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+|[A-Za-z_][\w.]*|[-+*/()\[\]]/g) || [];
  if (tokens.join('') !== String(text ?? '').replace(/\s+/g, '')) return NaN;
  let at = 0;
  const peek = () => tokens[at];
  const factor = () => {
    const token = tokens[at++];
    if (token === undefined) return NaN;
    if (token === '(') { const value = sum(); return tokens[at++] === ')' ? value : NaN; }
    if (token === '-') return -factor();
    if (token === '+') return factor();
    if (/^[\d.]/.test(token)) { const number = Number(token); return UNIT_FACTOR[peek()] !== undefined ? number * UNIT_FACTOR[tokens[at++]] : number; }
    if (FUNCTIONS[token] && peek() === '(') { at++; const value = sum(); return tokens[at++] === ')' ? FUNCTIONS[token](value) : NaN; }
    if (token.startsWith('inputs.')) { const body = names.inputs.get(token.slice(7)); return body === undefined ? NaN : evaluateLength(body, names, depth + 1); }
    const part = /^([A-Za-z_]\w*)\.point\.coordinates$/.exec(token);      // another point's coordinate: p1.point.coordinates[0] (x), [1] (y), [2] (z)
    if (part && names.source) {
      if (tokens[at++] !== '[') return NaN;
      const axis = Number(tokens[at++]);
      if (tokens[at++] !== ']' || !(axis >= 0 && axis <= 2)) return NaN;
      const body = assigned(names.source, part[1], 'xyz'[axis]);
      return body === null ? NaN : evaluateLength(body, names, depth + 1);
    }
    const body = names.lets.get(token);
    return body === undefined ? NaN : evaluateLength(body, names, depth + 1);
  };
  const product = () => { let value = factor(); while (peek() === '*' || peek() === '/') { const op = tokens[at++], right = factor(); value = op === '*' ? value * right : value / right; } return value; };
  const sum = () => { let value = product(); while (peek() === '+' || peek() === '-') { const op = tokens[at++], right = product(); value = op === '+' ? value + right : value - right; } return value; };
  const value = sum();
  return at === tokens.length ? value : NaN;
}

// Everything the view should mark for a form: from the values of its guide fields and the model text.
export function guideHandlesFor(className, values, source) {
  const fields = guideFieldsFor(className);
  if (!fields) return [];
  const curves = [];
  for (const field of fields) for (const name of curveNamesIn(values?.[field])) if (!curves.includes(name)) curves.push(name);
  return curves.flatMap(curve => guidePoints(source, curve));
}

// ---- F-h step 3 (insert and remove a point of a guide). The proposal's tangent-strength arrows were dropped: SplineCurve and GuideCurve have no kernel operation behind
// them (a model using either fails with "Unavailable typed MT callable"), so there is nothing a strength could change. Guides are InterpolatedCurve, Polyline and the like.

// The entries of a curve's `points` list as written: ["p1.point", "p2.point", ...], or null when the list is not a plain bracketed list of module outputs.
export function pointEntries(source, curve) {
  const raw = assigned(String(source ?? ''), curve, 'points');
  if (raw === null) return null;
  const match = /^\s*\[([^\]]*)\]\s*$/.exec(raw);
  if (!match) return null;
  const parts = match[1].split(',').map(part => part.trim()).filter(Boolean);
  return parts.every(part => /^[A-Za-z_]\w*\.[A-Za-z_]\w*$/.test(part)) ? parts : null;
}
const asList = entries => `[${entries.join(', ')}]`;
const moduleOf = entry => entry.split('.')[0];

// The list without the point module `name`; null when fewer than two would be left or the point is not in it.
export function withoutPoint(entries, name) {
  const next = entries.filter(entry => moduleOf(entry) !== name);
  return next.length === entries.length || next.length < 2 ? null : asList(next);
}
// The list with `fresh` (a point module) right after `after`; null when `after` is not in it.
export function withPointAfter(entries, after, fresh) {
  const at = entries.findIndex(entry => moduleOf(entry) === after);
  if (at < 0) return null;
  return asList([...entries.slice(0, at + 1), `${fresh}.point`, ...entries.slice(at + 1)]);
}
// A module name not yet used in the text: guide1, guide2, ...
export function freshPointName(source, stem = 'guidePoint') {
  const text = String(source ?? '');
  for (let n = 1; n < 10000; n++) if (!new RegExp(String.raw`\b${stem}${n}\b`).test(text)) return `${stem}${n}`;
  return `${stem}${Date.now()}`;
}

// ---- the real curve: the evaluator's call trace holds each curve module's own result, with the samples the kernel made. Rows are { instance_path, outputs: { curve: { samples, points } } }.
// The samples of the curve module `name` (the last segment of its instance path), in model coordinates; null when the trace has none or it is out of date
// (the points it was built from are not the `expected` spots, [x, y, z] in order, which the dots now show), so the caller falls back to a stand-in line.
export function curveSamples(trace, name, expected) {
  const row = (Array.isArray(trace) ? trace : []).find(item => String(item?.instance_path || '').split('.').pop() === name && item?.outputs?.curve);
  const curve = row?.outputs?.curve, samples = curve?.samples;
  if (!Array.isArray(samples) || samples.length < 2 || !samples.every(point => Array.isArray(point) && point.length === 3 && point.every(Number.isFinite))) return null;
  if (Array.isArray(expected)) {
    const built = Array.isArray(curve.points) ? curve.points.map(point => point?.coordinates) : [];
    if (built.length !== expected.length || built.some((at, index) => !Array.isArray(at) || at.some((value, axis) => !(Math.abs(value - expected[index][axis]) < 1e-7)))) return null;
  }
  return samples;
}
