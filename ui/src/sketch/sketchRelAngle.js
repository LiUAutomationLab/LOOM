// Audit SK-068 (2026-12-08): a line's typed angle measured from the last line of the chain, as AutoCAD and Fusion offer, not only from the
// first axis. The typed box has a "From the last line" switch (kept in the sketch palette), and an angle typed with an r in front ("r90")
// is relative whatever the switch says. 0 carries straight on, 90 turns left, -90 right. Pure, so it is tested without a browser.
import { pointAt, readDegrees } from './sketchModel.js';
import { tangentAtEnd } from './sketchInput.js';
import { tangentSource } from './sketchLineArc.js';

// The way the chain was going when it reached `startName` (unit [u, v]: the last line's direction, or the tangent at the end of the last
// arc), or null when no line or arc ends there.
export function previousDirection(model, startName) {
  const edge = tangentSource(model, startName);
  if (!edge) return null;
  return tangentAtEnd(edge, startName, name => { const p = pointAt(model, name); return p ? [p.u, p.v] : null; });
}

// The angle typed in the Angle box, in radians from the first axis. `relative`: the switch is on; `previous`: previousDirection. Returns
// { angle } or { error } (a word to show). An empty box gives { angle: null } (the pointer's direction is used).
export function readLineAngle(text, { relative = false, previous = null } = {}) {
  const raw = String(text ?? '').trim();
  if (!raw) return { angle: null };
  const marked = /^r/i.test(raw), degrees = readDegrees(marked ? raw.slice(1) : raw);
  if (!Number.isFinite(degrees)) return { error: 'The angle is a number of degrees, like 30, 30 deg or 30° (r30: from the last line).' };
  if (!(marked || relative)) return { angle: degrees * Math.PI / 180 };
  if (!previous) return { error: 'There is no last line here to measure the angle from: type the angle from the horizontal.' };
  return { angle: Math.atan2(previous[1], previous[0]) + degrees * Math.PI / 180 };
}

// The angle from the last line to the direction `dir` ([du, dv]), in degrees in (-180, 180]: what the readout shows in relative mode.
export function relativeDegrees(previous, dir) {
  const turn = (Math.atan2(dir[1], dir[0]) - Math.atan2(previous[1], previous[0])) * 180 / Math.PI;
  const wrapped = ((turn + 180) % 360 + 360) % 360 - 180;
  return wrapped === -180 ? 180 : wrapped;
}
