// The parameter list of the Parameters window (dimensioning audit 2026-12-13): what an equation is worth (DM-070), what is typed in a value box, the limits a
// tolerance gives (DM-095) and the words for what a table read back would change (DM-081). Pure.
import { angleShown, fractionLength, lengthShown } from './format.js';
import { typedSize } from './typedSizes.js';

const LENGTH = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
const PLAIN = /^\s*-?\d+(\.\d+)?([eE][-+]?\d+)?\s*[A-Za-z]*\s*$/;

// A number in the unit the parameter is written in, as the document shows sizes.
export function shownIn(number, unit, display) {
  if (!Number.isFinite(number)) return '';
  if (LENGTH[unit]) return lengthShown(number * LENGTH[unit], display);
  if (unit === 'deg' || unit === 'rad') return angleShown(unit === 'rad' ? number * 180 / Math.PI : number, display);
  return String(Number(number.toPrecision(10)));
}
// "= 20 mm" beside an equation; nothing beside a plain number, which says it itself.
export const valueBeside = (row, display) => (row && !PLAIN.test(row.default || '') && Number.isFinite(row.value) ? `= ${shownIn(row.value, row.unit, display)}` : '');
// "40 to 40.025 mm" under a tolerance; '' when it has none.
export function limitsOf(row, display) {
  if (!row?.tolerance) return '';
  if (row.tolerance_problem) return row.tolerance_problem;
  if (row.tolerance_kind === 'basic') return 'exact';
  const fine = { ...display, decimals: Math.max(4, display?.decimals ?? 3), dual: '' };      // a fit is thousandths
  const low = shownIn(row.smallest, row.unit, fine), high = shownIn(row.largest, row.unit, fine);
  return low && high ? `${low} to ${high}` : low ? `${low} or more` : high ? `${high} or less` : '';
}
export const canTolerate = row => (row.type === 'Length' || row.type === 'Angle') && Boolean(row.default);
export const anyTolerance = rows => rows.some(row => row.tolerance && row.tolerance_kind !== 'basic');
// What is typed in a value box: 60,5 and 1 3/8 in and 5' 6" as MT reads them.
export const typedValue = (text, type, unit = 'mm') => (type === 'Length' && fractionLength(text, unit)) || typedSize(String(text ?? '').trim());

const WORDS = { new: 'New', changed: 'Changed', same: 'No change', refused: 'Cannot be used' };
export const changeWord = change => WORDS[change] || change;
export function tableSummary(rows = []) {
  const count = kind => rows.filter(row => row.change === kind).length;
  const parts = [['changed', 'changed'], ['new', 'new'], ['same', 'as they are'], ['refused', 'cannot be used']].filter(([kind]) => count(kind)).map(([kind, word]) => `${count(kind)} ${word}`);
  return parts.join(', ');
}
