// An equation curve opened again: its formulas, start, end and steps as they were typed, and the statement written from what is changed.
import { edgesOf, readSketch } from './sketchModel.js';
import { angleNumber, equationText } from './sketchP3Commands.js';

const SCALES = { mm: 0.001, cm: 0.01, in: 0.0254, ft: 0.3048 }, FORM = /^\s*equation\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+"([^"]*)"(?:\s+"([^"]*)")?(.*)$/;
// The curve an edge is, read: { item, name, unit, x, y, t0, t1, n, rest }, or null when it is no equation curve.
export function equationOf(model, edgeName) {
  const made = edgesOf(model).find(row => row.name === edgeName)?.made || edgeName, item = model.items.find(row => row.t === 'raw' && FORM.exec(row.text)?.[1] === made), found = item && FORM.exec(item.text);
  if (!found) return null;
  const [, name, t0, t1, n, one, two, rest] = found, said = /\bunit\s+(\w+)/.exec(rest)?.[1], alone = two === undefined;
  if (said) return { item, name, unit: said, x: alone ? '' : one, y: alone ? one : two, t0, t1, n, rest };
  const unit = Object.keys(SCALES).find(key => [one, two ?? one].every(text => text.startsWith('(') && text.endsWith(`)*${SCALES[key]}`))) || 'm', typed = text => (unit === 'm' ? text : text.slice(1, -`)*${SCALES[unit]}`.length));
  return { item, name, unit, x: alone ? '' : typed(one), y: typed(alone ? one : two), t0, t1, n, rest };
}
// What the box gives back, as the statement. Formulas that name their own unit keep it, and a fit tolerance stays.
function written(found, answers) {
  const said = /\bunit\s+\w+/.test(found.rest), clean = text => String(text ?? '').replace(/"/g, '').trim(), fresh = equationText(found.name, answers, said ? 'm' : found.unit);
  if (!said) return `${fresh}${found.rest}`;
  return `${fresh.slice(0, fresh.indexOf('"'))}${[answers.x, answers.y].map(clean).filter(Boolean).map(text => `"${text}"`).join(' ')}${found.rest}`;
}
export const equationFields = ({ x, y, t0, t1, n }) => [{ key: 'x', label: 'x(t), or empty: y from x', value: x }, { key: 'y', label: 'y(t)', value: y }, { key: 't0', label: 'Start', value: t0 }, { key: 't1', label: 'End', value: t1 }, { key: 'n', label: 'Steps', value: n }];
export function editEquation(model, edgeName) {
  const found = equationOf(model, edgeName);
  if (!found) return { error: 'That curve is not in the sketch any more.' };
  return { title: `Equation curve (${found.unit})`, ask: equationFields(found), finish(current, answers) {
    const now = equationOf(current, found.name);
    if (!now) return { error: 'That curve is not in the sketch any more.' };
    if (!Number.isFinite(angleNumber(answers.t0)) || !Number.isFinite(angleNumber(answers.t1))) return { error: 'Start and End are numbers; pi works too (2*pi).' };
    if (!String(answers.y ?? '').trim()) return { error: 'Type a formula for y.' };
    const [item] = readSketch([written(now, answers)]).items;
    return { ...current, items: current.items.map(row => (row === now.item ? item : row)) };
  } };
}
// The points along the curve are fixed places, not points of the drawing: only its two ends are shown and snapped to (all 49 covered it, and it could not be clicked).
export function alongEquations(model, points) {
  const curves = model.items.filter(row => row.t === 'raw' && row.text.trim().startsWith('equation ')).map(row => row.text.trim().split(/\s+/)[1]);
  if (!curves.length) return points;
  const last = new Map();
  for (const p of points) { const [, name, at] = /^(\w+)\.q(\d+)$/.exec(p.name) || []; if (name && curves.includes(name)) last.set(name, Math.max(last.get(name) ?? 0, Number(at))); }
  return points.flatMap(p => { const [, name, at] = /^(\w+)\.q(\d+)$/.exec(p.name) || []; return !last.has(name) ? [p] : at === '0' || Number(at) === last.get(name) ? [{ ...p, end: true }] : []; });
}
