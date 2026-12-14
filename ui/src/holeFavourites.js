// Hole Wizard favourites (Audit PF-006, round 3, 2026-12-09), as SolidWorks' Favorites box: the hole's type settings (kind, size, pipe thread, fit,
// depth, counterbore and countersink sizes ...) saved under a name and applied again in one pick, in any Hole Wizard or Hole series panel. The
// positions are not part of a favourite. Kept per user in the browser's storage, as the other panel memories are.
const KEY = 'mt.holeFavourites';
export const FAVOURITE_ROWS = ['kind', 'size', 'pipeThread', 'fit', 'depth', 'diameter', 'point', 'spot', 'head', 'headGap', 'cboreDiameter', 'cboreDepth',
  'csinkDiameter', 'csinkAngle', 'easeOut', 'nearSink', 'farSink', 'plated', 'slotLength', 'slotAngle'];
export const takesFavourites = cls => /(^|\.)(HoleWizard|IsoHoleSeries)$/.test(String(cls || ''));

const store = () => (typeof localStorage === 'undefined' ? null : localStorage);
export function readFavourites(storage = store()) {
  try { const list = JSON.parse(storage?.getItem(KEY) || '[]'); return Array.isArray(list) ? list.filter(row => row && typeof row.name === 'string' && row.values) : []; }
  catch { return []; }
}
const write = (list, storage = store()) => { try { storage?.setItem(KEY, JSON.stringify(list)); } catch { /* storage full or off: the list stays as it was */ } return list; };

// The type settings of a panel's values worth keeping: only the rows given (typed or chosen), so a favourite does not pin the defaults.
export const favouriteValues = (values = {}) => Object.fromEntries(FAVOURITE_ROWS.filter(row => String(values[row] ?? '').trim()).map(row => [row, String(values[row]).trim()]));

// Save (or replace, same name) a favourite; returns the new list.
export function saveFavourite(name, values, storage = store()) {
  const label = String(name || '').trim();
  if (!label) return readFavourites(storage);
  return write([...readFavourites(storage).filter(row => row.name !== label), { name: label, values: favouriteValues(values) }], storage);
}
export const removeFavourite = (name, storage = store()) => write(readFavourites(storage).filter(row => row.name !== name), storage);

// The panel's values after a favourite is applied: its type rows replace the panel's (a row it does not hold goes back to the class default), the
// rest (the solid, the positions) stay.
export function applyFavourite(values = {}, favourite) {
  if (!favourite?.values) return values;
  const next = { ...values };
  for (const row of FAVOURITE_ROWS) { if (row in favourite.values) next[row] = favourite.values[row]; else if (row in next) next[row] = ''; }
  return next;
}
