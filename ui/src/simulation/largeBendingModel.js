// Bending and yielding: the words and the movement against load curve of a run (mtstudio/physics/large_bending.py). No React here.
export const LARGE_SHOW = [['stress', 'Stress (von Mises)'], ['yielded', 'Yielded region (plastic strain)'], ['left', 'Shape with the load off']];

const percent = (share, digits = 0) => `${(share * 100).toFixed(digits)} %`;

/** The headline: what happened to the part, and nothing the run does not show. */
export function largeVerdict(summary) {
  if (!summary) return { tone: '', text: '' };
  if (!summary.complete) return { tone: 'bad', text: `Stopped at ${percent(summary.reached, 1)} of the load: the solver did not converge past it.` };
  if (!summary.yields) return { tone: '', text: 'Large bending only: yielding is not looked at for this material.' };
  if (summary.first_yield === null) return { tone: 'ok', text: 'Nothing yields: the part goes back to its shape.' };
  return { tone: 'close', text: `Yields from ${percent(summary.first_yield)} of the load. About ${percent(summary.yielded_share, summary.yielded_share < 0.1 ? 1 : 0)} of the part has yielded at the full load.` };
}

/** The curve as two lines in a width x height box: the load going on, and coming off from where it was. Movement across, load up. */
export function loadCurve(rows, width, height, pad = 8) {
  if (!rows || rows.length < 2) return null;
  const most = Math.max(1e-12, ...rows.map(row => row.movement_m));
  const x = v => pad + (v / most) * (width - 2 * pad), y = v => height - pad - v * (height - 2 * pad);
  const line = list => list.map(row => `${x(row.movement_m).toFixed(1)},${y(row.share).toFixed(1)}`).join(' ');
  const on = rows.filter(row => !row.coming_off), off = rows.filter(row => row.coming_off);
  return { on: line(on), off: off.length ? line([on[on.length - 1], ...off]) : '', most, x, y };
}

export const largeLegend = (answer, show) => show === 'stress' ? { type: 'range', min: 0, max: Math.max(answer?.max_legend_mpa || 0, 1e-6), unit: 'MPa' }
  : { type: 'range', min: 0, max: Math.max(answer?.max_legend_strain || 0, 1e-6), unit: '%' };

/** What the 3D view draws: the bent part by stress or by plastic strain, or the shape that stays when the load is off. */
export function largeOverlay(answer, show, before) {
  if (!answer) return before(null, 'stress');
  const base = before({ ...answer, summary: { ...answer.summary, max_von_mises_at: null } }, 'stress');
  const meshes = show === 'yielded' ? answer.yielded : show === 'left' && answer.left?.length ? answer.left : answer.deformed;
  return { ...base, meshes, legend: largeLegend(answer, show) };
}
