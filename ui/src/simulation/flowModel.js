// Simulation > Flow: the words and pictures of a run (mtstudio/studio/flow.py). No React here.
import { rampColor } from '../analysisOverlays.js';
import { t } from '../i18n/index.js';

export const FLOW_UNITS = [['L/min', 1 / 60000], ['mL/min', 1 / 6e7], ['m³/h', 1 / 3600], ['m/s', null]];      // the last is a mean speed, not a flow
const short = (value, digits = 3) => Number(Number(value).toPrecision(digits));

export function pressure(pa) {
  const size = Math.abs(pa);
  return size >= 1e5 ? `${short(pa / 1e5)} bar` : size >= 1000 ? `${short(pa / 1000)} kPa` : `${short(pa)} Pa`;
}
export function speedText(value) { return value >= 0.1 ? `${short(value)} m/s` : `${short(1000 * value)} mm/s`; }
export function force(newton) { const size = Math.abs(newton); return size >= 0.1 || size === 0 ? `${short(newton)} N` : size >= 1e-4 ? `${short(1000 * newton)} mN` : `${short(1e6 * newton)} µN`; }
/** The three parts of a force in one unit, that of the largest; what is under a thousandth of the largest reads as 0. */
export function forces(newtons) {
  const most = Math.max(...newtons.map(Math.abs)), [unit, scale] = most >= 0.1 || most === 0 ? ['N', 1] : most >= 1e-4 ? ['mN', 1000] : ['µN', 1e6];
  return `${newtons.map(v => (Math.abs(v) < most / 1000 ? 0 : short(v * scale))).join(', ')} ${unit}`;
}
export const count = value => Math.round(value).toLocaleString('en-US');

/** What the server is asked for: null while something is missing. */
export function flowBody({ path, where, inlet, outlets, fluid, own, amount, unit, arrives, way, size }) {
  const number = Number(amount);
  if (!path || !(number > 0)) return null;
  const liquid = fluid === 'own' ? { density: Number(own.density), viscosity: Number(own.viscosity) / 1000, celsius: Number(own.celsius) } : fluid;      // typed in mPa·s
  if (fluid === 'own' && !(liquid.density > 0 && liquid.viscosity > 0 && Number.isFinite(liquid.celsius) && String(own.celsius).trim() !== '')) return null;
  const more = Number(size) > 0 ? { size: Number(size) / 1000 } : {};
  if (where === 'outside') return { source_path: path, where, fluid: liquid, speed: number, way: { '+x': [1, 0, 0], '-x': [-1, 0, 0], '+y': [0, 1, 0], '-y': [0, -1, 0], '+z': [0, 0, 1], '-z': [0, 0, -1] }[way], ...more };
  if (!inlet || !outlets.length) return null;
  const per = FLOW_UNITS.find(row => row[0] === unit)[1];
  return { source_path: path, where, fluid: liquid, inlet: { at: inlet }, outlets: outlets.map(at => ({ at })), arrives, ...(per ? { flow: number * per } : { speed: number }), ...more };
}

/** The headline. */
export function flowVerdict(s) {
  if (!s) return '';
  return s.where === 'outside' ? t('Drag {force}. Drag coefficient {c}.', { force: force(s.drag), c: short(s.coefficient) }) : t('Pressure loss {loss}.', { loss: pressure(s.total_loss) });
}

/** One streamline as pieces of one colour each, up to `until` seconds after it came in. */
export function pieces(track, top, until = Infinity) {
  const out = [];
  let last = -1;
  for (let i = 1; i < track.length && track[i][4] <= until; i++) {
    const level = Math.min(9, Math.max(0, Math.floor(10 * track[i][3] / (top || 1)))), at = track[i].slice(0, 3);
    if (level === last) out.at(-1).points.push(at); else out.push({ points: [track[i - 1].slice(0, 3), at], color: `#${rampColor((level + 0.5) / 10).map(c => Math.round(255 * c).toString(16).padStart(2, '0')).join('')}` });
    last = level;
  }
  return out;
}

/** How long the playback covers: until half of the streamlines have come out. */
export function filmEnd(tracks) {
  const ends = (tracks || []).map(track => track.at(-1)[4]).sort((a, b) => a - b);
  return ends.length ? ends[Math.floor(ends.length / 2)] : 0;
}

/** What the 3D view draws: the picks and the inner volume before a run; the speed map and the streamlines after it. `moment` (seconds) plays the streamlines alone. */
export function flowOverlay({ setup, answer, inlet, outlets, show, moment }) {
  const rows = answer?.summary.openings || setup?.openings, markers = rows ? rows.map(row => ({ at: row.at, label: openingName(row.name, rows), color: row.name === 'inlet' ? '#1d4ed8' : '#b45309', size: 1.4 }))
    : [...(inlet ? [{ at: inlet, label: t('Inlet'), color: '#1d4ed8', size: 1.4 }] : []), ...(outlets || []).map((at, k) => ({ at, label: outlets.length > 1 ? t('Outlet {n}', { n: k + 1 }) : t('Outlet'), color: '#b45309', size: 1.4 }))];
  if (!answer) {
    if (setup?.inner) return { meshes: [setup.inner], lines: [], markers, glass: true, ghost: true, xray: true };
    return markers.length ? { meshes: [], lines: [], markers, xray: true } : null;
  }
  const top = answer.summary.top_speed, playing = moment != null;
  const lines = show !== 'map' || playing ? answer.tracks.flatMap(track => pieces(track, top, playing ? moment : Infinity)) : [];
  return { meshes: show !== 'lines' && !playing && answer.cut.indices.length ? [answer.cut] : [], lines, markers, ghost: true, xray: true, legend: { type: 'range', min: 0, max: top } };
}

export function openingName(name, rows) {
  if (name === 'inlet') return t('Inlet');
  return rows.length > 2 ? t('Outlet {n}', { n: name.slice(6) }) : t('Outlet');
}
