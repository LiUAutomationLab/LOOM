// The Inspector's parameter list as a property grid: one line per parameter, the name on the left and the value on the right, split by a
// thin rule the user can drag. Pure helpers so the rules can be tested without the panel.

export const DEFAULT_NAME_WIDTH = 46, MIN_NAME_WIDTH = 28, MAX_NAME_WIDTH = 70;   // percent of the row taken by the name column
const KEY = 'mt-inspector-name-width';

export const clampNameWidth = percent => Number.isFinite(percent) ? Math.round(Math.min(MAX_NAME_WIDTH, Math.max(MIN_NAME_WIDTH, percent)) * 10) / 10 : DEFAULT_NAME_WIDTH;

// Where the pointer is across a row group, as a percent of the group's width.
export const widthFromPointer = (clientX, left, width) => width > 0 ? clampNameWidth(((clientX - left) / width) * 100) : DEFAULT_NAME_WIDTH;

export function readNameWidth(storage) {
  try { const value = Number(storage?.getItem(KEY)); return storage?.getItem(KEY) !== null && Number.isFinite(value) ? clampNameWidth(value) : DEFAULT_NAME_WIDTH; } catch { return DEFAULT_NAME_WIDTH; }
}

export function saveNameWidth(storage, percent) {
  try { if (clampNameWidth(percent) === DEFAULT_NAME_WIDTH) storage?.removeItem(KEY); else storage?.setItem(KEY, String(clampNameWidth(percent))); } catch { /* not remembered */ }
}

// A parameter that fits on one line: a plain number or a true/false choice that is not left for the caller to bind. Everything else
// (lists of records, methods, expressions, driven or type-argument inputs) keeps its card.
export function isRowParameter(parameter) {
  if (!parameter || parameter.symbolic || parameter.readonly || parameter.required) return false;
  return (parameter.editor === 'number' && parameter.number !== undefined) || parameter.editor === 'boolean';
}

// Consecutive one-line parameters share one grid and one rule; any other parameter stands alone between them.
export function groupParameters(parameters) {
  const groups = [];
  for (const parameter of parameters) {
    const last = groups[groups.length - 1];
    if (isRowParameter(parameter)) { if (last?.rows) last.rows.push(parameter); else groups.push({ rows: [parameter] }); }
    else groups.push({ card: parameter });
  }
  return groups;
}

// ---- What a row says about the value being typed (the range as ghost text in the box, and why a draft is refused). The server stays the
// authority; this only keeps the obvious mistakes from being sent.
const text = number => String(Number(number));
const withUnit = unit => (unit ? ` ${unit}` : '');

// "0.1 to 10 m", "1 to 12, whole number", "At least 0.1 m", "" when nothing limits the value.
export function rangeText({ min, max, unit = '', integer = false }) {
  const u = withUnit(unit);
  if (min !== undefined && max !== undefined) return `${text(min)} to ${text(max)}${u}${integer ? ', whole number' : ''}`;
  if (min !== undefined) return `At least ${text(min)}${u}`;
  if (max !== undefined) return `At most ${text(max)}${u}`;
  return integer ? 'Whole number' : '';
}

// The short form shown inside the box: "0.1–10", "≥ 0.1", "≤ 10", "whole".
export function shortRange({ min, max, integer = false }) {
  if (min !== undefined && max !== undefined) return `${text(min)}–${text(max)}`;
  if (min !== undefined) return `≥ ${text(min)}`;
  if (max !== undefined) return `≤ ${text(max)}`;
  return integer ? 'whole' : '';
}

// Is this draft acceptable? { ok, kind, msg, ghost }: msg is the full sentence, ghost the few characters that fit inside the box.
export function validateDraft({ draft, min, max, unit = '', integer = false }) {
  const allowed = rangeText({ min, max, unit, integer }).replace(', whole number', ''), u = withUnit(unit);
  const raw = String(draft ?? '').trim();
  if (raw === '') return { ok: false, kind: 'empty', msg: 'Enter a value.', ghost: 'value' };
  const number = Number(raw);
  if (!Number.isFinite(number)) return { ok: false, kind: 'nan', msg: 'Enter a number.', ghost: 'number' };
  if (integer && !Number.isInteger(number)) return { ok: false, kind: 'int', msg: `Whole numbers only.${allowed ? ` Allowed ${allowed}.` : ''}`, ghost: 'whole' };
  if (min !== undefined && number < min) return { ok: false, kind: 'below', msg: `Below ${text(min)}${u}. Allowed ${allowed}.`, ghost: `min ${text(min)}` };
  if (max !== undefined && number > max) return { ok: false, kind: 'above', msg: `Above ${text(max)}${u}. Allowed ${allowed}.`, ghost: `max ${text(max)}` };
  return { ok: true, kind: 'ok', msg: rangeText({ min, max, unit, integer }), ghost: shortRange({ min, max, integer }) };
}

// A parameter is driven by a formula when its expression is more than one number with an optional unit ("tableLength / 40", "2 * w").
export const isFormula = expression => {
  const value = String(expression ?? '').trim();
  return value !== '' && !/^(?:true|false)$/i.test(value) && !/^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*[A-Za-z]*$/.test(value);   // a number with its unit, or true or false, is a plain value
};

// Does the ghost text fit inside a box of this width next to what is typed? (A monospace box: about 7.8 px a character at 13 px, 6.6 at 11 px.)
export const ghostFits = (boxWidth, draft, ghost) => boxWidth >= 84 && String(draft ?? '').length * 7.8 + String(ghost ?? '').length * 6.6 + 24 <= boxWidth;
