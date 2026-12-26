// The pure part of the checks in MoreChecks.jsx: tolerance stack rows as they are typed, the bar that shows a stack's result, and the values a person
// can watch. Tested in ui/test-more-checks.mjs.

const number = text => { const value = Number(String(text ?? '').trim().replace(',', '.')); return String(text ?? '').trim() !== '' && Number.isFinite(value) ? value : null; };

// What the server reads as text (tolerance_stack.row_band): a fit class, hole and shaft play, a position tolerance, a tilt, two limits.
const CLASS = /^[A-Z]{1,2}\s?\d{1,2}(\s*\/\s*[a-z]{1,2}\s?\d{1,2})?$|^[a-z]{1,2}\s?\d{1,2}$/, ZONE = /^(?:position|pos|⌖)\s*(\d*\.?\d+)$/i, TILT = /^tilt\s*(\d*\.?\d+)\s*(?:deg|°)?$/i;

/** A tolerance as typed: nothing (the model's own), "0.1" (plus or minus), "+0.2 -0.1" or "+0.2/-0.1", an ISO 2768 class ("m", "iso m", "ISO 2768-m"), an ISO 286 class
 *  (H7, g6), the play of a hole and a shaft (H7/g6), "position 0.2" or "tilt 0.5". `scale`: metres per typed unit. */
export function readTolerance(text, scale) {
  const words = String(text ?? '').trim().replace(/,/g, '.');
  if (!words) return {};
  if (CLASS.test(words) || TILT.test(words)) return { tolerance: words };
  const zone = ZONE.exec(words);
  if (zone) return { tolerance: `position ${Number((Number(zone[1]) * scale * 1000).toPrecision(9))}` };      // the server reads millimetres
  const iso = /^(?:iso\s*(?:2768\s*-?\s*)?)?([fmcv])$/i.exec(words);
  if (iso) return { iso: iso[1].toLowerCase() };
  const both = /^(?:±|\+\/-)?\s*(\d*\.?\d+)$/.exec(words);
  if (both) return { plus_m: Number(both[1]) * scale, minus_m: Number(both[1]) * scale };
  const pair = /^\+\s*(\d*\.?\d+)\s*\/?\s*[-−]\s*(\d*\.?\d+)$/.exec(words);
  return pair ? { plus_m: Number(pair[1]) * scale, minus_m: Number(pair[2]) * scale } : null;
}

const tidy = value => String(Number(value.toPrecision(9)));
/** The same, back to text. */
export const toleranceText = (row, scale) => (row.tolerance ? row.tolerance.replace(/^(position) ([\d.]+)$/, (all, word, mm) => `${word} ${tidy(Number(mm) / 1000 / scale)}`) : row.own ? '' : row.iso ? `ISO ${row.iso}` : row.plus_m === row.minus_m ? (row.plus_m ? tidy(row.plus_m / scale) : '') : `+${tidy(row.plus_m / scale)} -${tidy(row.minus_m / scale)}`);

export const blankStack = () => ({ name: '', low: '', high: '', rows: [{ adds: true, name: '', size: '', tolerance: '' }, { adds: false, name: '', size: '', tolerance: '' }] });

/** A saved stack as the form holds it (text, in the document's unit). */
export const stackForm = (stack, scale) => ({ name: stack.name, low: stack.low_m == null ? '' : tidy(stack.low_m / scale), high: stack.high_m == null ? '' : tidy(stack.high_m / scale),
  rows: stack.rows.map(row => ({ adds: row.adds, name: row.name, size: row.parameter || tidy(row.size_m / scale), tolerance: toleranceText(row, scale) })) });

/** The form as the server reads it: { stack } when every row can be read, else { problem } (a row still empty is left out). */
export function stackOf(form, parameters, scale) {
  const names = new Set(parameters.map(item => item.name)), rows = [];
  for (const [index, row] of form.rows.entries()) {
    const size = String(row.size ?? '').trim();
    if (!size) { if (row.tolerance || row.name) return { problem: `Row ${index + 1} has no size yet.` }; continue; }
    const tolerance = readTolerance(row.tolerance, scale), value = number(size);
    if (!tolerance) return { problem: `Row ${index + 1}: write the tolerance as 0.1, +0.2 -0.1, ISO m, H7 or H7/g6.` };
    if (names.has(size)) rows.push({ name: row.name.trim(), adds: row.adds, parameter: size, ...tolerance });
    else if (value !== null && value >= 0) rows.push({ name: row.name.trim(), adds: row.adds, size_m: value * scale, ...tolerance });
    else return { problem: `Row ${index + 1}: the size is a number or a length parameter of the model.` };
  }
  if (!rows.length) return { problem: '' };
  const low = number(form.low), high = number(form.high);
  return { stack: { name: form.name.trim() || 'Stack', rows, ...(low !== null ? { low_m: low * scale } : {}), ...(high !== null ? { high_m: high * scale } : {}) } };
}

/** Where things stand on the result bar, as percent from its left end: { limit: [a, b], worst: [a, b], likely: [a, b], nominal, zero }. */
export function stackBar(found) {
  const marks = [...found.worst_m, ...[found.low_m, found.high_m].filter(value => value != null)], low = Math.min(...marks), high = Math.max(...marks);
  const pad = (high - low || Math.abs(high) || 1) * 0.08, start = low - pad, span = high - low + 2 * pad, at = value => (value - start) / span * 100;
  return { limit: found.low_m == null && found.high_m == null ? null : [found.low_m == null ? 0 : at(found.low_m), found.high_m == null ? 100 : at(found.high_m)], worst: found.worst_m.map(at), likely: found.statistical_m.map(at),
    nominal: at(found.nominal_m), zero: start < 0 && start + span > 0 ? at(0) : null };
}

// ---- watched values ---------------------------------------------------------------------------------------------------------------------------------
// The ones a person asks for most, first and in plain words; every other number the Studio can measure comes after them.
export const COMMON = [['geometry.mass', 'mass', 'Mass'], ['geometry.mass', 'size_x', 'Size along X'], ['geometry.mass', 'size_y', 'Size along Y'], ['geometry.mass', 'size_z', 'Size along Z'], ['geometry.mass', 'volume', 'Volume'],
  ['geometry.gap', 'gap', 'Gap between two parts'], ['geometry.wall', 'thinnest_wall', 'Thinnest wall'], ['surface.joints', 'near_creases', 'Creases that should be smooth'], ['surface.draft', 'undercut_area', 'Undercut area'], ['geometry.interference', 'interference_count', 'Open overlaps (accepted pairs not counted)'], ['assembly.holes', 'misaligned_holes', 'Holes out of line'],
  ['tolerance.stack', 'stack_worst_min', 'Smallest result of a tolerance stack'], ['tolerance.stack', 'stack_worst_max', 'Largest result of a tolerance stack'], ['section.properties', 'section_modulus', 'Section modulus'],
  ['print.check', 'support_area', 'Area that needs print support'], ['geometry.stability', 'tip_angle', 'Angle before it tips over'], ['model.parameter', 'value', 'A parameter']];

const sentence = text => { const words = String(text).replace(/_/g, ' '); return words.charAt(0).toUpperCase() + words.slice(1); };
/** [[group, [{ key, label, evaluator, output }]]] of everything that can be watched. */
export function watchChoices(known) {
  const byId = new Map(known.map(item => [item.id, item])), pick = (id, quantity) => byId.get(id)?.outputs.find(output => output.quantity === quantity), taken = new Set();
  const first = COMMON.filter(([id, quantity]) => pick(id, quantity)).map(([id, quantity, label]) => { taken.add(`${id}|${quantity}`); return { key: `${id}|${quantity}`, label, evaluator: byId.get(id), output: pick(id, quantity) }; });
  const rest = known.map(item => [item.label, item.outputs.filter(output => output.kind !== 'text' && !taken.has(`${item.id}|${output.quantity}`))
    .map(output => ({ key: `${item.id}|${output.quantity}`, label: output.description || sentence(output.quantity), evaluator: item, output }))]);
  return [['Often watched', first], ...rest.filter(([, list]) => list.length)];
}

/** How many of the document's units make one of the unit a value is kept in: 1000 for m shown in mm. Only lengths, areas and volumes follow the document. */
export const shownFactor = (unit, scale) => ({ m: 1 / scale, m2: 1 / scale ** 2, m3: 1 / scale ** 3 }[unit] ?? 1);
export const shownUnit = (unit, units) => ({ m: units, m2: `${units}²`, m3: `${units}³`, count: '', deg: '°' }[unit] ?? unit);

/** The watch form as the server keeps it, or { problem }. */
export function watchOf(form, choice, path, scale) {
  if (!choice) return { problem: 'Choose what to watch.' };
  const missing = Object.entries(choice.evaluator.args || {}).find(([name, spec]) => !('default' in spec) && !String(form.args?.[name] ?? '').trim());
  if (missing) return { problem: `Say which ${missing[0] === 'a' ? 'first part' : missing[0] === 'b' ? 'second part' : missing[0]}.` };
  const args = {};
  for (const [name, spec] of Object.entries(choice.evaluator.args || {})) {
    const text = String(form.args?.[name] ?? '').trim();
    if (!text) continue;
    if (spec.type === 'text') args[name] = text;
    else if (spec.type === 'bool') args[name] = text === 'true';
    else if (number(text) === null) return { problem: `${sentence(name)} is a number.` };
    else args[name] = number(text);
  }
  const row = { file: path, name: String(form.name || '').trim() || choice.label, evaluator: choice.evaluator.id, quantity: choice.output.quantity, args };
  if (choice.output.kind === 'bool') return { row: { ...row, wanted: form.wanted !== 'no' } };
  const low = number(form.low), high = number(form.high), factor = shownFactor(choice.output.unit, scale);
  if ((String(form.low ?? '').trim() && low === null) || (String(form.high ?? '').trim() && high === null)) return { problem: 'A limit is a number.' };
  return { row: { ...row, ...(low !== null ? { low: low / factor } : {}), ...(high !== null ? { high: high / factor } : {}) } };
}

/** A watched row as the form holds it, to change it. */
export const watchForm = (row, scale) => { const factor = shownFactor(row.unit, scale); return { key: `${row.evaluator}|${row.quantity}`, name: row.name, args: Object.fromEntries(Object.entries(row.args || {}).map(([name, value]) => [name, String(value)])),
  low: row.low == null ? '' : tidy(row.low * factor), high: row.high == null ? '' : tidy(row.high * factor), wanted: row.wanted === false ? 'no' : 'yes' }; };

export const outside = row => ['low', 'high', 'wrong'].includes(row.state);
/** The names that left their range since the last measuring (they were in it, or were not measured before). */
export const newlyOutside = (before, now) => now.filter(row => outside(row) && before && !before.some(old => old.name === row.name && outside(old))).map(row => row.name);

// The rows that count as exact: with none said, a chain without tolerances looked as if it always came out the same (DM-139).
export function exactRows(rows) {
  const names = rows.map((row, index) => (row.plus_m || row.minus_m ? '' : row.name || `row ${index + 1}`)).filter(Boolean);
  return names.length ? `No tolerance for ${names.join(', ')}: counted as exact. Type one.` : '';
}
