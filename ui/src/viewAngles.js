// Spin and tilt: the two numbers behind the view control that opens from the small round view button (ViewAngles.jsx).
// The model is Z-up and the scene is Y-up, so a model direction (x, y, z) is the scene direction (x, z, -y).
//   spin  is the turn about the model's vertical axis: 0 looks at the Front, 90 at the Right, 180 at the Back, 270 at the Left,
//         growing anticlockwise seen from above. The isometric view is at 45.
//   tilt  is the height of the camera above the ground plane: 0 is level, 90 looks straight down.
// Plain numbers in and out, so the rules are tested without a browser.

export const SPIN_STOPS = [0, 45, 90, 135, 180, 225, 270, 315];   // every 45 degrees: the four faces and the four corners
export const TILT_STOPS = [0, 35, 60, 90];                        // level, isometric height, steep, plan view
export const SNAP = { spin: 4, tilt: 3 };                          // degrees within which a drag is pulled onto a stop

const RAD = Math.PI / 180, DEG = 180 / Math.PI;

/** Any angle in degrees folded into 0 up to (not including) 360. */
export const normaliseSpin = value => ((value % 360) + 360) % 360;

/** The smallest turn from `from` to `to`, in degrees, -180 up to 180 (so a spin from 350 to 10 is 20, not -340). */
export const spinDelta = (from, to) => ((((to - from) % 360) + 540) % 360) - 180;

/** Spin and tilt, in degrees, of a camera at scene point `position` looking at scene point `target`. */
export function anglesOf(position, target) {
  const sx = position[0] - target[0], sy = position[1] - target[1], sz = position[2] - target[2];
  const x = sx, y = -sz, z = sy;   // scene to model
  const flat = Math.hypot(x, y);
  return { spin: flat < 1e-9 ? 0 : normaliseSpin(Math.atan2(x, -y) * DEG), tilt: Math.atan2(z, flat) * DEG };
}

/** The scene position of a camera `distance` from `target` at the given spin and tilt (degrees). */
export function positionFor(spin, tilt, target, distance) {
  const s = spin * RAD, t = tilt * RAD;
  const x = Math.sin(s) * Math.cos(t), y = -Math.cos(s) * Math.cos(t), z = Math.sin(t);   // model direction from the target to the camera
  return [target[0] + x * distance, target[1] + z * distance, target[2] - y * distance];
}

/** `value` pulled onto the nearest of `stops` when it is within `tolerance` degrees (for spin, around the circle); otherwise unchanged. */
export function snapTo(value, stops, tolerance, circular = false) {
  let best = value, gap = Infinity;
  for (const stop of stops) {
    const distance = circular ? Math.abs(spinDelta(value, stop)) : Math.abs(value - stop);
    if (distance < gap) { gap = distance; best = stop; }
  }
  return gap <= tolerance ? best : value;
}

/** Is the camera at isometric? The Isometric preset looks down 32.5 degrees and the tilt control's own stop says 35, so a camera set on either counts. */
export const atIsometric = ({ spin, tilt }) => Math.abs(spinDelta(spin, 45)) < 1.5 && (Math.abs(tilt - 32.5) < 1.5 || Math.abs(tilt - 35) < 1.5);

export const clampTilt = value => Math.min(90, Math.max(0, value));

/** The next stop above (direction 1) or below (-1) `value`, staying within the list; for the arrow keys. */
export function stepStop(value, stops, direction) {
  const sorted = [...stops].sort((a, b) => a - b);
  if (direction > 0) return sorted.find(stop => stop > value + 0.5) ?? sorted[sorted.length - 1];
  return [...sorted].reverse().find(stop => stop < value - 0.5) ?? sorted[0];
}

/** The next spin stop in `direction` (1 or -1): 45 degrees on from a stop, or the nearest stop that way from between two; going round. */
export function stepSpin(value, direction) {
  const q = normaliseSpin(value) / 45, onStop = Math.abs(q - Math.round(q)) < 0.011;
  const next = onStop ? Math.round(q) + direction : (direction > 0 ? Math.ceil(q) : Math.floor(q));
  return normaliseSpin(next * 45);
}

// The perspective angle, the third number of the control: how wide the camera sees, in degrees (the preference graphics.fov), with 0 for flat: the
// orthographic view, where parallel lines stay parallel. The camera has no angles between flat and 20, so a drag goes from one to the other.
export const LENS = { min: 20, max: 120, usual: 45, perPixel: 0.6, snap: 2 };
export const LENS_STOPS = [20, 45, 60, 90, 120];

/** The angle a drag has got to: `from` (0 for flat) and `up` px moved upward. `free` leaves out the pull onto the stops. */
export function lensFromDrag(from, up, free = false) {
  const raw = from + up * LENS.perPixel;
  if (raw < LENS.min / 2) return 0;
  const angle = Math.min(LENS.max, Math.max(LENS.min, raw));
  return Math.round(free ? angle : snapTo(angle, LENS_STOPS, LENS.snap));
}

/** The next angle for the arrow keys: 5 degrees at a time, with flat below the smallest. */
export function stepLens(value, direction) {
  if (direction > 0) return value < LENS.min ? LENS.min : Math.min(LENS.max, (Math.floor(value / 5) + 1) * 5);
  return value <= LENS.min ? 0 : Math.max(LENS.min, (Math.ceil(value / 5) - 1) * 5);
}

/** How many times further away the camera has to stand when its angle goes from `from` to `to`, for the model to keep its size on screen. */
export const lensDistance = (from, to) => Math.tan(from * RAD / 2) / Math.tan(to * RAD / 2);

/** Where the camera stands when it wants to be `wanted` away at `angle`: a wide angle brings it so near that it would stand inside the model, so it stops
 *  at `clear`, just outside, and the model gets a little smaller instead. Someone who zoomed into the model at the usual angle stays in it. */
export const standBack = (wanted, angle, clear) => Math.max(wanted, Math.min(clear, wanted * lensDistance(angle, LENS.usual)));

export const lensLabel = value => (value ? `${Math.round(value)}°` : 'Flat');

/** The tape of ticks under the notch: every 45 degrees that falls within `halfWidth` px of the notch, as { angle, x, corner } with x measured from the
 *  notch (negative to the left). A tape that follows the pointer puts a larger spin to the left: dragging right turns the model back. */
export function tapeTicks(spin, halfWidth, pxPerDegree) {
  const out = [], reach = halfWidth / pxPerDegree;
  for (let step = Math.floor((spin - reach) / 45); step <= Math.ceil((spin + reach) / 45); step += 1) {
    const angle = step * 45, x = (angle - spin) * pxPerDegree;
    if (Math.abs(x) <= halfWidth) out.push({ angle: normaliseSpin(angle), x, corner: normaliseSpin(angle) % 90 !== 0 });
  }
  return out;
}

/** A pointer at (px, py) around an arc centred at (cx, cy) that runs from straight left (tilt 0) to straight up (tilt 90): the tilt it points at, in degrees,
 *  clamped to 0..90. */
export const tiltFromPoint = (px, py, cx, cy) => clampTilt(Math.atan2(cy - py, cx - px) * DEG);

/** The point on that arc, radius `r`, for a tilt. */
export const arcPoint = (tilt, cx, cy, r) => [cx - r * Math.cos(tilt * RAD), cy - r * Math.sin(tilt * RAD)];
