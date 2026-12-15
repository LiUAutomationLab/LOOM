// A part edited in its place in the assembly (gap audit 2026-12-13: AS-010, AS-011, SK-135, DM-134). The part's own file is open in its own tab, so its
// tools, tree, sketches and undo are the usual ones; the other parts are drawn behind it, faded, in its coordinates. What is brought in from them waits
// here until Finish gives it to the assembly as a link. The server does the work: mtstudio/studio/in_place.py and in_place_links.py.
import { useSyncExternalStore } from 'react';

let state = null;
const heard = new Set();
export const inPlace = () => state;
export function setInPlace(next) { state = next; heard.forEach(tell => tell()); }
const listen = tell => { heard.add(tell); return () => heard.delete(tell); };
export const useInPlace = () => useSyncExternalStore(listen, inPlace);

export const startInPlace = detail => window.dispatchEvent(new CustomEvent('mt-in-place', { detail }));
export const isNeighbour = id => String(id || '').startsWith('context:');

const NONE = [];
/** The other parts of the assembly, for the views of this file; none for any other file. */
export const neighboursOf = (place, path) => (place && place.file === path ? place.meshes : NONE);
export function withNeighbours(wireframe, place, path) {
  const meshes = neighboursOf(place, path);
  return meshes.length && wireframe ? { ...wireframe, meshes: [...(wireframe.meshes || []), ...meshes.map(mesh => ({ ...mesh, ghost: true }))] } : wireframe;
}
/** What a measurement needs to read the other parts too; nothing for any other file. */
export const measureContext = (path, place = state) => (place && place.file === path ? { context: { assembly: place.assembly, name: place.name, source: place.source } } : {});

const REFERENCES = { corner: input => `inputs.${input}[0]`, edge: input => `${input}_curve.curve`, axis: input => `${input}_line.line`, face: input => `${input}_plane.plane` };
export const READS = { corner: 'spot', edge: 'curve', axis: 'datum', face: 'plane' };
export const referenceOf = (take, input) => REFERENCES[take](input);
const samePoints = (a = [], b = []) => a.length > 0 && a.length === b.length && a.every((point, index) => point.every((value, axis) => Math.abs(value - b[index][axis]) < 1e-9));
export const hasInput = (source, input) => new RegExp(String.raw`\bparameter\s+List<Point>\s+${input}\b`).test(String(source || ''));
const METRES = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
/** The places the part's own file keeps for its inputs: [{ input, points }] in metres. */
export function keptInputs(source) {
  return [...String(source || '').matchAll(/\bparameter\s+List<Point>\s+(\w+)\b([^;]*);/g)].map(([, input, rest]) => ({ input,
    points: [...rest.matchAll(/coordinates\s*:\s*\[([^\]]*)\]/g)].map(([, text]) => text.split(',').map(item => { const found = /^\s*(-?[\d.]+(?:e[-+]?\d+)?)\s*(mm|cm|m|in|ft)\s*$/.exec(item); return found ? Number(found[1]) * METRES[found[2]] : NaN; })) }));
}
/** The input that has this thing already: { input, linked }, or null. `linked` false: the part has it, but nothing in the assembly gives it (the link was
 * refused, broken or undone there), so Finish links it again instead of the part getting a second input for one edge. */
export function broughtBefore(place, picked, source) {
  const from = String(picked.target || picked.neighbour || '').split('.')[0], whose = item => !from || (item.picked ? String(item.picked.target || item.picked.neighbour || '').split('.')[0] : item.reads) === from;
  const taken = [...(place.pending || []), ...(place.links || [])].filter(item => hasInput(source, item.input));
  const row = taken.find(item => samePoints(item.points || item.picked?.points, picked.points) && whose(item));
  if (row) return { input: row.input, linked: true };
  const step = input => picked.take === 'corner' || new RegExp(String.raw`\b${referenceOf(picked.take, input).split('.')[0]}\.`).test(source);
  const free = keptInputs(source).find(item => !taken.some(other => other.input === item.input) && !(place.given || []).includes(item.input) && samePoints(item.points, picked.points) && step(item.input));
  return free ? { input: free.input, linked: false } : null;
}
/** What Finish links: each once, without the ones undone in the part. */
export const toLink = (place, source) => (place?.pending || []).filter((row, index, rows) => hasInput(source, row.input) && rows.findIndex(item => item.input === row.input) === index);

/** The lines under the part's name: where else it is used, and what the assembly gives it that its own file does not show. */
export function placeNotes(place) {
  const notes = [], names = rows => (rows.length > 4 ? `${rows.slice(0, 4).join(', ')} and ${rows.length - 4} more` : rows.join(', '));
  const files = (place.elsewhere || []).map(path => path.split('/').pop().replace(/\.mt$/, ''));
  if (place.here?.length) notes.push(`Also used here as ${names(place.here)}: it changes too.`);
  if (files.length) notes.push(`Also used in ${names(files)}: it changes there too.`);
  if (place.given?.length) notes.push(`The assembly sets ${names(place.given)}. Here the part has its own value${place.given.length > 1 ? 's' : ''}.`);
  if (place.left_out) notes.push(`${place.left_out} ${place.left_out === 1 ? 'body is' : 'bodies are'} not shown: the assembly is too large.`);
  return notes;
}
