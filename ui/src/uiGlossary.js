// The words the UI says on screen, one per idea (Audit X-006, 2026-12-08). docs/UI_GLOSSARY.md explains each; test-ui-glossary.mjs
// reads the ribbon's tips and the tool prompts and fails on any word in AVOID. Code identifiers, CSS values and MT text are not checked.

// [pattern, use instead]. Patterns are matched against on-screen strings only.
export const AVOID = [
  [/\bcent(er|ers|ered|ering)\b/i, 'centre'],
  [/\bcolor(s|ed)?\b/i, 'colour'],
  [/\boptimiz(e|es|ed|er|ing|ation)\b/i, 'optimise / optimiser / optimisation'],
  [/\bminimiz(e|es|ed)\b|\bmaximiz(e|es|ed)\b/i, 'minimise / maximise'],
  [/\bsketch constraints?\b/i, 'relation (a sketch rule between items)'],
  [/\bgeometric constraints?\b/i, 'relation'],
];

// Names of tools or classes that hold a word from AVOID on purpose (the class name is the label).
export const ALLOWED = [
  'AutoConstrain',        // sketch tool name (relations, said so in its tip)
  'Constrain',            // Geometry.Joints.Constrain, the one-mate assembly class
  'Constraints',          // the optimiser's limits (a different idea from sketch relations)
];

// The first rule a text breaks, or null.
export function glossaryProblem(text) {
  let value = String(text ?? '');
  for (const word of ALLOWED) value = value.split(word).join('');
  for (const [pattern, instead] of AVOID) {
    const hit = pattern.exec(value);
    if (hit) return { word: hit[0], instead };
  }
  return null;
}
