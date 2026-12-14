// Turning a simulated flight (mtstudio/flight/glide.py) into pictures: where the plane is at a time, the rigid pose of its bodies
// for the 3D view, the path through the air and the scale of the side-view plot. Samples are [time, distance, height, pitch_deg, speed, alpha_deg].
export const DEFAULT_LAUNCH = { speed: 6, angle: 5, height: 1.6, elevator: 3 };
export const PAPER_PLANE = 'User Library/PaperPlane/PaperPlane.mt';

/** The sample at `time`, blended between the two around it; before the throw it is the first, after landing the last. */
export function sampleAt(samples, time) {
  if (!samples?.length) return null;
  if (time <= samples[0][0]) return samples[0];
  const last = samples[samples.length - 1];
  if (time >= last[0]) return last;
  let low = 0, high = samples.length - 1;
  while (high - low > 1) { const mid = (low + high) >> 1; if (samples[mid][0] <= time) low = mid; else high = mid; }
  const a = samples[low], b = samples[high], k = (time - a[0]) / (b[0] - a[0] || 1);
  return a.map((value, i) => value + (b[i] - value) * k);
}

/** One rigid pose for every body of the plane: turned nose-up by the pitch about the centre of mass, and carried along the flight.
 *  Heights are real: the ground is the level of the origin plane (z = 0) and the plane is lifted to the launch height, then falls to it. */
export function flightPoses(plane, sample, launchHeight) {
  if (!plane || !sample) return null;
  const pose = { pivot: plane.centre_of_mass_m, axis: [0, 1, 0], angle: -sample[3] * Math.PI / 180, move: [sample[1], 0, sample[2] - plane.centre_of_mass_m[2]] };
  return Object.fromEntries((plane.bodies || []).map(id => [id, pose]));
}

/** Where the centre of mass is, in model coordinates, for a sample. */
export const flightPoint = (plane, sample, launchHeight) => [plane.centre_of_mass_m[0] + sample[1], plane.centre_of_mass_m[1], sample[2]];

/** The path of the centre of mass through the scene, and the ground under it: straight down from the throw, then along to the landing. */
export function flightPath(plane, samples, launchHeight) {
  const path = samples.map(sample => flightPoint(plane, sample, launchHeight));
  const [cx, cy] = plane.centre_of_mass_m, floor = 0;
  const xs = samples.map(sample => sample[1]), from = Math.min(0, ...xs), to = Math.max(0, ...xs);
  return { path, ground: [[cx, cy, launchHeight], [cx, cy, floor], [cx + to, cy, floor], [cx + from, cy, floor]] };
}

/** Side-view plot: the same scale along and up, so a 1 in 4 glide looks like one. Returns functions from metres to SVG units. */
export function plotScale(samples, width, height, pad = 10) {
  const xs = samples.map(sample => sample[1]), zs = samples.map(sample => sample[2]);
  const x0 = Math.min(0, ...xs), x1 = Math.max(1, ...xs), z1 = Math.max(0.5, ...zs);
  const scale = Math.min((width - 2 * pad) / (x1 - x0), (height - 2 * pad) / z1);
  return { x: value => pad + (value - x0) * scale, z: value => height - pad - value * scale, scale, x0, x1, z1 };
}

/** The playback clock: the flight in real time, a one second hold on the ground, then again. */
export const loopTime = (elapsedMs, duration) => Math.min(duration, (elapsedMs / 1000) % (duration + 1));
