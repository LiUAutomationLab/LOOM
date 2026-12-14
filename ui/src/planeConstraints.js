// Plane from picks with a constraint per pick (Round 3 PF-037, 2026-12-09). SolidWorks' Plane takes up to three references, each with a
// constraint, and a number of planes; AutoPlane (Geometry.Planes.AutoPlane) does the same with `constraints`, one word per pick in the order
// picked, `distance`, `angle` and `count` (mtstudio/kernel/geometry_auto_construct.py). The panel shows one choice per pick here; "auto" is
// the plane worked out from what was picked, as before.
export const PLANE_CONSTRAINTS = [
  ['auto', 'Worked out'],
  ['coincident', 'Coincident (through it)'],
  ['parallel', 'Parallel'],
  ['perpendicular', 'Perpendicular'],
  ['angle', 'At an angle (about an edge)'],
  ['offset', 'Offset distance'],
  ['mid', 'Mid plane'],
];
const WORDS = new Set(PLANE_CONSTRAINTS.map(([word]) => word));

/** The words of a `constraints` value (`["offset", "coincident"]`), one per pick, padded with auto to `picks`. */
export function readConstraints(text, picks = 0) {
  const words = [...String(text ?? '').matchAll(/"([^"]*)"/g)].map(match => (WORDS.has(match[1].trim().toLowerCase()) ? match[1].trim().toLowerCase() : 'auto'));
  while (words.length < picks) words.push('auto');
  return words.slice(0, Math.max(picks, 0));
}

/** The MT text for the words: trailing autos left out, so an untouched panel writes nothing new (`[]` then, and the field is left empty). */
export function writeConstraints(words) {
  const kept = [...words];
  while (kept.length && kept[kept.length - 1] === 'auto') kept.pop();
  return kept.length ? `[${kept.map(word => `"${word}"`).join(', ')}]` : '';
}

/** A note under the choices: what else the chosen words need (a distance, an angle, a second mid), or ''. */
export function constraintNote(words) {
  if (words.includes('offset')) return 'Type the distance below; Number of planes makes more, each one distance further.';
  if (words.includes('angle')) return 'Type the angle below and pick a straight edge to turn about (coincident); Number of planes makes more, each one angle further.';
  if (words.filter(word => word === 'mid').length === 1) return 'Mid plane needs two picks marked mid: two flat faces or two corners.';
  return '';
}
