// The sizes of a spline's tangent handles (gap audit 2026-12-13, DM-020): the angle is an angle entry (@i) and the length a dimension entry (#i), so they can
// be named, read a parameter and change like any other size. A length without a unit is the pull it always was (1 plain, 2 twice as hard).
import { dimensionLabel, evalAngle, evalDimension, pointAt } from './sketchModel.js';
import { keepSizeName, sizeBody, sizeName } from './sizeName.js';
import { setSplineHandle, splineOfPoint } from './sketchTools.js';

const ENTRY = { '#': 'dims', '@': 'angles' };
const entryOf = text => { const found = /^([#@])(\d+)$/.exec(String(text ?? '')); return found ? { list: ENTRY[found[1]], index: Number(found[2]) } : null; };
const shown = (model, text, unit = '') => { const entry = entryOf(text); return entry ? sizeBody(String(model[entry.list]?.[entry.index] ?? '')).trim() : text === undefined ? '' : `${text}${unit}`; };
// the handle at fit point `point`: { spline, angle, length } as the box shows them, or null
export function handleSize(model, point) {
  const spline = splineOfPoint(model, point), had = (spline?.handles || []).find(([q]) => q === point);
  return had ? { spline: spline.name, raw: had, angle: shown(model, had[1], ' deg'), length: shown(model, had[2] ?? '1') } : null;
}
// Both values typed in the box. An entry that is there keeps its place and name; a plain number of degrees stays in the statement.
export function setHandleSize(model, point, { angle, length }, parameters = []) {
  const had = handleSize(model, point);
  if (!had) return { error: `${point} has no tangent handle: give it one with Spline handle first.` };
  let next = model;
  const entry = (old, text, sign) => {
    const list = ENTRY[sign], at = entryOf(old);
    if (at) { next = { ...next, [list]: next[list].map((row, i) => (i === at.index ? keepSizeName(row, text) : row)) }; return old; }
    next = { ...next, [list]: [...(next[list] || []), text] };
    return `${sign}${next[list].length - 1}`;
  };
  const turn = String(angle ?? '').trim(), reach = String(length ?? '').trim() || '1', degrees = /^([-+]?[\d.]+)\s*(deg|°)?$/i.exec(turn);
  if (!degrees && !Number.isFinite(evalAngle(turn, parameters))) return { error: 'Type the angle in degrees, or a parameter that is an angle.' };
  const long = /^[-+]?[\d.]+$/.test(reach) ? null : evalDimension(reach, parameters);
  if (long !== null && !(long > 0)) return { error: 'The length is above 0, with a unit (12 mm), or a plain number for the pull.' };
  const turned = degrees && !entryOf(had.raw[1]) && Number(degrees[1]) === Number(had.raw[1]) ? had.raw[1] : entry(had.raw[1], degrees ? `${degrees[1]} deg` : turn, '@');
  const pull = long === null ? reach : entry(had.raw[2], reach, '#');
  return setSplineHandle(next, had.spline, point, turned, pull);
}
// What is drawn: [{ point, from, to, text }] in sketch metres; a handle without a length is drawn `plain` long.
export function handleMarks(model, parameters = [], plain = 0.01) {
  return model.items.filter(item => item.t === 'spline' && item.handles).flatMap(item => item.handles.map(([point, turn, pull]) => {
    const at = pointAt(model, point), angleEntry = entryOf(turn), lengthEntry = entryOf(pull);
    const angle = angleEntry ? evalAngle(String(model.angles?.[angleEntry.index] ?? ''), parameters) : Number(turn) * Math.PI / 180;
    const written = lengthEntry ? evalDimension(String(model.dims[lengthEntry.index] ?? ''), parameters) : /[a-z]/i.test(String(pull ?? '')) ? evalDimension(String(pull), parameters) : null;
    if (!at || !Number.isFinite(angle)) return null;
    const long = written > 0 ? written : plain;
    const name = angleEntry && sizeName(model.angles[angleEntry.index]), words = [`${name ? `${name} = ` : ''}${Number((angle * 180 / Math.PI).toFixed(3))}°`];
    if (written > 0) words.push(dimensionLabel(lengthEntry ? String(model.dims[lengthEntry.index]) : String(pull), parameters)); else if (pull !== undefined) words.push(`pull ${pull}`);
    return { point, from: [at.u, at.v], to: [at.u + long * Math.cos(angle), at.v + long * Math.sin(angle)], text: words.join(', ') };
  }).filter(Boolean));
}
