// The values a parameter sweep runs: From and To may carry a unit ("100 mm", "0.1 m", "45 deg"); a bare number is in the unit of the parameter's own
// default (the server writes each value in that unit). Returns { values } as the strings the server accepts, or { error }.
import { formatSize, formatVolume } from './format.js';

const LENGTH = { m: 1, cm: 0.01, mm: 0.001, in: 0.0254, ft: 0.3048 };
const ANGLE = { deg: 1, '°': 1, rad: 180 / Math.PI };
const MASS = { g: 1000, kg: 1, lb: 1 / 0.45359237 };
// A mass in kg in the file's mass unit, four significant figures (as documentSettings.formatMass, which a pure module cannot import).
const formatMass = (kg, unit = 'kg') => `${Number((kg * (MASS[unit] || 1)).toPrecision(4))} ${MASS[unit] ? unit : 'kg'}`;

export const unitOf = text => (/^\s*-?[\d.]+(?:[eE][-+]?\d+)?\s*([A-Za-z°]+)?\s*$/.exec(String(text ?? '')) || [])[1] || '';

function read(text, fallback) {
  const found = /^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([A-Za-z°]+)?\s*$/.exec(String(text ?? ''));
  return found ? { number: Number(found[1]), unit: found[2] || fallback } : null;
}

// MT has no ° token: "10°" is written "10 deg" (a ° used to reach the server and fail every value, audit EXP-004).
const mtUnit = unit => (unit === '°' ? 'deg' : unit);

// `integer`: the parameter is an Integer, so every value is a whole number and each comes once (2 to 6 in 6 steps used to give 2.8, 3.6 ...
// which the model refuses, EXP-003); `note` then says how many there are. Values that print the same are kept once (EXP-010).
export function sweepValues(from, to, steps, defaultUnit = '', { integer = false } = {}) {
  const low = read(from, defaultUnit), high = read(to, defaultUnit), count = Number(steps);
  if (!low || !high) return { error: 'From and To are numbers, with a unit if you like (100 mm, 0.1 m, 45 deg).' };
  if (!Number.isInteger(count) || count < 2 || count > 41) return { error: 'Steps is a whole number from 2 to 41.' };
  const table = LENGTH[low.unit] && LENGTH[high.unit] ? LENGTH : ANGLE[low.unit] !== undefined && ANGLE[high.unit] !== undefined ? ANGLE : null;
  const unit = mtUnit(low.unit);
  let a = low.number, b = high.number;
  if (low.unit !== high.unit && mtUnit(low.unit) !== mtUnit(high.unit)) {
    if (!table) return { error: `From is in ${low.unit || 'no unit'} and To in ${high.unit || 'no unit'}: use the same unit.` };
    b = high.number * table[high.unit] / table[low.unit];       // To in the unit of From
  }
  const numbers = Array.from({ length: count }, (_, i) => a + (b - a) * i / (count - 1));
  const texts = numbers.map(n => `${integer ? Math.round(n) : Number(n.toPrecision(6))}${unit ? ` ${unit}` : ''}`);
  const values = [...new Set(texts)];
  if (integer && values.length < count) return { values, note: `${values.length} whole numbers from ${values[0]} to ${values[values.length - 1]}` };
  return values.length < count ? { values, note: `${values.length} different values: the range is too narrow for ${count}` } : { values };
}

// A range to start a sweep from: half to one and a half times the parameter's default, in its unit ("0.002 m" -> 0.001 m to 0.003 m), kept
// inside the parameter's domain when it has one ({ domain: ['1 mm', '100 mm'] } from the server), so Run sweep works at once. A default of 0
// (every joint angle, an offset) starts on the domain, or on a span around 0 in its unit (EXP-005: it used to start empty, Run greyed with no
// reason). A count stays whole. { from: '', to: '' } only when the default cannot be read at all (an expression).
const ZERO_SPAN = { deg: [-45, 45], rad: [-0.785, 0.785], mm: [0, 100], cm: [0, 10], m: [0, 0.1], in: [0, 4], ft: [0, 0.33], '': [0, 10] };
export function sweepRange(defaultText, { domain = null, type = '' } = {}) {
  const found = read(defaultText, '');
  if (!found) return { from: '', to: '' };
  const whole = type === 'Integer' || /^\s*-?\d+\s*$/.test(String(defaultText));
  const unit = found.unit;
  const text = number => `${whole ? Math.round(number) : Number(number.toPrecision(6))}${unit ? ` ${mtUnit(unit)}` : ''}`;
  const limits = Array.isArray(domain) && domain.length === 2 ? domain.map(item => inUnit(item, unit)) : null;
  let [low, high] = found.number ? [found.number * 0.5, found.number * 1.5].sort((x, y) => x - y)
    : limits && limits.every(Number.isFinite) ? limits : (ZERO_SPAN[unit] || ZERO_SPAN[mtUnit(unit)] || [-1, 1]);
  if (limits && limits.every(Number.isFinite)) { low = Math.max(low, Math.min(...limits)); high = Math.min(high, Math.max(...limits)); }
  if (!(high > low)) return { from: '', to: '' };
  return { from: text(low), to: text(high) };
}

// A domain end ("1 mm", "-360 deg", "12") as a number in `unit`, or NaN.
function inUnit(text, unit) {
  const found = read(text, unit);
  if (!found) return NaN;
  if (found.unit === unit || mtUnit(found.unit) === mtUnit(unit)) return found.number;
  const table = LENGTH[found.unit] && LENGTH[unit] ? LENGTH : ANGLE[found.unit] !== undefined && ANGLE[unit] !== undefined ? ANGLE : null;
  return table ? found.number * table[found.unit] / table[unit] : NaN;
}

// What a sweep chart can plot against the swept value, from the rows the Studio returns (volume m³, size m, mass kg). `scale` turns the
// stored SI number into the unit shown. Mass only when the model has a material. Without `display` the old fixed units (cm³, g, mm); with
// the document's display units ({ units, mass } from useDisplayUnits) the same units the rest of the app shows (EXP-022). `extra` adds the
// evaluator outputs asked for ({ id, label, unit } from inspect.measures; the value is in row.measures[id]).
export const SWEEP_MEASURES = [
  { id: 'volume', label: 'Volume', unit: 'cm³', scale: 1e6, of: row => row.volume },
  { id: 'mass', label: 'Mass', unit: 'g', scale: 1e3, of: row => row.mass },
  { id: 'length', label: 'Length (x)', unit: 'mm', scale: 1e3, of: row => row.size?.[0] },
  { id: 'width', label: 'Width (y)', unit: 'mm', scale: 1e3, of: row => row.size?.[1] },
  { id: 'height', label: 'Height (z)', unit: 'mm', scale: 1e3, of: row => row.size?.[2] },
];
export function measureList(display = null, extra = []) {
  const added = (extra || []).map(item => ({ id: item.id, label: item.label, unit: item.unit || '', scale: 1, extra: true, of: row => row.measures?.[item.id]?.value }));
  if (!display) return [...SWEEP_MEASURES, ...added];
  const length = LENGTH[display.units] ? display.units : 'mm', mass = MASS[display.mass] ? display.mass : 'kg';
  return [
    { ...SWEEP_MEASURES[0], unit: `${length}³`, scale: 1 / LENGTH[length] ** 3 },
    { ...SWEEP_MEASURES[1], unit: mass, scale: MASS[mass] },
    ...SWEEP_MEASURES.slice(2).map(item => ({ ...item, unit: length, scale: 1 / LENGTH[length] })),
    ...added,
  ];
}

// The measures this result has a number for in at least one row that built.
export const sweepMeasures = (rows, display = null, extra = []) => measureList(display, extra).filter(measure => (rows || []).some(row => row.ok && Number.isFinite(measure.of(row))));

// The points of one measure: { x (the swept number), y (in the measure's unit, or null where the model did not build), ok, refused, value }.
export function sweepSeries(rows, measureId, display = null, extra = []) {
  const measure = measureList(display, extra).find(item => item.id === measureId);
  if (!measure) return [];
  return (rows || []).map(row => {
    const x = read(row.value, '')?.number;
    const raw = row.ok ? measure.of(row) : undefined;
    return { x, y: Number.isFinite(raw) ? Number((raw * measure.scale).toPrecision(6)) : null, ok: Boolean(row.ok), ...(row.refused ? { refused: true } : {}), value: row.value };
  }).filter(point => Number.isFinite(point.x));
}

// The figures of one variant as text, in the document's units: volume, mass ("of 3 of 7 bodies" when only some have a material, EXP-008)
// and size. One formatter for the gallery, the compare table and the sweep table, so they no longer show four different units (EXP-022).
export function figureTexts(row, display = { units: 'mm', decimals: 2, mass: 'kg' }) {
  if (!row?.ok) return [];
  const out = [], units = display?.units || 'mm', decimals = Math.min(display?.decimals ?? 2, 3);
  if (Number.isFinite(row.volume)) out.push({ id: 'volume', label: 'Volume', text: formatVolume(row.volume, units, decimals), value: row.volume });
  if (Number.isFinite(row.mass)) out.push({ id: 'mass', label: 'Mass', text: `${formatMass(row.mass, display?.mass || 'kg')}${partly(row)}`, value: row.mass });
  if (Array.isArray(row.size)) out.push({ id: 'size', label: 'Size', text: formatSize(row.size, units, decimals), value: row.size });
  return out;
}
// " (3 of 7 bodies)" when the mass leaves bodies out because they have no material, else ''.
export const partly = row => (Number.isFinite(row?.weighed) && Number.isFinite(row?.solids) && row.weighed < row.solids ? ` (${row.weighed} of ${row.solids} bodies)` : '');

// What saved configurations set, as rows to compare: every parameter value, every feature they suppress or build, every material and
// colour, one cell per configuration ('' where it leaves that one as it is). { rows: only the ones that differ, same: how many are equal }.
export function configurationRows(configs) {
  const rows = [], add = (key, label, cell) => rows.push({ key, label, cells: (configs || []).map(cell) });
  const keys = field => [...new Set((configs || []).flatMap(config => Object.keys(config?.[field] || {})))];
  keys('values').forEach(name => add(`value:${name}`, name, config => config.values?.[name] ?? ''));
  keys('features').forEach(name => add(`feature:${name}`, `${name} (feature)`, config => (name in (config.features || {}) ? (config.features[name] ? 'suppressed' : 'built') : '')));
  keys('materials').forEach(name => add(`material:${name}`, `${name} material`, config => config.materials?.[name] ?? ''));
  keys('appearances').forEach(name => add(`appearance:${name}`, `${name} colour`, config => config.appearances?.[name] ?? ''));
  const differing = rows.filter(row => new Set(row.cells.map(String)).size > 1);
  return { rows: differing, same: rows.length - differing.length };
}

// The figures of saved configurations side by side: one row per measure that any of them has, one cell per configuration ('' where it
// did not build), and `differs` where the cells are not all the same.
export function compareRows(sets, display = null, extra = []) {
  const built = (sets || []).filter(set => set.ok);
  return measureList(display, extra).filter(measure => built.some(set => Number.isFinite(measure.of(set)))).map(measure => {
    const cells = (sets || []).map(set => (set.ok && Number.isFinite(measure.of(set)) ? Number((measure.of(set) * measure.scale).toPrecision(4)) : ''));
    const note = measure.id === 'mass' ? partly(built.find(set => partly(set)) || {}) : '';
    return { id: measure.id, label: `${measure.label} (${measure.unit})${note}`, cells, differs: new Set(cells.map(String)).size > 1 };
  });
}

// Rows of a sweep or sets of a compare as CSV (EXP-055): the swept value or name, whether it built, and every measure in the units shown.
export function resultCsv(items, keyLabel, display = null, extra = []) {
  const measures = measureList(display, extra).filter(measure => (items || []).some(item => item.ok && Number.isFinite(measure.of(item))));
  const cell = text => (/[",\n]/.test(String(text)) ? `"${String(text).replace(/"/g, '""')}"` : String(text));
  const head = [keyLabel, 'result', ...measures.map(measure => `${measure.label} (${measure.unit})`), 'note'];
  const lines = (items || []).map(item => [item.value ?? item.name, item.ok ? 'builds' : item.refused ? 'refused' : 'fails',
    ...measures.map(measure => (item.ok && Number.isFinite(measure.of(item)) ? Number((measure.of(item) * measure.scale).toPrecision(6)) : '')),
    item.ok ? (item.warnings || []).join('; ') : item.error || '']);
  return [head, ...lines].map(line => line.map(cell).join(',')).join('\n') + '\n';
}

// Sweep > "To a study" (audit EXP-070): what Optimise needs to make the sweep a study, { path, parameter, from, to, steps } with the numbers in
// the parameter's own unit (the Optimise session's event mt-optimise-from-sweep, 2026-12-18), or null when From/To are not plain numbers in that unit.
export function studyFromSweep(path, sweep, row) {
  const unit = mtUnitOf(unitOf(row?.default));
  const number = text => { const found = /^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([A-Za-z°]+)?\s*$/.exec(String(text ?? '')); return found && (!found[2] || mtUnitOf(found[2]) === unit) ? Number(found[1]) : NaN; };
  const from = number(sweep?.from), to = number(sweep?.to), steps = Number(sweep?.steps);
  if (!path || !sweep?.parameter || !Number.isFinite(from) || !Number.isFinite(to) || from === to || !Number.isInteger(steps) || steps < 2) return null;
  return { path, parameter: sweep.parameter, from: Math.min(from, to), to: Math.max(from, to), steps };
}
const mtUnitOf = unit => (unit === '°' ? 'deg' : unit || '');

// The Brief on a sweep, gallery or compare (EXP-052): `limits` from inspect.brief_limits ({ id, title, measure, op, limit, limit_high, unit }).
// The requirements an item breaks (empty when it meets them or was not measured for them), the lines a chart draws, and the measures to ask for.
export function briefBroken(item, limits = []) {
  if (!item?.ok) return [];
  return (limits || []).filter(limit => {
    const value = item.measures?.[limit.measure]?.value;
    if (!Number.isFinite(value)) return false;
    const { op, limit: low, limit_high: high } = limit;
    return !(op === '<=' ? value <= low : op === '<' ? value < low : op === '>=' ? value >= low : op === '>' ? value > low
      : op === 'between' ? value >= low && value <= high : op === '==' ? Math.abs(value - low) <= Math.abs(limit.tolerance || 0) + 1e-12 : true);
  });
}
// A Brief mass in kg is also drawn on the built-in Mass plot, in the file's mass unit (`display.mass`).
export const briefLines = (limits = [], display = null) => (limits || []).flatMap(limit => {
  const lines = [{ measure: limit.measure, y: limit.limit, label: `${limit.id} ${limit.op === 'between' ? '≥' : limit.op} ${limit.limit}` },
    ...(limit.op === 'between' ? [{ measure: limit.measure, y: limit.limit_high, label: `${limit.id} ≤ ${limit.limit_high}` }] : [])];
  if (limit.measure !== 'geometry.mass:mass' || (limit.unit && limit.unit !== 'kg')) return lines;
  const scale = display ? MASS[display.mass] || 1 : 1e3;
  return [...lines, ...lines.map(line => ({ ...line, measure: 'mass', y: line.y * scale }))];
});
// The extra measures with the Brief's ones added (each once, at most 6 in all: what the server measures in one build).
export function withBriefMeasures(extra = [], limits = [], known = []) {
  const out = [...extra];
  for (const limit of limits || []) {
    if (out.length >= 6 || out.some(item => item.id === limit.measure)) continue;
    const found = (known || []).find(item => item.id === limit.measure);
    out.push({ id: limit.measure, label: found?.label || limit.title || limit.measure, unit: limit.unit || found?.unit || '' });
  }
  return out;
}
