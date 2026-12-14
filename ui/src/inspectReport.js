// Turns the server's analysis report and bill-of-materials CSV into rows the Inspect dialog shows, using the
// display units from Preferences. Pure formatting: the numbers come from the kernel.
import { dualSuffix, formatLength, formatSize, formatVolume, lengthLabel } from './format.js';
import { formatAngleIn, formatMass } from './documentSettings.js';

// Rows of [label, value] for the Properties tab. `display` ({ dual, fractions }, from Preferences): the second unit after each length and
// inch fractions, as the labels show them (Round 3 PF-062); the same for the other tabs below.
export function propertyRows(report, units = 'mm', decimals = 2, massUnit = 'kg', display = null) {
  const kg = value => formatMass(value, massUnit);   // the file's mass unit (Document Settings), kg by default
  const mass = report?.mass_properties;
  if (!mass) return [];
  const bounds = mass.bounds_m;
  const size = bounds ? [bounds[3] - bounds[0], bounds[4] - bounds[1], bounds[5] - bounds[2]] : null;
  const point = value => Array.isArray(value) ? value.map(v => formatLength(v, units, decimals).replace(/ \w+$/, '')).join(', ') + ` ${units}` + dualSuffix(value, units, decimals, display) : '';
  const rows = [
    ['Parts', String(mass.parts)],
    ['Volume', formatVolume(mass.total_volume_m3, units, decimals)],
    ['Size (x × y × z)', size ? formatSize(size, units, decimals) + dualSuffix(size, units, decimals, display, ' × ') : ''],
    ['Bounding box min', bounds ? point(bounds.slice(0, 3)) : ''],
    ['Bounding box max', bounds ? point(bounds.slice(3)) : ''],
    ['Centre of volume', point(mass.centre_of_volume_m)],
  ];
  if (mass.total_mass_kg) rows.push(['Mass', kg(mass.total_mass_kg)], ['Centre of mass', point(mass.centre_of_mass_m)]);
  for (const [name, row] of Object.entries(mass.by_material || {})) rows.push([`Material: ${name}`, `${kg(row.mass_kg)} · ${formatVolume(row.volume_m3, units, decimals)}`.replace(/^ · /, '')]);
  return rows;
}

export const propertyNotes = report => [
  report?.mass_properties?.parts_without_material ? `${report.mass_properties.parts_without_material} part(s) have no material, so they are left out of mass. Assign one with Material.` : '',
  ...(report?.warnings || []),
  ...(report?.skipped?.length ? [`Not analysed (no exact shape): ${report.skipped.join(', ')}`] : []),
].filter(Boolean);

// Overlaps and too-close pairs as table rows.
export function interferenceRows(report, units = 'mm', decimals = 2, display = null) {
  const data = report?.interference;
  if (!data) return { rows: [], summary: '' };
  const rows = [
    ...(data.interferences || []).map(row => ({ a: row.a, b: row.b, kind: 'Overlap', amount: row.unmeasured ? 'volume not measured' : formatVolume(row.overlap_m3, units, decimals) })),
    ...(data.too_close || []).map(row => ({ a: row.a, b: row.b, kind: 'Too close', amount: lengthLabel(row.distance_m, units, decimals, display) })),
  ];
  const checked = `${data.pairs_checked} of ${data.candidate_pairs} candidate pair(s) checked${data.truncated ? ' (stopped early: very many parts)' : ''}`;
  return { rows, summary: rows.length ? `${rows.length} problem(s) found; ${checked}.` : `No interference; ${checked}.` };
}

/** The export query of the interference check (P15): the clearance and same-group switch as before, and only when set the parts to check
 * (`only`: body ids), the pairs to leave out (`exclude`: [[a, b], ...], by name) and the time budget in seconds. */
// `clearance` is typed in the document's length unit; `unitScale` is that unit in metres (0.001 for mm), the server's unit (audit AS-007: the box said m).
export function interferenceQuery({ clearance = 0, unitScale = 1, sameGroup = false, only = [], exclude = [], budget = 0 } = {}) {
  const query = { clearance: String(Number((Math.max(0, Number(clearance) || 0) * unitScale).toPrecision(12))), sameGroup: sameGroup ? 'check' : 'ignore' };
  if (only.length) query.only = only.join(',');
  if (exclude.length) query.exclude = JSON.stringify(exclude);
  if (Number(budget) > 0) query.budget = String(Number(budget));
  return query;
}

/** The export query of the bill of materials: levels (parts | top | indented) and group by (part | material | none), sent only when not the default;
 * columns, the columns kept (the column chooser, audit AS-023), only when some are left out. */
export function bomQuery({ levels = 'parts', groupby = 'part', columns = null } = {}) {
  return { ...(levels !== 'parts' ? { levels } : {}), ...(groupby !== 'part' ? { groupby } : {}), ...(columns?.length ? { columns: columns.join(',') } : {}) };
}

/** The bill of materials with the hidden columns left out (item always stays): { header, rows, notes }. */
export function shownBom(bom, hidden = []) {
  if (!bom || !hidden.length) return bom;
  const keep = bom.header.map((name, at) => (name === 'item' || !hidden.includes(name) ? at : -1)).filter(at => at >= 0);
  return { ...bom, header: keep.map(at => bom.header[at]), rows: bom.rows.map(row => keep.map(at => row[at])) };
}

/** The excluded pairs after "skip" on a result row, or "check again" when the pair is skipped already. */
export function toggledPair(exclude, a, b) {
  const key = pair => [...pair].map(String).sort().join('\u0000');
  return exclude.some(pair => key(pair) === key([a, b])) ? exclude.filter(pair => key(pair) !== key([a, b])) : [...exclude, [a, b]];
}

// A small CSV reader for the bill of materials: quoted fields, and `#` note lines kept apart.
export function parseCsv(text) {
  const rows = [], notes = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    if (!line.trim()) continue;
    if (line.startsWith('#')) { notes.push(line.replace(/^#\s*/, '')); continue; }
    const cells = []; let cell = '', quoted = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (quoted) { if (ch === '"' && line[i + 1] === '"') { cell += '"'; i++; } else if (ch === '"') quoted = false; else cell += ch; }
      else if (ch === '"') quoted = true; else if (ch === ',') { cells.push(cell); cell = ''; } else cell += ch;
    }
    cells.push(cell);
    rows.push(cells);
  }
  return { header: rows[0] || [], rows: rows.slice(1), notes };
}

// The inertia matrix (kg m2, about the centre of mass, model axes) as three rows of text, or [] when there is no mass.
export const inertiaRows = report => (report?.mass_properties?.inertia_kg_m2 || []).map(row => row.map(value => Number(value.toPrecision(5)).toString()));

// Everything on the Properties tab as plain text, for the clipboard.
export function propertiesText(rows, inertia) {
  const lines = rows.map(([label, value]) => `${label}\t${value}`);
  if (inertia.length) lines.push('Inertia matrix (kg m2, about the centre of mass)', ...inertia.map(row => row.join('\t')));
  return lines.join('\n');
}

// ---- Stability tab: the words and the drawing's numbers for a /stability report ----

/** Which side of the footprint an edge is on, from the direction pointing away from the footprint's middle: '+X side', '-Y side', ... */
export function edgeSide(report) {
  const edge = report?.critical_edge, footprint = report?.footprint;
  if (!edge || !footprint?.length) return '';
  const cx = footprint.reduce((s, p) => s + p[0], 0) / footprint.length, cy = footprint.reduce((s, p) => s + p[1], 0) / footprint.length;
  const mx = (edge[0][0] + edge[1][0]) / 2 - cx, my = (edge[0][1] + edge[1][1]) / 2 - cy;
  return Math.abs(mx) >= Math.abs(my) ? `${mx >= 0 ? '+' : '-'}X side` : `${my >= 0 ? '+' : '-'}Y side`;
}

/** One plain sentence on whether it stands, and how far it would have to tilt to tip. */
export function stabilityVerdict(report, units = 'mm', decimals = 1, angleUnit = 'deg', display = null) {
  if (!report) return '';
  if (report.supported === false) return report.reason || 'Nothing keeps it upright.';
  const length = value => lengthLabel(Math.abs(value), units, decimals, display);
  if (!report.inside) return `It falls over: the centre of mass is ${length(report.margin_m)} outside the footprint, past the ${edgeSide(report)}.`;
  return `It stands. It would start to tip at about ${angleUnit === 'rad' ? formatAngleIn(report.tip_angle_deg, 'rad') : `${Math.round(report.tip_angle_deg)}°`} of tilt over the ${edgeSide(report)}: the centre of mass is ${length(report.height_of_centre_m)} above the ground and ${length(report.margin_m)} inside the footprint.`;
}

/** Rows of [label, value] for the Stability tab. */
export function stabilityRows(report, units = 'mm', decimals = 1, angleUnit = 'deg', massUnit = 'kg', display = null) {
  if (!report) return [];
  const rows = [['Mass', report.by_mass ? formatMass(report.mass_kg, massUnit) : 'no materials assigned']];
  if (report.centre_of_mass_m) rows.push([report.by_mass ? 'Centre of mass' : 'Centre of volume', report.centre_of_mass_m.map(v => formatLength(v, units, decimals).replace(/ \w+$/, '')).join(', ') + ` ${units}` + dualSuffix(report.centre_of_mass_m, units, decimals, display)]);
  if (report.supported !== false) {
    rows.push(['Footprint', `${report.footprint.length} points · ${report.contact_points} touching the ground`], ['Margin to the nearest edge', lengthLabel(report.margin_m, units, decimals, display)], ['Tips at', report.inside ? formatAngleIn(report.tip_angle_deg, angleUnit, 1) : 'already tipping']);
  }
  return rows;
}

/** The footprint, centre of mass and weakest edge scaled into an SVG box (y flipped so +Y is up on screen). */
export function stabilityDrawing(report, size = 240, pad = 22) {
  if (!report?.footprint?.length) return null;
  const com = report.centre_of_mass_m, points = [...report.footprint, [com[0], com[1]]];
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const scale = (size - 2 * pad) / (Math.max(x1 - x0, y1 - y0) || 1);
  const place = ([x, y]) => [Number((pad + (x - x0) * scale + ((size - 2 * pad) - (x1 - x0) * scale) / 2).toFixed(2)), Number((size - pad - (y - y0) * scale - ((size - 2 * pad) - (y1 - y0) * scale) / 2).toFixed(2))];
  return { size, polygon: report.footprint.map(place), centre: place([com[0], com[1]]), critical: report.critical_edge ? report.critical_edge.map(place) : null };
}
