// Analysis > Thermal (audit SIM-043): the heat case from the picks, the 3D overlay and the headline. Kept apart from the
// component so node tests can check them.

/** The heat case the picks make: faces held at a temperature, heat put in, and cooling of every outer face (or none). */
export function heatCaseFromPicks(picked, cooling) {
  const region = p => ({ ...(p.normal ? { normal: p.normal } : {}), ...(p.radius ? { radius: p.radius } : {}) });
  const temperatures = picked.filter(p => p.kind === 'hold').map(p => ({ at: p.at, celsius: p.celsius, ...region(p) }));
  const heat = picked.filter(p => p.kind === 'heat').map(p => ({ at: p.at, watts: p.watts, ...region(p) }));
  const convection = cooling && cooling.h > 0 ? [{ h: cooling.h, ambient: cooling.ambient }] : [];
  return { temperatures, heat, convection };
}

export const heatPickText = p => (p.kind === 'hold' ? `Held at ${p.celsius} °C` : `${p.watts >= 0 ? 'Heat in' : 'Heat out'} ${Math.abs(p.watts)} W`);

/** The overlay: the picks as markers, then the part coloured by temperature with the hottest point marked. */
export function thermalOverlay(answer, picked = []) {
  const markers = [];
  const rows = answer ? [...(answer.case?.temperatures || []).map(t => ({ kind: 'hold', ...t })), ...(answer.case?.heat || []).map(h => ({ kind: 'heat', ...h }))] : picked;
  for (const p of rows) markers.push({ at: p.at, label: heatPickText(p), color: p.kind === 'hold' ? '#1d4ed8' : '#b91c1c', size: 1.4 });
  if (!answer) return markers.length ? { meshes: [], lines: [], markers } : null;
  const s = answer.summary;
  if (s?.max_temperature_at) markers.push({ at: s.max_temperature_at, label: `max ${s.max_temperature_c.toFixed(1)} °C`, color: '#b91c1c' });
  return { meshes: answer.surface, lines: [], markers, xray: true, legend: { type: 'range', min: answer.legend.min, max: Math.max(answer.legend.max, answer.legend.min + 1e-6) } };
}

/** The headline of a Thermal run. */
export function thermalVerdict(summary) {
  if (!summary) return '';
  return `From ${summary.min_temperature_c.toFixed(1)} to ${summary.max_temperature_c.toFixed(1)} °C; ${summary.heat_in_w.toFixed(2)} W put in.`;
}
