// Turning a MuJoCo run (mtstudio/motion/sim.py) into pictures. Each sample is [time, [[qw, qx, qy, qz, x, y, z] per body]]: the body's turn and
// shift from where the model is drawn (every body frame starts at the model origin), so a part's pose is the same for all parts of its body.
export const BICYCLE = 'User Library/Bicycle/Bicycle.mt';
export const ARM = 'User Library/HumanArm/HumanArm.mt';
export const UR10E = 'User Library/Robotics/UR10eDetailed.mt';

/** The sample at `time`, the poses blended between the two around it (positions linearly, turns along the shorter way). */
export function sampleAt(samples, time) {
  if (!samples?.length) return null;
  if (time <= samples[0][0]) return samples[0];
  const last = samples[samples.length - 1];
  if (time >= last[0]) return last;
  let low = 0, high = samples.length - 1;
  while (high - low > 1) { const mid = (low + high) >> 1; if (samples[mid][0] <= time) low = mid; else high = mid; }
  const [ta, pa] = samples[low], [tb, pb] = samples[high], k = (time - ta) / (tb - ta || 1);
  return [time, pa.map((a, i) => blend(a, pb[i], k))];
}

function blend(a, b, k) {
  const dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], s = dot < 0 ? -1 : 1;
  const q = [0, 1, 2, 3].map(i => a[i] + (s * b[i] - a[i]) * k), n = Math.hypot(...q) || 1;
  return [...q.map(v => v / n), ...[4, 5, 6].map(i => a[i] + (b[i] - a[i]) * k)];
}

/** A body pose [qw, qx, qy, qz, x, y, z] as the 3D view's pose: turn by `angle` about `axis` through `pivot`, then `move`. */
export function poseOf(body) {
  const [w, x, y, z, px, py, pz] = body, half = Math.acos(Math.max(-1, Math.min(1, w))), s = Math.sin(half);
  const axis = s > 1e-9 ? [x / s, y / s, z / s] : [0, 0, 1];
  return { pivot: [0, 0, 0], axis, angle: 2 * half, move: [px, py, pz] };
}

/** { mesh id: pose } for every part of every moving body at this sample. */
export function motionPoses(run, sample) {
  if (!run || !sample) return null;
  const out = {};
  run.bodies.forEach((body, i) => { const pose = poseOf(sample[1][i]); body.parts.forEach(id => { out[id] = pose; }); });
  return out;
}

/** The path of the centre of mass (a drop) and a square of floor under the model, for the 3D view's path lines. */
export function dropScene(run) {
  if (!run?.path?.length) return null;
  const xs = run.path.map(p => p[0]), ys = run.path.map(p => p[1]), r = Math.max(0.3, ...run.path.map(p => Math.abs(p[2] - run.floor_z)));
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2, z = run.floor_z, h = r * 1.5;
  return { path: run.path, ground: [[cx - h, cy - h, z], [cx + h, cy - h, z], [cx + h, cy + h, z], [cx - h, cy + h, z], [cx - h, cy - h, z]] };
}

/** The driven joint's torque against time, scaled into a plot of `width` x `height`: the moving load and the held-still load. */
export function torquePlot(run, joint, width, height, pad = 8) {
  const rows = run?.torques || [];
  if (!rows.length) return null;
  const moving = rows.map(r => [r[0], r[2][joint] ?? 0]), still = rows.map(r => [r[0], r[3]?.[joint] ?? 0]);
  const top = Math.max(1e-6, ...moving.map(p => Math.abs(p[1])), ...still.map(p => Math.abs(p[1]))), t1 = rows[rows.length - 1][0] || 1;
  const x = t => pad + (t / t1) * (width - 2 * pad), y = v => height / 2 - (v / top) * (height / 2 - pad);
  const line = points => points.map(([t, v]) => `${x(t).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  return { moving: line(moving), still: line(still), top, x, y };
}

/** Playback: the run in real time, a one second hold at the end, then again. */
export const loopTime = (elapsedMs, duration) => Math.min(duration, (elapsedMs / 1000) % (duration + 1));
