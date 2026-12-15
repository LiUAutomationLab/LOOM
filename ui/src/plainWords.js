// MT and kernel words as the panels, the Browser and Problems say them (Audit X-004, 2026-12-08). The MT text itself is unchanged: what is
// written to the file, the Code view and the tooltips keep the raw form; only what is read on screen goes through these.
//   plainName('fromPoint') -> 'From point'; plainName('ExtrudeClosedProfile') -> 'Extrude closed profile'; plainName('sketch_1') -> 'Sketch 1'
//   optionWords('pointOnPlane') -> 'point on plane'           (a word from a domain list, lower case as it sits in a sentence or a drop-down)
//   valueWords('sketch_1.profile') -> 'Sketch 1 · profile'; valueWords('[]') -> 'none'; valueWords('[Pick(...), Pick(...)]') -> '2 points picked'
//   framePickText('"face"', 'cup_1.solid') -> 'Face of cup_1'  (a mate's or joint's clicked face, edge or point)
//   defaultWords(row) -> 'default new' / 'none' / '(sketch plane)'
//   plainText(message) -> a message with Pick(...) coordinates and empty lists said in words
// Sketch statements have their own reader (sketch/sketchRelationList.js) and kernel errors theirs (kernelErrors.js).

// An identifier as words: camelCase and snake_case split, the first letter capital. Capitals in a row (PCB, XY) stay as they are.
export function plainName(name) {
  const text = String(name ?? '').replace(/_/g, ' ').replace(/([a-z])([A-Z])/g, (_, low, high) => `${low} ${high.toLowerCase()}`)
    .replace(/([A-Za-z])(\d+)/g, '$1 $2').replace(/\s+/g, ' ').trim();
  return text ? text[0].toUpperCase() + text.slice(1) : '';
}

// A module name as words, the rest in lower case: sketch_1 -> Sketch 1, topWood -> Top wood (the Browser's and the panel's reading of a reference).
export const moduleWords = name => { const text = plainName(name); return text ? text[0] + text.slice(1).toLowerCase() : ''; };

// A word of a domain list (pointOnPlane, pinSlot): split where the case changes, kept in lower case. Anything not a string is returned as it is.
export const optionWords = option => (typeof option === 'string' ? option.replace(/([a-z])([A-Z])/g, (_, low, high) => `${low} ${high.toLowerCase()}`) : option);

const ORIGIN_WORDS = { O: 'Origin', X: 'X axis', Y: 'Y axis', Z: 'Z axis', XY: 'XY plane', XZ: 'XZ plane', YZ: 'YZ plane' };
// One reference as words: sketch_1.profile -> 'Sketch 1 · profile', Origin.XY -> 'XY plane'. Anything else (a number, an expression, inputs.wall) is shown as typed.
export function referenceWords(text) {
  const value = String(text ?? '').trim();
  const origin = /^Origin\.(\w+)$/.exec(value);
  if (origin && ORIGIN_WORDS[origin[1]]) return ORIGIN_WORDS[origin[1]];
  const ref = /^([A-Za-z_]\w*)\.([A-Za-z_]\w*)$/.exec(value);
  if (!ref || ref[1] === 'inputs' || ref[1] === 'Origin') return value;
  return `${moduleWords(ref[1])} · ${ref[2].replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase()}`;
}

// A clicked point is written Pick(x, y, z[, dx, dy, dz]) in metres: on screen it is a count.
const PICK = /Pick\([^()]*\)/g;
const onlyPicks = value => /^\s*(\[\s*(Pick\([^()]*\)\s*,?\s*)*\]|Pick\([^()]*\))\s*$/.test(value) && value.includes('Pick(');
export const pickCount = text => (String(text ?? '').match(PICK) || []).length;
export const picksWords = count => `${count} ${count === 1 ? 'point' : 'points'} picked`;

// A row's value as words: a reference or a list of references in words, clicked points as a count, an empty list as none, a quoted word
// of a list in words, true and false as yes and no; the rest (numbers, expressions, parameters) as typed.
export function valueWords(text) {
  const value = String(text ?? '').trim();
  if (onlyPicks(value)) return picksWords(pickCount(value));
  if (value === 'true' || value === 'false') return value === 'true' ? 'yes' : 'no';
  const quoted = /^"([A-Za-z][\w-]*)"$/.exec(value);
  if (quoted) return optionWords(quoted[1]);
  const list = /^\[(.*)\]$/s.exec(value);
  if (!list) return referenceWords(value);
  const items = list[1].split(',').map(part => part.trim()).filter(Boolean);
  return items.length ? items.map(referenceWords).join(', ') : 'none';
}

// Where a zero is not a size but a choice the class makes: "default 0 mm" beside a 100 mm cylinder or a hole that goes through told nothing
// (hand-built stand, 2026-12-13). `values` are the panel's, since a cylinder takes its length from what was clicked.
const THROUGH = { depth: () => 'through' };
const ZERO_MEANS = {
  Cylinder: { diameter: () => 'from radius', height: values => (String(values.axis || '').trim() || /\S/.test(String(values.axisAt || '').replace(/[[\]]/g, '')) ? 'as clicked' : 'default 100 mm') },
  HoleAtPoints: THROUGH, HoleWizard: { ...THROUGH, diameter: () => 'from size' }, IsoHoleSeries: THROUGH, IsoTappedHole: THROUGH, IsoTappedHoleSeries: THROUGH,
};
export function zeroWords(className, row = {}, values = {}) {
  if (!/^0(?:\.0+)?\s*[a-z]*$/i.test(String(row.default ?? '').trim())) return null;
  return ZERO_MEANS[String(className || '').split('.').pop()]?.[row.name]?.(values) ?? null;
}

// What an empty row means: its default in words. An empty list of planes to start from (Extrude's From plane) starts at the sketch's plane;
// any other empty list is none. `shown` restates a plain default (a length in the file's units). Returns '' when there is no default.
export function defaultWords(row = {}, shown = text => text) {
  const value = String(row.default ?? '').trim();
  if (!value) return '';
  if (/^\[\s*\]$/.test(value)) return /^List<Plane>$/.test(row.type || '') ? '(sketch plane)' : 'none';
  const words = valueWords(value);
  return `default ${words === value ? shown(value.replace(/^"|"$/g, '')) : words}`;
}

// A mate's or joint's clicked face, edge or point, with the part it is on: "Face of cap1", as a CAD mate lists "Face<1>@cap1".
export function framePickText(entity, body) {
  const kind = String(entity ?? '').replace(/"/g, '').trim(), part = String(body ?? '').trim().split('.')[0];
  const what = kind === 'face' ? 'Face' : kind === 'edge' ? 'Edge' : 'Point';
  return part ? `${what} ${what === 'Point' ? 'on' : 'of'} ${part}` : `${what} picked`;
}

// A message (a check, a build warning) with the MT left in it said in words: a list of clicked points becomes "3 points picked", one
// Pick(...) "a picked point", an empty list after "default" "none", and the input names after "not set on <name>:" or "has no input" in words.
export function plainText(message) {
  return String(message ?? '')
    .replace(/\[\s*Pick\([^()]*\)(\s*,\s*Pick\([^()]*\))*\s*\]/g, found => picksWords(pickCount(found)))
    .replace(PICK, 'a picked point')
    .replace(/\bdefault \[\s*\]/g, 'default none')
    .replace(/(not set on [\w.]+: )([\w, ]+)/g, (_, head, names) => head + names.split(',').map(name => plainName(name.trim()).toLowerCase()).join(', '))
    .replace(/(has no input )'?(\w+)'?/g, (_, head, name) => `${head}'${plainName(name).toLowerCase()}'`);
}
