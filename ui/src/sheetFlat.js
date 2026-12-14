// Sheet > Flatten (audit SM-005, 2026-12-08): the sheet-metal parts of a file shown flat, without a Flat pattern module in the model. Kept per file in
// this browser, as Mesh detail is; the server lays the shown parts flat when a request carries X-Sheet-Flat (geometry_sheet.flattened). The model
// text and its outputs do not change.
import { requestPath } from './meshDetail.js';

const KEY = 'mt-sheet-flat';
const read = () => { try { const value = JSON.parse(globalThis.localStorage?.getItem(KEY) || '{}'); return value && typeof value === 'object' ? value : {}; } catch { return {}; } };

export const sheetFlatFor = path => Boolean(path && read()[path]);

// Turns the file's flatten on or off and says which it is now.
export function toggleSheetFlat(path) {
  if (!path) return false;
  const all = read(), next = !all[path];
  if (next) all[path] = true; else delete all[path];
  try { globalThis.localStorage?.setItem(KEY, JSON.stringify(all)); } catch { /* private window: not remembered */ }
  return next;
}

export const sheetFlatHeader = (url, body) => (sheetFlatFor(requestPath(url, body)) ? { 'X-Sheet-Flat': '1' } : {});
