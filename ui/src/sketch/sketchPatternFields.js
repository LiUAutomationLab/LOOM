// Audit SK-032 (2026-12-08): the Linear pattern box took only a line of text ("3, 20, 0": the count and the step across and up, in mm).
// SolidWorks' Linear Pattern PropertyManager has fields: the number of copies, the spacing and the angle of each direction. The box now
// shows those fields above the text; each change writes the text again, so the text stays what is stored and what power users type
// (to p3, vary, centre, reversed ... still work there). Pure, so it is tested without a browser.

import { turnOf } from './sketchModel.js';

const round = value => Number(Number(value).toFixed(4));
const words = text => String(text ?? '').split(/[,;\s]+/).filter(Boolean);

// The fields of a plain pattern text ("3, 20, 0", "3, 20, 0, 2, 0, 15", with trailing words reversed / left / centre / right), or null for
// a text the fields cannot show (to p3 ..., vary ...). { count, spacing, angle, count2, spacing2, angle2, tail } (mm, degrees; tail: the words).
export function patternFields(text) {
  const parts = words(text), tail = [];
  while (parts.length && /^[a-z]+$/i.test(parts[parts.length - 1])) tail.unshift(parts.pop().toLowerCase());
  if (tail.some(word => !['reversed', 'reverse', 'left', 'centre', 'center', 'right'].includes(word))) return null;
  const numbers = parts.map(Number);
  if ((numbers.length !== 3 && numbers.length !== 6) || numbers.some(value => !Number.isFinite(value))) return null;
  const direction = (du, dv) => ({ spacing: round(Math.hypot(du, dv)), angle: round(turnOf(du, dv)) % 360 });
  const one = direction(numbers[1], numbers[2]), two = numbers.length === 6 ? direction(numbers[4], numbers[5]) : { spacing: 0, angle: 90 };
  return { count: numbers[0], spacing: one.spacing, angle: one.angle, count2: numbers.length === 6 ? numbers[3] : 1, spacing2: two.spacing, angle2: two.angle, tail: tail.join(' ') };
}

// The text for the fields: the step of each direction across and up from its spacing and angle. A second direction only with 2 or more.
export function patternText({ count, spacing, angle, count2 = 1, spacing2 = 0, angle2 = 90, tail = '' }) {
  const step = (s, a) => [round(s * Math.cos(a * Math.PI / 180)), round(s * Math.sin(a * Math.PI / 180))].map(value => (Object.is(value, -0) ? 0 : value));
  const parts = [count, ...step(spacing, angle)];
  if (Number(count2) >= 2) parts.push(count2, ...step(spacing2, angle2));
  return parts.join(', ') + (tail ? ` ${tail}` : '');
}

// The arrow drawn for a direction in the view: from `centre` (sketch units) one step along (du, dv) in metres, as two screen points, or null.
export function patternArrow(centre, du, dv, toScreen) {
  if (!centre || !(Math.hypot(du, dv) > 1e-9)) return null;
  const from = toScreen(centre), to = toScreen([centre[0] + du, centre[1] + dv]);
  const length = Math.hypot(to[0] - from[0], to[1] - from[1]);
  if (length < 6) return null;
  const ux = (to[0] - from[0]) / length, uy = (to[1] - from[1]) / length, head = Math.min(9, length / 3);
  return { from, to, head: [[to[0] - ux * head - uy * head * 0.55, to[1] - uy * head + ux * head * 0.55], [to[0] - ux * head + uy * head * 0.55, to[1] - uy * head - ux * head * 0.55]] };
}
