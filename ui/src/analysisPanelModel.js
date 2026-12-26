// The Analysis panel's pure part (P5): which ribbon action opens which analysis, its default options, the request address, the measure
// picks and how numbers are shown. The numbers themselves come from the kernel (GET /api/library/analysis).
import { formatArea, formatLength, formatVolume } from './format.js';

export const ACTION_KINDS = {
  'inspect:measure': 'measure', 'inspect:section': 'section', 'inspect:mass': 'mass', 'inspect:centre-of-mass': 'mass', 'inspect:draft': 'draft',
  'inspect:thickness': 'thickness', 'inspect:accessibility': 'accessibility', 'inspect:components': 'components', 'inspect:curvature': 'curvature',
  'inspect:comb': 'comb', 'inspect:control-points': 'control-points', 'inspect:isocurves': 'isocurves', 'inspect:min-radius': 'min-radius', 'inspect:zebra': 'zebra', 'inspect:environment': 'environment',
  'inspect:continuity': 'continuity', 'inspect:contact': 'contact', 'inspect:compare': 'compare', 'inspect:self-intersection': 'self-intersection',
  'inspect:proximity': 'interference',   /* audit REV-006: Proximity is Interference with "closer than" */ 'inspect:geometry': 'geometry', 'inspect:repair': 'repair', 'inspect:dependents': 'dependents', 'inspect:design': 'design',
  'inspect:interference': 'interference', 'inspect:hole-alignment': 'hole-alignment',
  'inspect:by-value': 'by-value', 'inspect:print-check': 'print-check', 'inspect:symmetry': 'symmetry', 'inspect:stack': 'stack', 'inspect:watched': 'watched', 'inspect:quality': 'quality', 'inspect:tolerance-status': 'tolerance-status',
  'inspect:sheet-check': 'sheet-check',   // audit SM-015: the sheet rules drawn on the part
  'inspect:checklist': 'checklist',   // audit REV-020: the checks that apply, in one go, against the project's profile
};

/** The analysis a ribbon (or right-click menu) action opens, or null when the action is not one of the panel's. */
export const analysisKindOf = action => ACTION_KINDS[String(action || '')] || null;

export const KIND_GROUPS = [
  ['Measure', [['measure', 'Measure'], ['section', 'Section on plane'], ['mass', 'Mass properties']]],
  ['Check', [['checklist', 'Review checklist'], ['quality', 'Build quality'], ['interference', 'Clearance and contact'], ['hole-alignment', 'Hole alignment'], ['stack', 'Tolerance stack-up'], ['tolerance-status', 'Tolerance status'], ['watched', 'Watched values'], ['print-check', '3D print check'], ['symmetry', 'Symmetry'], ['by-value', 'Colour by value'], ['contact', 'Contact area'], ['compare', 'Compare bodies'], ['draft', 'Draft analysis'], ['thickness', 'Thickness'],
    ['accessibility', 'Accessibility'], ['components', 'Component colours'], ['geometry', 'Geometry check'], ['self-intersection', 'Self-intersection'], ['repair', 'Repair report'],
    ['sheet-check', 'Sheet check']]],
  ['Surface quality', [['zebra', 'Zebra'], ['curvature', 'Curvature map'], ['comb', 'Curvature comb'], ['control-points', 'Control points'], ['isocurves', 'Isocurves'], ['min-radius', 'Minimum radius'],
    ['environment', 'Environment map'], ['continuity', 'Continuity']]],
  ['History', [['dependents', 'Feature dependents'], ['design', 'Inspect design']]],
];
export const KIND_LABEL = Object.fromEntries(KIND_GROUPS.flatMap(([, rows]) => rows));

// Options as the form holds them: lengths in millimetres, angles in degrees, directions as three numbers.
export const DEFAULT_OPTIONS = {
  measure: { pickKind: 'auto', mode: 'min', project: '' },   // mode: min, centre or max distance; project: '', xy, yz or zx (audit PF-061)
  section: { centre: true, origin: [0, 0, 0], normal: [0, 0, 1], plane: '', offset_mm: 0, flip: false, hatch_mm: 0, second: false, origin2: [0, 0, 0], normal2: [1, 0, 0] },
  draft: { pull: [0, 0, 1], minimum_deg: 1 },
  thickness: { minimum_mm: 0 },
  accessibility: { directions: ['+Z'], other: false, vector: [1, 1, 1] },
  mass: { about: false, point: [0, 0, 0], per: 'body' },
  curvature: { type: 'gaussian' },
  'min-radius': { limit_mm: 0 },
  zebra: { stripes: 12, direction: [0, 0, 1] },
  isocurves: { count: 6 },
  'control-points': {},
  comb: { samples: 40, scale: 0, section: '', offset_mm: 0 },
  continuity: { angle_tolerance_deg: 0.1, samples: 12 },
  contact: { tolerance_mm: 0.001, sets: false, setA: [], setB: [], exclude: [] },
  proximity: { distance_mm: 1 },
  interference: { clearance_mm: 0, touching: false, same_group: false, budget_seconds: 30, exclude: [], sets: false, setA: [], setB: [] },   // sets: audit REV-022
  'hole-alignment': { tolerance_mm: 0.01, reach_mm: 0, gap_mm: 5 },   // reach 0: automatic, the middle of one hole inside the other
  'by-value': { by: 'mass' },
  'print-check': { up: [0, 0, 1], limit_deg: 45, minimum_mm: 0.8, bed_mm: [0, 0, 0] },   // bed 0, 0, 0: the size of the printer is not checked
  symmetry: { tolerance_mm: 0.01 },
  checklist: {}, stack: {}, watched: {}, 'tolerance-status': {}, quality: { resize: true, seconds: 60 },
  compare: { against: 'bodies', a: '', b: '', revision: '', other: '', show: 'both', tolerance_mm3: 0, deviation: false, spacing_mm: 0, addedColor: '#3aa05a', removedColor: '#d9453b' },
  repair: { minimum_size_mm: 0 },
  'sheet-check': { asSheet: [] },
  dependents: { feature: '' },
};

export const DIRECTIONS = { '+X': [1, 0, 0], '-X': [-1, 0, 0], '+Y': [0, 1, 0], '-Y': [0, -1, 0], '+Z': [0, 0, 1], '-Z': [0, 0, -1] };

const mm = value => (Number(value) || 0) / 1000;
const vector = value => (Array.isArray(value) ? value : [0, 0, 1]).map(Number);

// The analyses that can run on some of the bodies only (the form's `bodies`: ids; empty is every body).
export const BODY_SUBSET_KINDS = ['section', 'mass', 'draft', 'thickness', 'accessibility', 'components', 'curvature', 'min-radius', 'zebra', 'environment',
  'isocurves', 'comb', 'control-points', 'continuity', 'contact', 'self-intersection', 'proximity', 'geometry', 'repair', 'interference', 'hole-alignment', 'by-value', 'print-check', 'symmetry', 'tolerance-status'];

// The checks a shaping loop looks at after every move (surfacing audit gap 15): run again by themselves when the model changes, while Follow edits is on.
export const FOLLOW_KINDS = ['zebra', 'curvature', 'comb', 'isocurves', 'min-radius', 'continuity', 'environment', 'draft', 'thickness', 'section', 'control-points'];
export const FOLLOW_WAIT_MS = 700;   // after the last change: a run of typing makes one analysis, not one per key

// Panels that ask the server themselves (MoreChecks.jsx): no options form, no Run
export const OWN_KINDS = ['stack', 'watched'];

// The analyses that can run on picked faces or edges only (P15): clicks in the 3D view while the analysis is open; none picked is every body.
// What a click picks: the face (isocurves, minimum radius), the edge (continuity), the edge or the face's edges (comb), the plane of a face (section).
export const PICK_KINDS = { comb: 'edge', isocurves: 'face', 'control-points': 'face', 'min-radius': 'face', continuity: 'edge', section: 'face' };

/** The analyses whose numbers can be read in a coordinate system of the model (Coordinate system feature; audit PF-038). */
export const FRAME_KINDS = ['measure', 'mass'];

/** The options the server reads, in SI units, from the form's options and the measure picks (or, for PICK_KINDS, the faces and edges picked). */
export function requestOptions(kind, form = {}, picks = []) {
  const options = kindOptions(kind, form, picks);
  if (FRAME_KINDS.includes(kind) && form.relativeTo) options.relativeTo = form.relativeTo;   // audit PF-038: numbers in a named coordinate system
  if (BODY_SUBSET_KINDS.includes(kind) && Array.isArray(form.bodies) && form.bodies.length) options.bodies = [...form.bodies];
  if (PICK_KINDS[kind] && kind !== 'section' && picks.length) options.picks = picks.map(pick => ({ body: pick.body, point: pick.point, kind: pick.kind || PICK_KINDS[kind] }));
  if (kind === 'section' && picks.length) { options.face = { body: picks[0].body, point: picks[0].point }; delete options.origin; delete options.plane; }
  return options;
}

/** The picks of a PICK_KINDS analysis after another click: added (more combs, more faces), or taken away when it is the same spot again. */
export function togglePick(picks, pick, kind) {
  if (kind === 'section') return [pick];
  const same = picks.findIndex(old => old.body === pick.body && Array.isArray(old.point) && Array.isArray(pick.point) && Math.hypot(...old.point.map((c, i) => c - pick.point[i])) <= (pick.snap || 1e-6));
  return same >= 0 ? picks.filter((_, i) => i !== same) : [...picks, pick].slice(-50);
}

const pairKey = pair => [...pair].map(String).sort().join('\u0000');
/** The contact form after "skip this pair" on a result row (or "check it again" when it is skipped already). */
export const toggleExcluded = (form, a, b) => {
  const list = form.exclude || [], key = pairKey([a, b]);
  return { ...form, exclude: list.some(pair => pairKey(pair) === key) ? list.filter(pair => pairKey(pair) !== key) : [...list, [a, b]] };
};

const unitVector = value => { const v = vector(value), size = Math.hypot(...v); return size > 1e-12 ? v.map(c => c / size) : null; };

function kindOptions(kind, form, picks) {
  switch (kind) {
    case 'measure': return { picks, ...(form.mode && form.mode !== 'min' ? { mode: form.mode } : {}), ...(form.project ? { project: form.project } : {}) };
    case 'section': {
      const base = form.plane ? { plane: form.plane, ...(form.centre === false ? { origin: vector(form.origin).map(mm) } : {}) }
        : form.centre === false ? { origin: vector(form.origin).map(mm), normal: vector(form.normal) } : { normal: vector(form.normal) };
      if (Number(form.offset_mm)) base.offset = mm(form.offset_mm);
      if (form.flip) base.flip = true;
      if (Number(form.hatch_mm) > 0) base.hatch = mm(form.hatch_mm);
      if (form.second) base.sections = [{ origin: vector(form.origin2).map(mm), normal: vector(form.normal2) }];
      return base;
    }
    case 'draft': return { pull: vector(form.pull), minimum_deg: Number(form.minimum_deg) || 1 };
    case 'thickness': return form.minimum_mm ? { minimum: mm(form.minimum_mm) } : {};
    case 'accessibility': return { directions: [...(form.directions || ['+Z']).map(name => DIRECTIONS[name]), ...(form.other ? [unitVector(form.vector)] : [])].filter(Boolean) };
    case 'mass': return { ...(form.about ? { about: vector(form.point).map(mm) } : {}), ...(form.per && form.per !== 'body' ? { per: form.per } : {}) };
    case 'curvature': return { type: form.type || 'gaussian' };
    case 'min-radius': return form.limit_mm ? { limit: mm(form.limit_mm) } : {};
    case 'zebra': return { stripes: Number(form.stripes) || 12, direction: vector(form.direction) };
    case 'isocurves': return { count: Number(form.count) || 6 };
    case 'comb': return { samples: Number(form.samples) || 40, ...(Number(form.scale) ? { scale: Number(form.scale) } : {}), ...(form.section ? { section: form.section, offset: mm(form.offset_mm) } : {}) };
    case 'continuity': return { angle_tolerance_deg: Number(form.angle_tolerance_deg) || 0.1, ...(Number(form.samples) && Number(form.samples) !== 12 ? { samples: Number(form.samples) } : {}) };
    case 'contact': return { tolerance: mm(form.tolerance_mm),
      ...(Number(form.budget_seconds) > 0 ? { budget_seconds: Number(form.budget_seconds) } : {}),
      ...(form.sets && (form.setA || []).length && (form.setB || []).length ? { sets: [[...form.setA], [...form.setB]] } : {}),
      ...((form.exclude || []).length ? { exclude: form.exclude.map(pair => [...pair]) } : {}) };
    case 'design': return Object.fromEntries(['measures', 'sketchCounts', 'timeline', 'bodyList'].filter(key => form[key]).map(key => [key, true]));
    case 'interference': return { clearance: Math.max(0, mm(form.clearance_mm)), budget_seconds: Number(form.budget_seconds) > 0 ? Number(form.budget_seconds) : 30,
      ...(form.touching ? { touching: true } : {}), ...(form.same_group ? { same_group: true } : {}), ...((form.exclude || []).length ? { exclude: form.exclude.map(pair => [...pair]) } : {}),
      ...(form.sets && (form.setA || []).length ? { sets: true, setA: [...form.setA], setB: [...(form.setB || [])] } : {}) };
    case 'hole-alignment': return { tolerance: mm(form.tolerance_mm) || 1e-5, gap: Math.max(0, mm(form.gap_mm)), ...(Number(form.reach_mm) > 0 ? { reach: mm(form.reach_mm) } : {}) };
    case 'by-value': return { by: form.by || 'mass' };
    case 'print-check': { const bed = vector(form.bed_mm || [0, 0, 0]); return { up: vector(form.up), limit_deg: Number(form.limit_deg) || 45, ...(Number(form.minimum_mm) > 0 ? { minimum: mm(form.minimum_mm) } : {}), ...(bed.every(side => side > 0) ? { bed: bed.map(mm) } : {}) }; }
    case 'quality': return { resize: form.resize !== false, seconds: Number(form.seconds) || 60 };
    case 'symmetry': return { tolerance: mm(form.tolerance_mm) || 1e-5 };
    case 'proximity': return { distance: mm(form.distance_mm) || 0.001 };
    case 'compare': {
      const base = form.against === 'version' ? { against: 'version', revision: form.revision || 'HEAD' } : form.against === 'file' ? { against: 'file', other: form.other || '' } : { against: 'bodies', a: form.a, b: form.b };
      if (form.show && form.show !== 'both') base.show = form.show;
      if (Number(form.tolerance_mm3) > 0) base.tolerance = Number(form.tolerance_mm3) * 1e-9;
      if (form.deviation) { base.deviation = true; if (Number(form.spacing_mm) > 0) base.spacing = mm(form.spacing_mm); }
      if (form.meshMetrics) base.meshMetrics = true;
      if (form.addedColor && form.addedColor !== '#3aa05a') base.addedColor = form.addedColor;
      if (form.removedColor && form.removedColor !== '#d9453b') base.removedColor = form.removedColor;
      return base;
    }
    case 'sheet-check': return (form.asSheet || []).length ? { as_sheet: [...form.asSheet] } : {};      // bent plates the person said to check as sheet metal
    case 'repair': return form.minimum_size_mm ? { minimum_size: mm(form.minimum_size_mm) } : {};
    case 'dependents': return form.feature ? { feature: form.feature } : {};
    default: return {};
  }
}

/** True when the analysis has what it needs to run (a pick to measure, two bodies to compare). */
export function readyToRun(kind, form = {}, picks = []) {
  if (kind === 'measure') return picks.length > 0;
  // compare: nothing chosen runs on the first two bodies (audit REV-013); one chosen waits for the other
  if (kind === 'compare') return form.against === 'version' ? Boolean(form.revision) : form.against === 'file' ? Boolean(form.other) : (!form.a && !form.b) || Boolean(form.a && form.b && form.a !== form.b);
  return true;
}

export const analysisUrl = (path, kind, options = {}) => `/api/library/analysis?${new URLSearchParams({ path, kind, options: JSON.stringify(options) })}`;

/** A pick from the right-click menu's target ({ kind, id, point }) as the server reads it. */
export function targetPick(target) {
  if (!target?.id) return null;
  const kind = ['face', 'edge', 'vertex'].includes(target.kind) ? target.kind : 'body';
  return { body: target.id, point: Array.isArray(target.point) ? target.point : null, kind: target.point ? kind : 'body' };
}

/** The picks after a new one: up to MAX_MEASURE_PICKS (audit PF-061: was two); one more starts a new measurement. */
export const MAX_MEASURE_PICKS = 16;
export const addPick = (picks, pick) => (picks.length >= MAX_MEASURE_PICKS ? [pick] : [...picks, pick]);

const trim = (value, digits = 4) => (Number.isFinite(value) ? Number(value.toPrecision(digits)).toString() : '');

/** One value as text: lengths, areas and volumes in the display unit, points and directions as three numbers. */
export function formatValue(value, unit, units = 'mm', decimals = 2) {
  if (value === null || value === undefined || value === '') return unit === '' ? '' : '–';
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) {
    if (unit === 'point' || unit === 'vector' || unit === 'm') return `${value.map(v => formatLength(v, units, decimals).replace(/ \S+$/, '')).join(', ')} ${units}`;
    if (unit === 'direction') return value.map(v => trim(v, 4)).join(', ');
    return value.map(v => (typeof v === 'number' ? trim(v, 5) : String(v))).join(', ') + (unit === 'mm4' ? ' mm⁴' : '');
  }
  if (typeof value !== 'number') return String(value);
  switch (unit) {
    case 'm': return formatLength(value, units, decimals);
    case 'm2': return formatArea(value, units, decimals);
    case 'm3': return formatVolume(value, units, decimals);
    case 'deg': return `${trim(value, 5)}°`;
    case 'kg': return `${trim(value, 6)} kg`;
    case 'mm4': return `${trim(value, 6)} mm⁴`;
    case '': return Number.isInteger(value) ? String(value) : trim(value, 6);
    default: return `${trim(value, 5)} ${unit}`;
  }
}

/** The unit of a table column from its name: *_m metres, *_m2, *_m3, *_deg, *_kg; others as plain numbers. */
export function columnUnit(column) {
  const found = /_(m|m2|m3|deg|kg)$/.exec(column);
  if (found) return found[1];
  if (column === 'principal_moments') return 'kg m2';
  if (column === 'radii_of_gyration_m') return 'm';
  return '';
}

export const columnLabel = column => column.replace(/_(m|m2|m3|deg|kg)$/, '').replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase());

/** Audit REV-024: a result as CSV text (the summary, then the rows), numbers in SI as the server sent them, with the unit in the header. */
export function resultCsv(result) {
  const cell = value => { const text = value == null ? '' : Array.isArray(value) ? value.join(' ') : typeof value === 'object' ? JSON.stringify(value) : String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text; };
  const lines = [`${cell(result?.title || 'Result')}`];
  for (const [label, value, unit] of result?.summary || []) lines.push([cell(label), cell(value), cell(unit)].join(','));
  const rows = result?.rows || result?.checks || [];
  if (rows.length) {
    const columns = [...new Set(rows.flatMap(row => Object.keys(row)))].filter(column => !['points_m', 'lines_m', 'reach_m'].includes(column));
    lines.push('', columns.map(cell).join(','));
    for (const row of rows) lines.push(columns.map(column => cell(row[column])).join(','));
  }
  return lines.join('\n') + '\n';
}

/** Audit REV-024: the same as a tab-separated table, for pasting into a spreadsheet or a document. */
export const resultTsv = result => resultCsv(result).split('\n').map(line => line.replace(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/g, '\t').replace(/"/g, '')).join('\n');
