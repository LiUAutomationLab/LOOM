// Heat over time: the words of a run (mtstudio/physics/heat_over_time.py), the curves and what the 3D view plays. No React here.
import { thermalOverlay } from './thermalModel.js';

export const UNITS = [['s', 'seconds', 1], ['min', 'minutes', 60], ['h', 'hours', 3600]];

/** A time in plain words: 12.3 s, 4 min 10 s, 2 h 5 min. */
export function timeText(seconds) {
  if (seconds < 60) return `${seconds < 10 ? Number(seconds.toPrecision(2)) : seconds.toFixed(0)} s`;
  const whole = Math.round(seconds < 3600 ? seconds : seconds / 60), big = Math.floor(whole / 60), small = whole % 60, [a, b] = seconds < 3600 ? ['min', 's'] : ['h', 'min'];
  return small ? `${big} ${a} ${small} ${b}` : `${big} ${a}`;
}

/** When a curve first reaches a temperature: its time in seconds, or null within the time that was run. */
export function firstReach(times, values, target) {
  const side = Math.sign(target - values[0]);
  if (!side) return 0;
  for (let i = 1; i < values.length; i++) {
    if ((target - values[i]) * side <= 0) return times[i - 1] + (times[i] - times[i - 1]) * (target - values[i - 1]) / (values[i] - values[i - 1]);
  }
  return null;
}

/** "How long until this point reaches X degrees?" `steady` is where the curve ends after a very long time, or null when the part never settles. */
export function reachText(times, values, target, steady) {
  if (!Number.isFinite(target)) return '';
  const when = firstReach(times, values, target), end = timeText(times.at(-1));
  if (when === 0) return `It starts at ${target} °C.`;
  if (when !== null && when <= times[1]) return `It reaches ${target} °C almost at once, within ${timeText(times[1])}.`;
  if (when !== null) return `It reaches ${target} °C after ${timeText(when)}.`;
  if (steady === null || steady === undefined) return `Not within ${end}. The heat has nowhere to go, so the part never settles.`;
  const side = Math.sign(target - values[0]);
  return (steady - target) * side > 0 ? `Not within ${end}, but later: after a long time it settles at ${steady.toFixed(1)} °C. Run a longer time to see when.`
    : `Never, with this heat: after a long time it settles at ${steady.toFixed(1)} °C.`;
}

/** The curves for a W by H drawing: points as text, and the scale. */
export function curves(history, W, H, pad = 8) {
  const { times } = history, rows = [['hottest', history.hottest], ['coldest', history.coldest], ...history.follow.map(row => ['follow', row.values])];
  const all = rows.flatMap(([, values]) => values), min = Math.min(...all), max = Math.max(...all), span = Math.max(max - min, 1e-6);
  const x = t => pad + (W - 2 * pad) * t / times.at(-1), y = v => H - pad - (H - 2 * pad) * (v - min) / span;
  return { min, max, x, y, lines: rows.map(([name, values]) => ({ name, points: values.map((v, i) => `${x(times[i]).toFixed(1)},${y(v).toFixed(1)}`).join(' ') })) };
}

/** The part at one played moment. One colour is one temperature at every moment. */
export function heatOverlay(answer, moment, picked, follow) {
  const point = follow ? [{ at: follow, label: 'followed point', color: '#7c3aed', size: 1.4 }] : [];
  if (!answer) {
    const base = thermalOverlay(null, picked);
    return base || point.length ? { meshes: [], lines: [], ...base, markers: [...(base?.markers || []), ...point] } : null;
  }
  const values = answer.frames.values[Math.min(moment, answer.frames.values.length - 1)];
  const { markers } = thermalOverlay({ case: answer.case, summary: null, surface: [], legend: answer.legend });
  return { meshes: answer.surface.map(({ nodes, ...row }) => ({ ...row, values: nodes.map(at => values[at]) })), lines: [], markers: [...markers, ...point], xray: true,
    legend: { type: 'range', min: answer.legend.min, max: Math.max(answer.legend.max, answer.legend.min + 1e-6) } };
}
