// What an open point row shows once it holds clicks. Hands-on HS-14 (2026-12-08): a row that names no one kind to click (pickOnlyFor gives none: Break
// corner's Corners before it was given one, Vent's Centre on sheet, a Box corner clicked on the model) showed its raw text while open,
// "[Pick(0.12, ...)]", where the rows that pick faces or edges show "1 face picked" with Remove last and Clear. Any point row whose value is only
// clicks now reads the same way: the kind the class names, else plain "point". Typed text (a point's name, an expression) keeps its text box.
import { countPicks, framePickRow, pickOnlyFor, pointFieldKind } from './moduleCommands.js';

const ONLY_PICKS = /^\s*(\[\s*(Pick\([^)]*\)\s*,?\s*)*\]|Pick\([^)]*\))\s*$/;

// The kind of thing the row's clicks name, for the open row's summary: 'face', 'edge', 'vertex' or 'point'; null when the row is not a point row,
// is a joint's frame pick (it has its own "Face of cap1" summary), or holds no clicks or other text.
export function openPickKind(className, row, text) {
  if (!row || !pointFieldKind(row.type)) return null;
  const own = pickOnlyFor(className, row.name);
  if (own) return own;
  if (framePickRow(className, row.name)) return null;
  return countPicks(text) > 0 && ONLY_PICKS.test(String(text ?? '')) ? 'point' : null;
}

// The summary line of a row of loose clicks ('point' kind): one point is placed where it was clicked, a list counts them.
export function loosePickText(type, count) {
  if (pointFieldKind(type) === 'single') return count ? 'Placed where you clicked' : 'Nothing clicked yet';
  return count ? `${count} point${count === 1 ? '' : 's'} picked` : 'No points picked yet';
}
