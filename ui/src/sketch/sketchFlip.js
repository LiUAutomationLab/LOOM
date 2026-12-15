// A minus sign in a size puts it on the other side (dimensioning audit DM-046), and a zero that would make a line vanish is told (DM-048). Horizontal and
// vertical sizes have their own sign (sketchSubmitPrompt.js); here are the straight distances, whose value says nothing about the side.
import { edgesOf, movePoint, pointAt } from './sketchModel.js';

const KINDS = ['gap', 'between', 'distance'];
export const startsNegative = text => /^\s*(?:[A-Za-z_]\w*\s*:?=\s*)?-\s*[\d.]/.test(text || '');

/** The model with the first side of a distance { kind, a, b } on the other side of the second, where the solver then finds it; null when it is held in place. */
export function flipSide(model, { kind, a, b }) {
  if (!KINDS.includes(kind)) return null;
  const line = kind === 'distance' ? null : edgesOf(model).find(edge => edge.name === b), centre = pointAt(model, b);
  const ends = line && [pointAt(model, line.a), pointAt(model, line.b)];
  const across = p => {
    if (kind === 'distance') return { u: 2 * centre.u - p.u, v: 2 * centre.v - p.v };
    const du = ends[1].u - ends[0].u, dv = ends[1].v - ends[0].v, size = du * du + dv * dv, t = ((p.u - ends[0].u) * du + (p.v - ends[0].v) * dv) / size;
    return { u: 2 * (ends[0].u + t * du) - p.u, v: 2 * (ends[0].v + t * dv) - p.v };
  };
  if (kind === 'distance' ? !centre : !ends?.every(Boolean)) return null;
  const moving = kind === 'between' ? (line2 => line2 && [line2.a, line2.b])(edgesOf(model).find(edge => edge.name === a)) : [a];
  if (!moving || moving.some(name => !pointAt(model, name) || pointAt(model, name).fixed)) return null;
  return moving.reduce((made, name) => { const at = across(pointAt(model, name)); return movePoint(made, name, at.u, at.v); }, model);
}

/** The line whose two ends a size of zero would put on each other, or null. */
export const vanishing = (model, { kind, a, b }) => kind === 'distance' ? edgesOf(model).find(edge => edge.t === 'line' && ((edge.a === a && edge.b === b) || (edge.a === b && edge.b === a))) || null : null;
