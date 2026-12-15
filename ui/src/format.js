// Display formatting for sizes. The model keeps SI inside (metres, cubic metres, degrees as written); these helpers
// only choose how a number is shown, from the Design settings (display units and decimals).
import { degreesMinutes, typedSize } from './typedSizes.js';
const LENGTH = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
export const LENGTH_UNITS = Object.keys(LENGTH);

const trim = (value, decimals) => {
  const fixed = Number(value).toFixed(Math.max(0, Math.min(8, decimals)));
  return Object.is(Number(fixed), -0) ? fixed.replace('-', '') : fixed;
};

// 1,640,000.5 with thousands separators; a value that rounds to zero never shows a minus sign.
const grouped = (value, decimals) => {
  const places = Math.max(0, Math.min(8, decimals)), n = Number(Number(value).toFixed(places));
  return (n === 0 ? 0 : n).toLocaleString('en-US', { minimumFractionDigits: places, maximumFractionDigits: places });
};

export function formatLength(metres, unit = 'mm', decimals = 2) {
  if (!Number.isFinite(metres)) return '';
  const scale = LENGTH[unit] || 1;
  return `${trim(metres / scale, decimals)} ${LENGTH[unit] ? unit : 'm'}`;
}

export function formatVolume(cubicMetres, unit = 'mm', decimals = 2) {
  if (!Number.isFinite(cubicMetres)) return '';
  const scale = (LENGTH[unit] || 1) ** 3;
  const value = cubicMetres / scale;
  return `${Math.abs(value) >= 1e9 ? value.toExponential(2) : grouped(value, decimals)} ${LENGTH[unit] ? unit : 'm'}³`;
}

export function formatArea(squareMetres, unit = 'mm', decimals = 2) {
  if (!Number.isFinite(squareMetres)) return '';
  const value = squareMetres / (LENGTH[unit] || 1) ** 2;
  return `${Math.abs(value) >= 1e9 ? value.toExponential(2) : grouped(value, decimals)} ${LENGTH[unit] ? unit : 'm'}²`;
}

export const formatAngle = (degrees, decimals = 1) => Number.isFinite(degrees) ? `${trim(degrees, decimals)}°` : '';

export function formatSize(sizeMetres, unit = 'mm', decimals = 2) {
  return Array.isArray(sizeMetres) && sizeMetres.length === 3 ? sizeMetres.map(value => trim(value / (LENGTH[unit] || 1), decimals)).join(' × ') + ` ${LENGTH[unit] ? unit : 'm'}` : '';
}

// One plain number with an optional unit word ("0.003 m", "-12", "45 deg"): the shape arrow-key stepping edits.
const PLAIN = /^(\s*)(-?\d*\.?\d+(?:[eE][-+]?\d+)?)(\s*[A-Za-z%°]*\s*)$/;
export function stepValue(text, direction, modifiers = {}) {
  const match = PLAIN.exec(String(text));
  if (!match || !direction) return null;
  const step = modifiers.shift ? 10 : modifiers.alt ? 0.1 : 1;
  const places = Math.max((match[2].split('.')[1] || '').length, modifiers.alt ? 1 : 0);
  const next = Number(match[2]) + Math.sign(direction) * step;
  return `${match[1]}${next.toFixed(Math.min(places, 8))}${match[3]}`;
}

// ---------------------------------------------------------------- one formatter for values shown and typed (audit SK-007, X-002, 2026-12-08)
// The sketch labels, its value boxes, its chips and readouts, its Properties panel and the 3D handle pill all show sizes through these, in the
// document's units and decimals (Document Settings, else the Preferences: documentSettings.js useDisplayUnits). `display` is that object,
// { units, decimals }. Without one they keep the editor's old reading (millimetres, 3 decimals), so pure callers and their tests are unchanged.
// Trailing zeros are dropped ("120 mm", not "120.000 mm"), as the sketch always wrote them; a value that rounds to zero shows no minus sign.
export const DEFAULT_DISPLAY = Object.freeze({ units: 'mm', decimals: 3 });
export const displayUnit = display => LENGTH[display?.units] ? display.units : 'mm';
const placesOf = display => Number.isInteger(display?.decimals) ? Math.max(0, Math.min(8, display.decimals)) : 3;
const tidy = (value, places) => { const n = Number(Number(value).toFixed(places)); return String(n === 0 ? 0 : n); };

// A length in metres as a plain number in the document's unit ("125.82"), for a field whose label names the unit.
export const lengthNumber = (metres, display) => Number.isFinite(metres) ? tidy(metres / LENGTH[displayUnit(display)], placesOf(display)) : '';
// A length with its unit ("125.82 mm", "4.95 in"): a label, and the text a value box opens with (MT reads the unit, so it means the same).
export const lengthValue = (metres, display) => Number.isFinite(metres) ? `${lengthNumber(metres, display)} ${displayUnit(display)}` : '';
// An angle in degrees at the document's decimals: "30.5" in a box ("deg" written so the box reads as MT), "30.5°" on a label.
export const angleNumber = (degrees, display) => Number.isFinite(degrees) ? tidy(degrees, placesOf(display)) : '';
export const angleValue = (degrees, display) => Number.isFinite(degrees) ? `${tidy(degrees, placesOf(display))} deg` : '';
// A label honours the document's angle unit (Document Settings > Angles: radians shows "0.524 rad"; audit X-001, round 3); a box keeps deg.
export const angleShown = (degrees, display) => !Number.isFinite(degrees) ? ''
  : display?.angles === 'rad' || display?.angles === 'dms' ? angleIn(degrees, display.angles, placesOf(display)) : `${tidy(degrees, placesOf(display))}°`;

// An angle given in degrees, in an angle unit ("deg" or "rad"), for readouts (moved here from documentSettings.formatAngleIn, audit X-001).
// Radians keep at least three decimals, so 1 degree does not show as "0 rad".
export const angleIn = (degrees, unit = 'deg', decimals = 1) => !Number.isFinite(degrees) ? ''
  : unit === 'dms' ? degreesMinutes(degrees)
  : unit === 'rad' ? `${Number((degrees * Math.PI / 180).toFixed(Math.max(decimals, 3)))} rad` : `${Number(degrees.toFixed(decimals))}°`;

// ---------------------------------------------------------------- MT writers (audit X-001, round 3)
// The text the editors write into an MT file: millimetres with the unit, so the file reads the same whatever the display unit ("47.5mm"),
// and degrees written "deg". One place for the decimals kept, instead of a copy in each sketch module. `gap` is " " where a writer has
// always put a space before the unit (dimension entries: "12 mm"); MT reads both.
export const mtLength = (metres, places = 6, gap = '') => `${Number((Number(metres) * 1000).toFixed(places))}${gap}mm`;
export const mtMillimetres = (millimetres, places = 6, gap = '') => `${Number(Number(millimetres).toFixed(places))}${gap}mm`;
export const mtAngle = (degrees, places = 6) => `${Number(Number(degrees).toFixed(places))} deg`;

// The other half: a plain number typed in a box, with or without a unit, in metres. A bare number is in the document's unit (as SolidWorks reads
// it); "12 mm", "0.5 in" keep their own. NaN for anything else (expressions go through the sketch's own reading, which takes the same unit).
export function parseLength(text, display) {
  const match = /^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(mm|cm|m|in|ft)?\s*$/.exec(fractionLength(text, displayUnit(display)) ?? typedSize(text));   // 1 3/8 in typed (Round 3 PF-062)
  return match ? Number(match[1]) * LENGTH[match[2] || displayUnit(display)] : NaN;
}

// Audit PF-062 (2026-12-08): dual dimensions and fractional inches, as SolidWorks shows them, on labels only (a value box keeps the plain
// decimal, which MT reads). `display.dual`: a second unit shown in brackets ("25.4 mm [1 in]"); `display.fractions`: the largest denominator
// (2 to 64) for inches ("1 3/8 in"), 0 for decimals. Both come from Preferences > Design (displayFor in documentSettings.js).
export function inchFraction(inches, denominator) {
  const sign = inches < 0 ? '-' : '', whole = Math.floor(Math.abs(inches)), steps = Math.round((Math.abs(inches) - whole) * denominator);
  if (steps === denominator) return `${sign}${whole + 1}`;
  if (!steps) return `${sign}${whole}`;
  let top = steps, bottom = denominator;
  while (top % 2 === 0 && bottom % 2 === 0) { top /= 2; bottom /= 2; }
  return `${sign}${whole ? `${whole} ` : ''}${top}/${bottom}`;
}
// Feet with inches, as buildings are measured (DM-092): 5' 6 1/2". Inches as fractions when Preferences asks for them, else decimals.
export function feetInches(metres, display) {
  const sign = metres < 0 ? '-' : '', inches = Math.abs(metres) / LENGTH.in, denominator = display?.fractions > 1 ? display.fractions : 0;
  const rounded = denominator ? Math.round(inches * denominator) / denominator : Number(inches.toFixed(placesOf(display)));
  if (!rounded) return '0"';
  const feet = Math.floor(rounded / 12), left = rounded - feet * 12;
  return `${sign}${feet ? `${feet}' ` : ''}${denominator ? inchFraction(left, denominator) : tidy(left, placesOf(display))}"`;
}
const oneUnit = (metres, unit, display) => (unit === 'ft' && display?.feetInches ? feetInches(metres, display) : unit === 'in' && display?.fractions > 1 ? `${inchFraction(metres / LENGTH.in, display.fractions)} in` : lengthValue(metres, { ...display, units: unit }));
export function lengthShown(metres, display) {
  if (!Number.isFinite(metres)) return '';
  const unit = displayUnit(display), main = oneUnit(metres, unit, display);
  return LENGTH[display?.dual] && display.dual !== unit ? `${main} [${oneUnit(metres, display.dual, display)}]` : main;
}


// Round 3 PF-062 (2026-12-09): fractions and the second unit in inputs and Inspect too, not only on labels.
// A length typed as a fraction ("1 3/8 in", "3/8\"", "1-3/8 in", "5/16" in a file that works in inches) as the decimal MT reads ("1.375 in"),
// or null when the text is no fraction. A bare fraction is in `unit`, the document's, as a bare number is.
export function fractionLength(text, unit = 'mm') {
  const match = /^\s*(-)?\s*(?:(\d+)(?:\s+|\s*-\s*))?(\d+)\s*\/\s*(\d+)\s*(mm|cm|m|in|ft|")?\s*$/.exec(String(text ?? ''));
  if (!match || !Number(match[4])) return null;
  const value = (Number(match[2] || 0) + Number(match[3]) / Number(match[4])) * (match[1] ? -1 : 1);
  const given = match[5] === '"' ? 'in' : match[5] || unit;
  return LENGTH[given] ? `${Number(value.toPrecision(10))} ${given}` : null;
}

// What a typed length is in the other ways the Preferences ask for, for the line under an input: "= 1 3/8 in [34.925 mm]". Null when the text
// is no plain length (an expression, a name), or when neither a second unit nor fractions are asked for.
export function lengthEcho(text, display) {
  if (!display || !(LENGTH[display.dual] || display.fractions > 1)) return null;
  const metres = parseLength(text, display);
  if (!Number.isFinite(metres)) return null;
  const shown = lengthShown(metres, display);
  return shown && shown.replace(/\s+/g, ' ') !== String(text).trim().replace(/\s+/g, ' ') ? `= ${shown}` : null;
}

// A length for Inspect (inspectReport.js): formatLength's text in `unit`, inches as fractions when asked, and the second unit in brackets.
export function lengthLabel(metres, unit = 'mm', decimals = 2, display = null) {
  if (!Number.isFinite(metres)) return '';
  const main = unit === 'ft' && display?.feetInches ? feetInches(metres, { ...display, decimals }) : unit === 'in' && display?.fractions > 1 ? `${inchFraction(metres / LENGTH.in, display.fractions)} in` : formatLength(metres, unit, decimals);
  return LENGTH[display?.dual] && display.dual !== unit ? `${main} [${oneUnit(metres, display.dual, { decimals, fractions: display.fractions })}]` : main;
}
// A size (x × y × z) or a point (x, y, z) for Inspect, with the same in the second unit after it.
export const dualSuffix = (values, unit, decimals, display, join = ', ') => (LENGTH[display?.dual] && display.dual !== unit && Array.isArray(values)
  ? ` [${values.map(v => formatLength(v, display.dual, decimals).replace(/ \w+$/, '')).join(join)} ${display.dual}]` : '');
