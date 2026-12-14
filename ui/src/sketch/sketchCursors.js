// Audit SK-047 (2026-12-08): the pointer's small marks (a square on a point, a line on a line, a circle on a circle or arc, a curve on a spline,
// the dimension and relation marks) drawn in the theme's colours. A cursor picture is a data URI, which cannot read a CSS variable, so the
// pictures are made here from the token values (--sk-mark-point, --sk-mark-line, --sk-mark-dim, --sk-mark-rel in styles.css) and handed to
// sketch.css as --sk-cursor-* on the editor. sketch.css keeps the fixed pictures as the fallback. Pure but for applyCursorTokens:
// ui/test-sketch-cursors.mjs.

const ARROW = "<path d='M2 2 L2 17 L6.2 13.2 L9 19.6 L11.6 18.5 L8.9 12.2 L14.5 12.2 Z' fill='white' stroke='black' stroke-width='1.2' stroke-linejoin='round'/>";
const CROSS = "<path d='M9 1.5 V16.5 M1.5 9 H16.5' stroke='white' stroke-width='3.4' stroke-linecap='round'/><path d='M9 1.5 V16.5 M1.5 9 H16.5' stroke='black' stroke-width='1.3' stroke-linecap='round'/>";
const MARKS = {
  point: colour => `<rect x='17' y='17' width='7' height='7' fill='none' stroke='${colour}' stroke-width='2'/>`,
  line: colour => `<path d='M16 25 L25 16' stroke='${colour}' stroke-width='2.2' stroke-linecap='round'/>`,
  round: colour => `<circle cx='21' cy='21' r='4.2' fill='none' stroke='${colour}' stroke-width='2'/>`,
  curve: colour => `<path d='M15 24 Q20 13 26 22' fill='none' stroke='${colour}' stroke-width='2' stroke-linecap='round'/>`,
  dim: colour => `<path d='M15 21 H25 M15 18.5 V23.5 M25 18.5 V23.5' stroke='${colour}' stroke-width='1.8' stroke-linecap='round' fill='none'/>`,
  relation: colour => `<circle cx='18.5' cy='21' r='3' fill='none' stroke='${colour}' stroke-width='1.8'/><circle cx='23.5' cy='21' r='3' fill='none' stroke='${colour}' stroke-width='1.8'/>`,
};
export const DEFAULT_MARKS = { point: '#d97706', line: '#2563eb', dim: '#14876a', relation: '#7c3aed' };

const uri = svg => `url("data:image/svg+xml,${encodeURIComponent(svg).replace(/'/g, '%27')}")`;
const picture = (body, mark) => `<svg xmlns='http://www.w3.org/2000/svg' width='30' height='30' viewBox='0 0 30 30'>${body}${mark}</svg>`;

// Every cursor as a CSS value, from the mark colours { point, line, dim, relation } (round and curve marks are the line colour, as before).
export function cursorValues(colours = DEFAULT_MARKS) {
  const c = { ...DEFAULT_MARKS, ...colours }, of = kind => kind === 'point' ? c.point : c.line, out = {};
  for (const kind of ['point', 'line', 'round', 'curve']) {
    out[`--sk-cursor-arrow-${kind}`] = `${uri(picture(ARROW, MARKS[kind](of(kind))))} 2 2, default`;
    out[`--sk-cursor-cross-${kind}`] = `${uri(picture(CROSS, MARKS[kind](of(kind))))} 9 9, crosshair`;
  }
  out['--sk-cursor-dim'] = `${uri(picture(ARROW, MARKS.dim(c.dim)))} 2 2, default`;
  out['--sk-cursor-relation'] = `${uri(picture(ARROW, MARKS.relation(c.relation)))} 2 2, default`;
  return out;
}

// Reads the theme's mark colours where the editor is and sets the cursors on it. Called when the editor opens and when the theme changes.
export function applyCursorTokens(element) {
  if (!element || typeof getComputedStyle !== 'function') return;
  const style = getComputedStyle(element), read = name => style.getPropertyValue(name).trim();
  const colours = Object.fromEntries(Object.entries({ point: '--sk-mark-point', line: '--sk-mark-line', dim: '--sk-mark-dim', relation: '--sk-mark-rel' }).map(([key, name]) => [key, read(name) || DEFAULT_MARKS[key]]));
  for (const [name, value] of Object.entries(cursorValues(colours))) element.style.setProperty(name, value);
}
