// Simulation > Kinematics: the sums behind the panel (KinematicsPanel.jsx). The server rebuilds the model along the motion (mtstudio/motion/kinematics.py)
// and answers in metres, degrees and seconds; the panel shows lengths in millimetres.
import { timelineTracks } from '../jointTimeline.js';
import { framePoses } from '../motionViewport.js';

export const isAngle = unit => /deg|rad/.test(unit || '');

/** Where a joint goes when nothing is typed: from stop to stop (one turn from where it is drawn where the stops are further apart), else a quarter turn or 20 mm (0.02 for other units) from where it is drawn. */
export function rangeOf(joint) {
  if (!joint) return { from: '', to: '' };
  const turn = { deg: 360, rad: 2 * Math.PI }[joint.unit];
  if (turn && joint.high - joint.low > turn && joint.low != null) return { from: String(joint.value), to: String(Number((joint.value + turn).toFixed(4))) };
  const from = joint.low ?? joint.value, reach = { deg: 90, rad: 1.5708, mm: 20, cm: 2 }[joint.unit] ?? 0.02;
  return { from: String(from), to: String(joint.high ?? from + reach) };
}

const number = text => (String(text).trim() === '' ? NaN : Number(String(text).replace(',', '.')));

/** The motion as the server takes it, or { error }: `smooth` drives one joint out and back, `timeline` several joints between keys. */
export function motionParams(set) {
  const duration = number(set.duration), frames = number(set.frames);
  if (!(duration >= 0.01 && duration <= 3600)) return { error: 'Give a time from 0.01 to 3600 s' };
  if (!(Number.isInteger(frames) && frames >= 7 && frames <= 121)) return { error: 'Give 7 to 121 frames' };
  if (set.motion === 'timeline') {
    const steps = number(set.steps);
    if (!(Number.isInteger(steps) && steps >= 2 && steps <= 121)) return { error: 'Give 2 to 121 steps' };
    const { tracks, error } = timelineTracks(set.tracks, steps);
    if (error || !tracks.length) return { error: error || 'Add a track for each joint that moves' };
    return { motion: 'timeline', tracks, steps, duration, frames };
  }
  const from = number(set.from), to = number(set.to);
  if (!set.parameter) return { error: 'Choose a joint' };
  if (!Number.isFinite(from) || !Number.isFinite(to)) return { error: 'Give the two ends of the motion as numbers' };
  if (from === to) return { error: 'Give two different ends' };
  return { motion: 'smooth', parameter: set.parameter, from, to, duration, frames };
}

/** What to run for a tool of the panel, or { error }. pick: { body, point } clicked in the 3D view with the model as it is drawn. */
export function kinematicsRequest(tool, set, pick) {
  const params = motionParams(set);
  if (params.error) return params;
  if (tool === 'swept') {
    const cell = String(set.cell || '').trim() === '' ? null : number(set.cell);
    if (cell != null && !(cell > 0)) return { error: 'Give the cell size as a number of mm, or leave it empty' };
    return pick ? { mode: 'swept', params: { ...params, part: pick.body, ...(cell ? { cell: cell / 1000 } : {}) } } : { error: 'Pick the part first' };
  }
  const what = tool === 'path' ? 'point' : set.follow;
  if (what === 'joint') return { mode: 'graphs', params };
  if (!pick) return { error: what === 'point' ? 'Pick the point first' : 'Pick the part first' };
  return { mode: 'graphs', params: { ...params, follow: [what === 'point' ? { point: { mesh: pick.body, at: pick.point } } : { part: pick.body }] } };
}

/** The moment shown at `time`: its number among the even moments, and the frame there. */
export function momentAt(play, time) {
  if (!play?.time?.length) return null;
  const last = play.time.length - 1, end = play.time[last] || 1;
  const index = Math.max(0, Math.min(last, Math.round((time / end) * last)));
  return { index, frame: play.frames[play.at[index]] };
}

/** The poses of the parts in one frame, for mt-body-pose. */
export function posesOf(frame) {
  if (!frame?.moves?.length) return null;
  return framePoses({ poses: Object.fromEntries(frame.moves.flatMap(move => move.parts.map(id => [id, move.matrix]))) });
}

const AXES = ['x', 'y', 'z'];
/** The three graphs of what is followed: [{ key, title, unit, lines: [{ name, values }], low, high, peak }]; lengths in mm. */
export function graphsOf(one) {
  if (!one) return [];
  const length = one.unit === 'm', k = length ? 1000 : 1, unit = length ? 'mm' : one.unit === 'deg' ? '°' : one.unit;
  const scaled = values => values.map(v => (v == null ? null : v * k));
  const position = one.kind === 'point' ? AXES.map((name, i) => ({ name, values: scaled(one.position.map(p => p?.[i] ?? null)) })) : [{ name: '', values: scaled(one.position) }];
  return [['position', 'Position', unit, position], ['speed', 'Speed', `${unit}/s`, [{ name: '', values: scaled(one.speed) }]], ['acceleration', 'Acceleration', `${unit}/s²`, [{ name: '', values: scaled(one.acceleration) }]]]
    .map(([key, title, u, lines]) => {
      const all = lines.flatMap(line => line.values).filter(v => v != null);
      const hush = one.noise?.[key] ? one.noise[key] * k : 0;      // nothing but rounding: shown as a flat line at zero, not blown up to the height of the graph
      const low = Math.min(0, ...all), high = Math.max(0, ...all), quiet = key !== 'position' && Math.max(high, -low) <= hush;
      return { key, title, unit: u, lines: quiet ? lines.map(line => ({ ...line, values: line.values.map(v => (v == null ? null : 0)) })) : lines, low: quiet ? 0 : low, high: quiet ? 0 : high, peak: quiet ? 0 : Math.max(high, -low) };
    });
}

/** SVG paths for one graph in width x height; a gap where the model does not build. */
export function plotPaths(graph, width, height, pad = 6, times = null) {
  const last = times?.[times.length - 1], along = (i, count) => (last ? times[i] / last : i / Math.max(count - 1, 1));      // by time where the moments are not evenly spaced
  const span = graph.high - graph.low || 1, y = v => height - pad - ((v - graph.low) / span) * (height - 2 * pad);
  return { zero: y(0), paths: graph.lines.map(line => {
    let pen = 'M';
    return line.values.map((v, i) => {
      if (v == null) { pen = 'M'; return ''; }
      const part = `${pen}${(pad + along(i, line.values.length) * (width - 2 * pad)).toFixed(1)} ${y(v).toFixed(1)}`;
      pen = 'L'; return part;
    }).join('');
  }) };
}

/** A number for reading: four figures, no long tail. */
export const short = value => (value == null ? '-' : String(Math.abs(value) < 1e-9 ? 0 : Number(Number(value).toPrecision(4))));

/** A volume in the unit that reads best. */
export const volumeText = m3 => (m3 >= 1e-3 ? `${short(m3 * 1e3)} dm³` : m3 >= 1e-6 ? `${short(m3 * 1e6)} cm³` : `${short(m3 * 1e9)} mm³`);

/** What the 3D view shows of a result: the path of a point as a line, or the swept space as a see-through shape with a mark at each hit. */
export function overlayOf(result) {
  if (result?.mode === 'swept') {
    const { positions, indices } = result.surface;
    return { glass: true, meshes: [{ body: '', positions, indices, normals: normalsOf(positions, indices) }],
      markers: result.hits.filter(row => row.at).map(row => ({ at: row.at, label: row.part, color: '#e5484d' })) };
  }
  const path = result?.followed?.find(one => one.path?.length > 1)?.path;
  return path ? { xray: true, lines: [{ points: path, color: '#e8590c', width: 2 }], markers: [{ at: path[0], color: '#e8590c' }] } : null;
}

export function normalsOf(positions, indices) {
  const out = new Array(positions.length).fill(0);
  for (let i = 0; i < indices.length; i += 3) {
    const [a, b, c] = [indices[i] * 3, indices[i + 1] * 3, indices[i + 2] * 3];
    const u = [0, 1, 2].map(k => positions[b + k] - positions[a + k]), v = [0, 1, 2].map(k => positions[c + k] - positions[a + k]);
    const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    for (const at of [a, b, c]) for (let k = 0; k < 3; k++) out[at + k] += n[k];
  }
  for (let i = 0; i < out.length; i += 3) { const size = Math.hypot(out[i], out[i + 1], out[i + 2]) || 1; for (let k = 0; k < 3; k++) out[i + k] /= size; }
  return out;
}

/** The panel's settings from a saved study (its data.params), so it opens as it was run; { tool, set, pick }. */
export function fromStudy(record) {
  const kind = record?.values?.kind, params = record?.data?.params;
  if (!['graphs', 'swept'].includes(kind) || !params) return null;
  const follow = params.follow?.[0] || {}, set = { motion: params.motion || 'smooth', duration: String(params.duration ?? 2), frames: String(params.frames ?? 49), follow: follow.point ? 'point' : follow.part ? 'part' : 'joint' };
  if (params.cell) set.cell = String(Number((params.cell * 1000).toPrecision(6)));
  if (params.parameter) Object.assign(set, { parameter: params.parameter, from: String(params.from), to: String(params.to) });
  if (params.tracks) Object.assign(set, { steps: String(params.steps ?? 13), tracks: params.tracks.map(row => ({ parameter: row.parameter, text: row.keys.map(key => `${key.step}: ${key.value}`).join(', ') })) });
  const pick = kind === 'swept' ? { body: params.part } : follow.point?.mesh ? { body: follow.point.mesh, point: follow.point.at } : follow.part ? { body: follow.part } : null;
  return { tool: kind, set, pick };
}
