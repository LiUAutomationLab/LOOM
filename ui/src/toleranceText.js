import { lengthShown } from './format.js';
// Tolerance texts as they are typed beside a size (audit DM-095). mtstudio/kernel/tolerances.py reads them; these are the parts the app needs while a person types. Pure.

const CLASS = /^(?:js|JS|[a-zA-Z]{1,2})\s?\d{1,2}$/, WORD = /^(?:min|max|basic)$/i, HAS_UNIT = /(?:mm|cm|um|µm|μm|m|in|ft|deg|°)\s*$/;

/** A tolerance without a unit is in the document's unit, as a size is; the file keeps it written out, since the kernel reads a bare number as millimetres. */
export function toleranceWithUnit(text, unit = 'mm') {
  const typed = String(text ?? '').trim().replace(/\s+/g, ' ');
  return !typed || unit === 'mm' || CLASS.test(typed) || WORD.test(typed) || HAS_UNIT.test(typed) ? typed : `${typed} ${unit}`;
}

// the forms mtstudio/kernel/tolerances.py reads (CLASS, BOTH, TWO, LIMITS, WORDS)
const NUMBER = String.raw`(?:\d+(?:[.,]\d+)?|[.,]\d+)\s*(?:mm|cm|m|um|µm|μm|in|ft|deg|°)?`;
const FORMS = [/^(?:JS|js|[A-Za-z])\s?\d{1,2}$/, new RegExp(String.raw`^(?:±|\+\s*/?\s*-)?\s*${NUMBER}$`), new RegExp(String.raw`^[+-]?\s*${NUMBER}\s*(?:/|,\s|\s)\s*[+-]?\s*${NUMBER}$`),
  new RegExp(String.raw`^${NUMBER}\s*(?:\.\.|–|\bto\b)\s*${NUMBER}$`), /^(?:basic|theoretical|min|minimum|max|maximum)$/i];

/** Why a typed tolerance cannot be kept, or ''. Said where it is typed, before the size is changed. */
export const toleranceProblem = text => { const typed = String(text ?? '').trim(); return !typed || FORMS.some(form => form.test(typed)) ? '' : `${typed} is no tolerance MT can read. Write it as H7, ±0.1, +0.2 -0.1, 59.9..60.1, min, max or basic.`; };

/** "60 mm ± 0.1", "60 +0.2/-0.1" or "25 H7" as { size, tolerance }; tolerance '' when none is typed. A pair needs its slash: "60 +0.2 -0.1" is a sum. */
export function splitTolerance(text) {
  const typed = String(text ?? '').trim();
  const found = /^(.+?)\s*((?:±|\+\s*\/\s*-)\s*[\d.,].*)$/.exec(typed) || /^(.+?)\s*([+-]\s*[\d.,]+\s*(?:mm|in)?\s*\/\s*[+-]?\s*[\d.,]+\s*(?:mm|in)?)$/.exec(typed)
    || /^(.*(?:\d|mm|cm|in|m|"))\s+((?:js|JS|[a-zA-Z]{1,2})\d{1,2})$/.exec(typed);
  return found ? { size: found[1].trim(), tolerance: found[2].replace(/\+\s*\/\s*-/, '±').trim() } : { size: typed, tolerance: '' };
}

/** A size with what stands round it, as a drawing writes it: "2X 25 mm H7 THRU", "[60 mm]" for a theoretically exact one. */
export function dressed(shown, note) {
  if (!note) return shown;
  const tolerance = String(note.tol || '');
  const size = tolerance === 'basic' ? `[${shown}]` : tolerance ? `${shown} ${tolerance}` : shown;
  return [note.pre, size, note.suf].filter(Boolean).join(' ');
}

/** The size alone with the decimals of this one dimension (DM-089). */
export const withDecimals = (metres, display, decimals) => lengthShown(metres, decimals === undefined || decimals === null ? display : { ...display, decimals: Number(decimals) });
