// The values a parameter sweep runs: From and To may carry a unit ("100 mm", "0.1 m", "45 deg"); a bare number is in the unit of the parameter's own
// default (the server writes each value in that unit). Returns { values } as the strings the server accepts, or { error }.
const LENGTH = { m: 1, cm: 0.01, mm: 0.001, in: 0.0254, ft: 0.3048 };
const ANGLE = { deg: 1, '°': 1, rad: 180 / Math.PI };

export const unitOf = text => (/^\s*-?[\d.]+(?:[eE][-+]?\d+)?\s*([A-Za-z°]+)?\s*$/.exec(String(text ?? '')) || [])[1] || '';

function read(text, fallback) {
  const found = /^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([A-Za-z°]+)?\s*$/.exec(String(text ?? ''));
  return found ? { number: Number(found[1]), unit: found[2] || fallback } : null;
}

export function sweepValues(from, to, steps, defaultUnit = '') {
  const low = read(from, defaultUnit), high = read(to, defaultUnit), count = Number(steps);
  if (!low || !high) return { error: 'From and To are numbers, with a unit if you like (100 mm, 0.1 m, 45 deg).' };
  if (!Number.isInteger(count) || count < 2 || count > 41) return { error: 'Steps is a whole number from 2 to 41.' };
  const table = LENGTH[low.unit] && LENGTH[high.unit] ? LENGTH : ANGLE[low.unit] !== undefined && ANGLE[high.unit] !== undefined ? ANGLE : null;
  let unit = low.unit, a = low.number, b = high.number;
  if (low.unit !== high.unit) {
    if (!table) return { error: `From is in ${low.unit || 'no unit'} and To in ${high.unit || 'no unit'}: use the same unit.` };
    b = high.number * table[high.unit] / table[low.unit];       // To in the unit of From
  }
  const values = Array.from({ length: count }, (_, i) => `${Number((a + (b - a) * i / (count - 1)).toPrecision(6))}${unit ? ` ${unit}` : ''}`);
  return { values };
}

// A range to start a sweep from: half to one and a half times the parameter's default, in its unit ("0.002 m" -> 0.001 m to 0.003 m), so
// Run sweep works at once. The fields used to start empty with the default greyed in as a placeholder: they looked filled, and the button
// stayed off with no reason given. A zero or unreadable default gives no range ({ from: '', to: '' }).
export function sweepRange(defaultText) {
  const found = read(defaultText, '');
  if (!found || !found.number) return { from: '', to: '' };
  const text = number => `${Number(number.toPrecision(6))}${found.unit ? ` ${found.unit}` : ''}`;
  const [low, high] = [found.number * 0.5, found.number * 1.5].sort((a, b) => a - b);
  if (/^\s*-?\d+\s*$/.test(String(defaultText))) return { from: String(Math.round(low)), to: String(Math.round(high)) };   // a count stays whole
  return { from: text(low), to: text(high) };
}

// What a sweep chart can plot against the swept value, from the rows the Studio returns (volume m³, size m, mass kg). `scale` turns the
// stored SI number into the unit shown. Mass only when the model has a material.
export const SWEEP_MEASURES = [
  { id: 'volume', label: 'Volume', unit: 'cm³', scale: 1e6, of: row => row.volume },
  { id: 'mass', label: 'Mass', unit: 'g', scale: 1e3, of: row => row.mass },
  { id: 'length', label: 'Length (x)', unit: 'mm', scale: 1e3, of: row => row.size?.[0] },
  { id: 'width', label: 'Width (y)', unit: 'mm', scale: 1e3, of: row => row.size?.[1] },
  { id: 'height', label: 'Height (z)', unit: 'mm', scale: 1e3, of: row => row.size?.[2] },
];

// The measures this result has a number for in at least one row that built.
export const sweepMeasures = rows => SWEEP_MEASURES.filter(measure => (rows || []).some(row => row.ok && Number.isFinite(measure.of(row))));

// The points of one measure: { x (the swept number), y (in the measure's unit, or null where the model did not build), ok, value }.
export function sweepSeries(rows, measureId) {
  const measure = SWEEP_MEASURES.find(item => item.id === measureId);
  if (!measure) return [];
  return (rows || []).map(row => {
    const x = read(row.value, '')?.number;
    const raw = row.ok ? measure.of(row) : undefined;
    return { x, y: Number.isFinite(raw) ? Number((raw * measure.scale).toPrecision(6)) : null, ok: Boolean(row.ok), value: row.value };
  }).filter(point => Number.isFinite(point.x));
}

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
export function compareRows(sets) {
  const built = (sets || []).filter(set => set.ok);
  return SWEEP_MEASURES.filter(measure => built.some(set => Number.isFinite(measure.of(set)))).map(measure => {
    const cells = (sets || []).map(set => (set.ok && Number.isFinite(measure.of(set)) ? Number((measure.of(set) * measure.scale).toPrecision(4)) : ''));
    return { id: measure.id, label: `${measure.label} (${measure.unit})`, cells, differs: new Set(cells.map(String)).size > 1 };
  });
}
