// Audit SK-013 (2026-12-08): one small drawn icon for every sketch relation, used wherever a relation shows: the marks beside the shapes,
// the chip of a small shape, the context bar, the right-click menu, the Properties list and the Relations list. They were letters and
// signs in a monospace font (H, V, ∥, ⊥, =, T), which read as text and differ from font to font; SolidWorks draws small icons.
// Pure data (16 x 16 box, drawn with the current colour) so the node tests can read it; RelationIcon.jsx draws it.

// name -> { d: stroked path, dots: [[x, y, r]] filled, dash: a dashed path }
export const RELATION_ICONS = {
  horizontal: { d: 'M2.5 8H13.5', dots: [[2.5, 8, 1.6], [13.5, 8, 1.6]] },
  vertical: { d: 'M8 2.5V13.5', dots: [[8, 2.5, 1.6], [8, 13.5, 1.6]] },
  coincident: { d: 'M2.5 13L8 8L13.5 13', dots: [[8, 8, 2.2]] },
  midpoint: { d: 'M2 11.5H14M8 4.5L10.6 8.6H5.4Z' },
  parallel: { d: 'M3.5 13.5L8.5 2.5M7.5 13.5L12.5 2.5' },
  perpendicular: { d: 'M2.5 13.5H13.5M8 13.5V2.5' },
  equal: { d: 'M3 5.8H13M3 10.2H13' },
  tangent: { d: 'M1.5 4.5H14.5M12 9A4 4 0 1 1 4 9A4 4 0 1 1 12 9Z' },
  concentric: { d: 'M10 8A2 2 0 1 1 6 8A2 2 0 1 1 10 8ZM13.5 8A5.5 5.5 0 1 1 2.5 8A5.5 5.5 0 1 1 13.5 8Z' },
  fix: { d: 'M8 2.5V9M3 9H13M5 9L3 12.5M8 9L6 12.5M11 9L9 12.5M13.5 9.6L12 12.5', dots: [[8, 2.5, 1.6]] },
  fixcurve: { d: 'M2.5 8Q8 1.5 13.5 8M3 10.5H13M5 10.5L3.5 13.5M8 10.5L6.5 13.5M11 10.5L9.5 13.5' },
  collinear: { d: 'M1.5 8H6M10 8H14.5', dash: 'M6.5 8H9.5' },
  symmetric: { dash: 'M8 1.5V14.5', dots: [[3.5, 8, 1.9], [12.5, 8, 1.9]] },
  online: { d: 'M2 13.5L14 2.5', dots: [[8, 8, 2.2]] },
  centred: { d: 'M13 8A5 5 0 1 1 3 8A5 5 0 1 1 13 8ZM8 1.5V5M8 11V14.5M1.5 8H5M11 8H14.5' },
  construction: { dash: 'M2 13L14 3' },
  // Audit SK-065 / SK-064 (2026-12-08): the relations added in batch 7
  intersection: { d: 'M2.5 13.5L13.5 2.5M2.5 2.5L13.5 13.5', dots: [[8, 8, 2.2]] },
  coradial: { d: 'M13.5 8A5.5 5.5 0 1 1 2.5 8A5.5 5.5 0 1 1 13.5 8ZM11 8A3 3 0 1 1 5 8', dots: [[8, 8, 1.6]] },
  equallength: { d: 'M2 5H8M3 11Q8 7 13 11', dash: 'M9.5 5H14' },
  // Audit SK-057 (round 3): a path of a line and an arc with its length; a line and its mirror about a dashed centre line
  pathlength: { d: 'M2 12L7 12Q12 12 12 7L12 3', dots: [[2, 12, 1.4], [12, 3, 1.4]] },
  doubleangle: { d: 'M8 14L3 3M8 14L13 3M5 8Q8 6 11 8', dash: 'M8 1.5V14.5' },
};
// The words of the relations, as the lists and tooltips name them.
export const RELATION_LABELS = { horizontal: 'Horizontal', vertical: 'Vertical', coincident: 'Coincident', midpoint: 'Midpoint', parallel: 'Parallel', perpendicular: 'Perpendicular',
  equal: 'Equal', tangent: 'Tangent', concentric: 'Concentric', fix: 'Fixed', fixcurve: 'Fixed curve', collinear: 'Collinear', symmetric: 'Symmetric', online: 'On curve',
  centred: 'Centred', construction: 'Construction', intersection: 'Intersection', coradial: 'Coradial', equallength: 'Equal curve length', pathlength: 'Path length', doubleangle: 'Doubled angle' };
export const hasRelationIcon = name => Object.prototype.hasOwnProperty.call(RELATION_ICONS, name);

// A small shape's chip: its marks gathered by icon, in the order they come, with how many of each ([{ icon, mark, n }]); and the chip's width
// on screen, so the marks round it keep clear of it (each icon 12 px, a count beside it, a little room between).
export function chipParts(glyphs) {
  const parts = [];
  for (const glyph of glyphs) {
    const key = glyph.icon || glyph.mark, found = parts.find(part => (part.icon || part.mark) === key);
    if (found) found.n++; else parts.push({ icon: glyph.icon, mark: glyph.mark, n: 1 });
  }
  return parts;
}
export const CHIP_ICON = 12, CHIP_GAP = 3, CHIP_DIGIT = 6.5;
export const chipPartWidth = part => CHIP_ICON + (part.n > 1 ? String(part.n).length * CHIP_DIGIT + 1 : 0);
export const chipWidth = parts => Math.max(18, parts.reduce((sum, part) => sum + chipPartWidth(part), 0) + CHIP_GAP * Math.max(0, parts.length - 1) + 8);
