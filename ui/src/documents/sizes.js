// Sizes shown in mm or inch on the page (DOC-090). Only what is shown changes: the file keeps the units it was written in.
// Lengths only: a value in another kind of unit (N, kg, MPa) stays as written.
import { useEffect, useState } from 'react';

const KEY = 'mt-docs.sizes', EVENT = 'mt-docs-sizes';
export const SIZE_MODES = [['', 'As written'], ['mm', 'mm'], ['in', 'inch']];
const MM = { um: 0.001, 'µm': 0.001, mm: 1, cm: 10, dm: 100, m: 1000, in: 25.4, inch: 25.4, '"': 25.4, ft: 304.8 };

export function sizesMode() {
  try { const mode = window.localStorage.getItem(KEY) || ''; return SIZE_MODES.some(([id]) => id === mode) ? mode : ''; } catch { return ''; }
}
export function setSizesMode(mode) {
  try { window.localStorage.setItem(KEY, mode); } catch { /* private mode: the choice lasts until the page is closed */ }
  window.dispatchEvent(new CustomEvent(EVENT, { detail: mode }));
}
export function useSizes() {
  const [mode, setMode] = useState(sizesMode);
  useEffect(() => { const take = event => setMode(event.detail || ''); window.addEventListener(EVENT, take); return () => window.removeEventListener(EVENT, take); }, []);
  return mode;
}

// Four significant figures, and at least the places the unit needs: 0.05 mm is 0.001969 in, not 0.002, and 3 µm is 0.003 mm, never 0 (R2-U09).
const round = (value, unit) => {
  if (!value) return '0';
  const places = Math.max(unit === 'in' ? 3 : 2, 3 - Math.floor(Math.log10(Math.abs(value))));
  return String(Number(value.toFixed(Math.min(places, 12))));
};

/** [value, unit] as the page shows it: a length in another unit is converted to the chosen one; anything else is returned as given. */
export function shownSize(value, unit, mode) {
  const number = typeof value === 'number' ? value : Number(String(value ?? '').replace(',', '.'));
  const from = String(unit || '').trim();
  if (!mode || !(from in MM) || !Number.isFinite(number) || value === '' || value === null) return [value, unit];
  const to = mode === 'in' ? 'in' : 'mm';
  if ((MM[from] === MM[to])) return [value, unit];
  return [round(number * MM[from] / MM[to], to), to];
}

/** The text of a filled value ("12 mm") in the chosen unit, or the text as it was. */
export function shownText(value, mode) {
  if (!mode || value?.value === undefined || value?.unit === undefined) return value?.text;
  const [shown, unit] = shownSize(value.value, value.unit, mode);
  return shown === value.value ? value.text : `${shown} ${unit}`;
}
