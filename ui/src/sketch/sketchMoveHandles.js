// Moving and turning the selection by handles (audit SK-049): an arrow each way, a square for both, and a ring for the angle. The drawing is
// SketchMoveHandles.jsx; this is what a drag or a typed value does.
import { evalDimension, pointAt } from './sketchModel.js';
import { selectedPoints, transformSelected } from './sketchTools.js';

// The middle of the points the selection moves.
export function moveCentre(model, selection) {
  const spots = [...selectedPoints(model, selection)].map(name => pointAt(model, name)).filter(Boolean), mid = key => (Math.min(...spots.map(p => p[key])) + Math.max(...spots.map(p => p[key]))) / 2;
  return [mid('u'), mid('v')];
}

// A drag goes in round steps: the 1, 2 or 5 that is about 4 px on the screen.
export function dragStep(scale) {
  const raw = 4 / scale, ten = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map(n => n * ten).find(n => n >= raw * 0.999);
}
const round = (value, step) => Number((Math.round(value / step) * step).toPrecision(12));
// What a drag of `handle` ('u', 'v', 'uv', 'turn') from one spot of the plane to another is worth: { du, dv } in metres or { turn } in degrees.
export function dragged(handle, centre, from, to, scale, fine = false) {
  if (handle === 'turn') {
    const angle = p => Math.atan2(p[1] - centre[1], p[0] - centre[0]), turn = (angle(to) - angle(from)) * 180 / Math.PI;
    return { turn: round(((turn + 540) % 360) - 180, fine ? 0.1 : 1) };
  }
  const step = fine ? dragStep(scale) / 10 : dragStep(scale);
  return { du: handle === 'v' ? 0 : round(to[0] - from[0], step), dv: handle === 'u' ? 0 : round(to[1] - from[1], step) };
}
export const mapOf = (centre, { du = 0, dv = 0, turn = 0 }) => {
  const c = Math.cos(turn * Math.PI / 180), s = Math.sin(turn * Math.PI / 180);
  return (u, v) => { const x = u - centre[0], y = v - centre[1]; return [centre[0] + x * c - y * s + du, centre[1] + x * s + y * c + dv]; };
};
// The sketch with the selection moved; the same one when nothing moves.
export const applyMove = (model, selection, centre, amount) => (amount.du || amount.dv || amount.turn ? transformSelected(model, selection, mapOf(centre, amount), 1, { keep: true, turned: Boolean(amount.turn) }) : model);
// The box a click on a handle opens: the same amounts, typed. `u` across, `v` up.
// `handle`: the one that was clicked; what it does is asked first, where the typing starts
export function askMove(selection, centre, parameters = [], handle = 'u') {
  const rows = [{ key: 'du', label: 'Across', value: '0 mm' }, { key: 'dv', label: 'Up', value: '0 mm' }, { key: 'turn', label: 'Turn (deg)', value: '0' }], first = { v: 'dv', turn: 'turn' }[handle] || 'du';
  return { title: 'Move', ask: [...rows.filter(row => row.key === first), ...rows.filter(row => row.key !== first)], finish(model, answers) {
    const length = text => { const typed = String(text ?? '').trim(), back = /^-/.test(typed), value = evalDimension(/^-?[\d.]+$/.test(typed) ? `${typed.replace('-', '')} mm` : typed.replace(/^-\s*/, ''), parameters); return back ? -value : value; };
    const amount = { du: length(answers.du), dv: length(answers.dv), turn: Number(String(answers.turn ?? 0).replace(/\s*(deg|°)\s*$/, '')) };
    if (!Object.values(amount).every(Number.isFinite)) return { error: 'Type two lengths (12 mm) and an angle in degrees.' };
    return applyMove(model, selection, centre, amount);
  } };
}
