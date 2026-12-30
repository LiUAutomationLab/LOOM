// Simulation > Dynamics > Impact: the sums behind the panel (ImpactPanel.jsx). The server sends the outside of the mesh once, and for each picture how far it bends and its stress, packed as small
// whole numbers (mtstudio/studio/impact.py). Everything is in metres and MPa here.
import { stressLegend, stressText } from '../simulation/frameCheckModel.js';
import { t } from '../i18n/index.js';

const bytes = text => Uint8Array.from(atob(text), letter => letter.charCodeAt(0));
const as = (Kind, text) => { const raw = bytes(text); return new Kind(raw.buffer, 0, raw.byteLength / Kind.BYTES_PER_ELEMENT); };

/** The packed playback as typed arrays. */
export function unpack(playback) {
  return { ...playback, faces: as(Uint32Array, playback.faces), rest: as(Float32Array, playback.rest), bent: as(Int16Array, playback.bent), values: as(Uint16Array, playback.values), most: as(Uint16Array, playback.most) };
}

/** The surface at one picture (null: at rest, with the most stress each place reached): what the 3D view draws. `apart` keeps the corners of two flat faces from sharing a shade. */
export function surface(film, frame = null) {
  const count = film.faces.length, positions = new Float32Array(3 * count), normals = new Float32Array(3 * count), values = new Array(count);
  const grown = film.bent_m / 32767 * film.scale, from = frame == null ? 0 : frame * film.count, whole = frame == null ? [0, 0, 0] : film.whole_m[frame];
  for (let k = 0; k < count; k++) {
    const node = film.faces[k];
    for (let axis = 0; axis < 3; axis++) positions[3 * k + axis] = film.rest[3 * node + axis] + whole[axis] + (frame == null ? 0 : film.bent[3 * (from + node) + axis] * grown);
    values[k] = (frame == null ? film.most[node] : film.values[from + node]) / 65535 * film.top_mpa;
  }
  for (let k = 0; k < count; k += 3) {
    const a = 3 * k, u = [0, 1, 2].map(i => positions[a + 3 + i] - positions[a + i]), v = [0, 1, 2].map(i => positions[a + 6 + i] - positions[a + i]);
    const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], size = Math.hypot(...n) || 1;
    for (let corner = 0; corner < 3; corner++) for (let i = 0; i < 3; i++) normals[a + 3 * corner + i] = n[i] / size;
  }
  return { body: 'impact', positions: Array.from(positions), normals: Array.from(normals), indices: Array.from({ length: count }, (_, k) => k), values };
}

/** A point of the drawn model where the picture shows it. */
export const placed = (film, at) => at && film.turn.map((row, i) => row.reduce((sum, value, k) => sum + value * at[k], 0) + film.move[i]);

/** The stress the colours end at: the most away from the contact, so one hot corner does not turn everything blue. */
export const colourTop = summary => Math.max(summary.max_mpa || 0, 1e-6);

export function impactOverlay(answer, film, frame) {
  if (!film) return null;
  const summary = answer.summary, xs = [], ys = [];
  for (let k = 0; k < film.rest.length; k += 3) { xs.push(film.rest[k]); ys.push(film.rest[k + 1]); }
  const range = list => list.reduce(([low, high], value) => [Math.min(low, value), Math.max(high, value)], [Infinity, -Infinity]);
  const [x0, x1] = range(xs), [y0, y1] = range(ys), edge = 0.15 * Math.max(x1 - x0, y1 - y0), z = film.floor_z;
  const floor = [[x0 - edge, y0 - edge, z], [x1 + edge, y0 - edge, z], [x1 + edge, y1 + edge, z], [x0 - edge, y1 + edge, z], [x0 - edge, y0 - edge, z]];
  return { meshes: [surface(film, frame)], lines: [{ points: floor, color: '#64748b' }], xray: true, legend: stressLegend({ max_legend_mpa: colourTop(summary) }),
    markers: frame == null && summary.at ? [{ at: placed(film, summary.at), label: `max ${stressText(summary.max_mpa)} MPa`, color: '#b91c1c' }] : [] };
}

/** The force of the floor over time as a line in a plot of width x height. */
export function forcePlot(rows, width, height, pad = 8) {
  if (!rows?.length) return null;
  const end = rows[rows.length - 1][0] || 1, top = Math.max(1e-9, ...rows.map(row => row[1]));
  const x = time => pad + time / end * (width - 2 * pad), y = force => height - pad - force / top * (height - 2 * pad);
  return { points: rows.map(([time, force]) => `${x(time).toFixed(1)},${y(force).toFixed(1)}`).join(' '), x, top, end };
}

export const newtons = value => (value >= 1e4 ? `${(value / 1000).toFixed(1)} kN` : `${Number(value.toPrecision(3))} N`);
export const micro = value => (value >= 1000 ? `${(value / 1000).toFixed(2)} ms` : `${value.toFixed(0)} µs`);
export const lasts = minutes => (minutes < 1.5 ? t('about a minute') : t('about {n} minutes', { n: Math.round(minutes) }));

export function impactVerdict(summary) {
  if (summary.yields) return t('{part} passes its yield strength of {limit} MPa, {time} after the first touch.', { part: summary.yields.label, limit: summary.yields.yield_mpa.toFixed(0), time: micro(summary.yields.time_us) });
  const factor = summary.safety_factor;
  if (factor == null) return t('Most stress {stress} MPa (no yield strength known for the material).', { stress: stressText(summary.max_mpa) });
  return t('{word}: safety factor {factor} against yield, most stress {stress} MPa.', { word: t(factor >= 1.5 ? 'Holds' : 'Holds, with little margin'), factor: factor >= 100 ? factor.toFixed(0) : factor.toFixed(2), stress: stressText(summary.max_mpa) });
}
export const verdictClass = summary => (summary.yields ? 'bad' : summary.safety_factor == null ? '' : summary.safety_factor >= 1.5 ? 'ok' : 'close');
