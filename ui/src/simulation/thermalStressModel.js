// Thermal stress: the words of a run (mtstudio/physics/thermal_stress.py) and what the 3D view draws. No React here.
import { solidOverlay } from './frameCheckModel.js';
import { heatPickText } from './thermalModel.js';

export const THERMAL_SHOW = [['temperature', 'Temperature'], ['stress', 'Stress'], ['deformed', 'Movement']];

/** The headline: whether it yields, or only the stress when the yield strength is not known. A peak at a support is not a true value, and the headline says so. */
export function thermalStressVerdict(s) {
  if (!s) return { tone: '', text: '' };
  const most = `most stress ${s.max_von_mises_mpa.toFixed(1)} MPa${s.peak_at_support && s.max_von_mises_mpa >= 0.05 ? ', at a support, where it has no true value' : ''}`, sf = s.safety_factor;
  if (sf === null) return { tone: '', text: `M${most.slice(1)}.` };
  const sure = s.settled && !s.peak_at_support;      // green only for a peak that can be trusted
  return { tone: sf >= 1.5 && sure ? 'ok' : sf >= 1 ? 'close' : 'bad', text: `${sf >= 1.5 ? 'Holds' : sf >= 1 ? 'Holds, with little margin' : 'Yields'}: safety factor ${sf.toFixed(2)}, ${most}.` };
}

/** Where the stress at the peak comes from. The two do not add up to it: von Mises stresses do not add. */
export function sharesText(s) {
  if (!s.loaded) return 'All of it comes from heat: there are no loads.';
  return `At that point, heat alone gives ${s.heat_at_peak_mpa.toFixed(1)} MPa and the loads alone ${s.loads_at_peak_mpa.toFixed(1)} MPa.`;
}

export const changesText = s => [['temperature', 'temperature'], ['movement', 'movement'], ['stress', 'peak stress'], ['away', 'stress away from the supports']]
  .filter(([key]) => s.changes[key] !== null).map(([key, words]) => `${words} ${(s.changes[key] * 100).toFixed(1)} %`).join(', ');

/** The supports, loads and heat as markers, then the part coloured by temperature or stress, or in its moved shape. */
export function thermalStressOverlay(answer, show, picked = [], warm = []) {
  const rows = answer ? [...(answer.case?.temperatures || []).map(t => ({ kind: 'hold', ...t })), ...(answer.case?.heat || []).map(h => ({ kind: 'heat', ...h }))] : warm;
  const markers = rows.map(p => ({ at: p.at, label: heatPickText(p), color: p.kind === 'hold' ? '#b45309' : '#b91c1c', size: 1.4 }));
  const base = solidOverlay(answer, show, picked);
  if (!base) return markers.length ? { meshes: [], lines: [], markers } : null;
  const out = { ...base, markers: [...base.markers, ...markers] };
  if (!answer || show !== 'temperature') return out;
  const s = answer.summary, { min, max } = answer.legend;
  return { ...out, meshes: answer.warmth, markers: [...out.markers, { at: s.max_temperature_at, label: `max ${s.max_temperature_c.toFixed(1)} °C`, color: '#b91c1c' }], legend: { type: 'range', min, max: Math.max(max, min + 1e-6) } };
}
