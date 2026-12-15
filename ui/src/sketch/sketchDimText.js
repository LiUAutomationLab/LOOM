// What stands round one dimension's value on a sketch (audit DM-089, DM-093, DM-095): its tolerance, the text before and after it, and its decimals. Written
// after the statement as words of their own, `dim dx a b #0 tol:H7 pre:2X suf:THRU dec:2`, an underscore for a space. The solver leaves them out (sketch.py _NOTES).
import { dressed, splitTolerance, toleranceProblem, toleranceWithUnit } from '../toleranceText.js';

const ANGLES = ['angle', 'corner', 'anglepts', 'arcangle', 'doubleangle'];      // ANGLE_DIMS of sketchModel.js, which reads this file
export const NOTE_WORDS = ['tol', 'pre', 'suf', 'dec', 'name', 'dwg'];      // name: a driven size later steps can read (DM-041)
const WORD = /^(tol|pre|suf|dec|name|dwg):(\S+)$/;

/** Takes the note words off the end of a split statement (`tokens` is shortened) and returns { tol, pre, suf, dec }, or null when there are none. */
export function takeNote(tokens) {
  const note = {};
  for (let word; (word = WORD.exec(tokens[tokens.length - 1] || '')) && !(word[1] in note);) { note[word[1]] = word[1] === 'name' ? word[2] : word[2].replace(/_/g, ' '); tokens.pop(); }
  return Object.keys(note).length ? note : null;
}
export const noteWords = note => NOTE_WORDS.filter(key => note?.[key] !== undefined && note[key] !== null && String(note[key]).trim() !== '').map(key => ` ${key}:${String(note[key]).trim().replace(/\s+/g, '_')}`).join('');

const BOX = { w: 250, h: 330 };      // five rows and a line of what is wrong
/** Where the Tolerance and text box goes, so all of it is on the drawing; on a low drawing it scrolls. */
export const noteBoxPlace = (at, size) => ({ left: Math.max(8, Math.min(at.x, size.w - BOX.w)), top: Math.max(8, Math.min(at.y, size.h - BOX.h)), maxHeight: Math.max(120, size.h - 16), overflowY: 'auto' });

/** Why a typed note cannot be kept, or ''. */
export function noteProblem(note) {
  if ([note.pre, note.suf, note.tol].some(text => /["\\_]/.test(text || ''))) return 'Leave out quote marks, backslashes and underscores.';
  if (String(note.dec ?? '').trim() && !/^[0-6]$/.test(String(note.dec).trim())) return 'Decimals are a whole number from 0 to 6.';
  if (String(note.name ?? '').trim() && !/^[A-Za-z]\w*$/.test(String(note.name).trim())) return 'A name is a letter, then letters, digits or underscores.';
  return toleranceProblem(note.tol);
}

/** The dimension at `index` with this note, in the document's unit. */
export function setNote(model, index, note, unit) {
  const clean = Object.fromEntries(NOTE_WORDS.map(key => [key, String(note[key] ?? '').trim()]).filter(([, text]) => text));
  if (clean.tol && !ANGLES.includes(model.items[index]?.kind)) clean.tol = toleranceWithUnit(clean.tol, unit);
  return { ...model, items: model.items.map((row, number) => { if (number !== index) return row; const { note: _, ...rest } = row; return Object.keys(clean).length ? { ...rest, note: clean } : rest; }) };
}

/** The tolerance typed after a size in the value box: { text, tolerance }. */
export const typedTolerance = text => (found => ({ text: found.size, tolerance: found.tolerance }))(splitTolerance(text));

/** The dimension a value box just wrote: the one it edited, else the new one. -1 when it cannot be told. */
export function writtenDimension(before, after, prompt) {
  if (prompt.angleEdit !== undefined) return prompt.angleEdit;
  if (prompt.index !== undefined) return after.items.findIndex(item => item.t === 'dim' && item.value === `#${prompt.index}`);
  const old = new Set(before.items), fresh = after.items.findIndex(item => item.t === 'dim' && !old.has(item));
  if (fresh >= 0) return fresh;
  const changed = (after.dims || []).findIndex((text, number) => text !== before.dims?.[number]);
  return changed < 0 ? -1 : after.items.findIndex(item => item.t === 'dim' && item.value === `#${changed}`);
}
export { dressed };
