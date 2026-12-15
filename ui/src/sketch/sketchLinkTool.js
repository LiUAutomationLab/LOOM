// Edges of the part brought into a sketch by clicking them, kept linked to it, and what can be done to such a link afterwards: pick another edge
// for one that is gone, or break the link (audit SK-073, SK-074, SK-079, SK-082, SK-083). The server finds the edge (kernel ops/sketch.py
// picked_reference); these functions say which body was clicked, what is asked, and how the answer goes into the sketch.
import { addMidpoint, pointAt, pointsOf } from './sketchModel.js';
import { copyOf, isCopy, readBlock, readCopy, writeBlock, writeCopy } from './blockText.js';
import { freshName } from './sketchTools.js';
import { pathSegments, silhouettePath, underlayPath } from './sketchUnderlay.js';
import { segmentUnder } from './sketchWake.js';
import { newLink, relinked } from './linkedEdges.js';
import { frameOf } from '../sketchProfiles.js';

const bare = source => String(source || '').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');
// The solid a drawn body is in the MT: the model's output it is drawn for (`extrude1.solid`), or null.
export function solidOfMesh(mesh, source) {
  const port = String(mesh?.output_port || mesh?.label || '').split('[')[0];
  return (port && new RegExp(String.raw`\boutput\s+Solid\s+${port}\s+source\s+(?:steps|algorithm)\.(\w+\.\w+)\s*;`).exec(bare(source))?.[1]) || null;
}
// The same body as it was before this sketch: a cut made from the sketch reads the sketch, so an edge of the cut body cannot go into it.
export function solidBefore(source, solid, sketch) {
  if (!sketch || !solid) return solid;
  const reads = readsOf(source);
  let at = solid;
  for (let step = 0; step < 200; step++) {
    const module = at.split('.')[0];
    if (!uses(reads, module, sketch)) return at;
    const from = (reads.get(module) || []).filter(([port]) => ['solid', 'target', 'parent', 'body', 'base'].includes(port)).map(([, value]) => /^\s*(\w+\.\w+)\s*$/.exec(value)?.[1]).find(Boolean);
    if (!from) return null;
    at = from;
  }
  return null;
}
function readsOf(source) {
  const reads = new Map();
  for (const [, module, port, value] of bare(source).matchAll(/(?<![\w.])(\w+)\.(\w+)\s*=\s*([^;]+);/g)) {
    if (!reads.has(module)) reads.set(module, []);
    reads.get(module).push([port, value]);
  }
  return reads;
}
function uses(reads, module, sketch, seen = new Set()) {
  if (module === sketch) return true;
  if (seen.has(module)) return false;
  seen.add(module);
  return (reads.get(module) || []).some(([, value]) => [...value.matchAll(/(?<![\w."])([A-Za-z_]\w*)\.\w+/g)].some(([, next]) => next !== 'inputs' && uses(reads, next, sketch, seen)));
}
export const madeFrom = (source, module, sketch) => Boolean(sketch) && uses(readsOf(source), module, sketch);
// What the model has that a sketch can link to, for the list of the box that asks (SK-080, SK-081): the names of the curves, axes or points.
const GIVES = { pierce: [[/Sketch(es)?\.Sketch(3D)?$/, 'path'], [/Geometry\.Curves\./, 'curve']], curve: [[/Sketch(es)?\.Sketch(3D)?$/, 'path'], [/Geometry\.Curves\./, 'curve']],
  datum: [[/Curves\.Axis|AutoAxis$/, 'axis'], [/TwoPointLine$|LineAlongX$|AngleNormalLine$/, 'line'], [/Sketches\.Sketch$/, 'axis']], spot: [[/Geometry\.Points\./, 'point']],
  derived: [[/Sketches\.(Reference)?Sketch$/, 'plane']] };
export function linkable(source, kind, sketch) {
  return [...bare(source).matchAll(/\bmodule\s+([\w.]+)\s+(\w+)\s*;/g)].flatMap(([, made, name]) => {
    const port = (GIVES[kind] || []).find(([pattern]) => pattern.test(made))?.[1];
    return port && !madeFrom(source, name, sketch) ? [`${name}.${port}`] : [];
  });
}
// The body with a drawn edge under the pointer (`px` away at most), or null: of several bodies with one there, the edge nearest to the eye, which looks
// down on the plane (SK-082: it was the first body of the list, so a hole's rim could link to the plate behind it).
export function bodyUnder(meshes, plane, x, y, toScreen, px = 8) {
  const found = (meshes || []).map(mesh => ({ mesh, segments: pathSegments(underlayPath([mesh], plane).path, silhouettePath([mesh], plane)) }));
  for (const reach of [px / 2, px]) {
    const hits = found.flatMap(({ mesh, segments }) => { const at = segmentUnder(segments, x, y, toScreen, reach); return at < 0 ? [] : [{ mesh, segment: segments[at] }]; });
    if (hits.length < 2) { if (hits.length) return hits[0].mesh; continue; }
    const heights = hits.map(hit => heightOf(hit.mesh, plane, hit.segment)), top = Math.max(...heights);
    return hits[heights.findIndex(height => height > top - 1e-7)].mesh;
  }
  return null;
}
// How far above the plane a drawn piece of a body's outline lies: the highest edge of the body that is drawn there.
function heightOf(mesh, plane, [p, q]) {
  const { u, v, n } = frameOf(plane), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], near = ([a, b], [c, d]) => Math.hypot(a - c, b - d) < 1e-7;
  const spots = mesh.vertices.map(spot => { const d = spot.map((c, i) => c - plane.origin[i]); return [dot(d, u), dot(d, v), dot(d, n)]; });
  let best = -Infinity;
  for (const t of mesh.triangles) for (let i = 0; i < 3; i += 1) {
    const a = spots[t[i]], b = spots[t[(i + 1) % 3]];
    if (near(a, p) && near(b, q) || near(a, q) && near(b, p)) best = Math.max(best, (a[2] + b[2]) / 2);
  }
  return best;
}
// A click on the part, as it is asked: { body, statement, reference, lists, near } or { error }.
export function pickOnPart({ meshes, plane, source, sketch, model, session = {}, profile, faceBody, otherLines = [] }, at, toScreen, scale, { loop = false, px = 8 } = {}) {
  const mesh = bodyUnder(meshes, plane, at.x, at.y, toScreen, px), near = { at: at.raw || at.world, reach: px / scale, take: loop ? 'loop' : 'edge' };
  const faint = otherLines.find(line => segmentUnder(line.slice(1).map((q, i) => [line[i], q]), at.x, at.y, toScreen, px) >= 0);
  if (faint?.from && (!mesh || !meshes.length)) {      // a line of another sketch (SK-080)
    if (madeFrom(source, faint.from, sketch)) return { error: 'That sketch is made from this one, so its lines cannot go into it.' };
    return { body: faint.from, ...newLink(model, session, `${faint.from}.${faint.space ? 'path' : 'plane'}`, faint.space ? 'curve' : 'sketch', profile), near };
  }
  if (!mesh && !faceBody) return { error: 'There is no edge of the part there. Click closer to one.' };
  if (String(mesh?.id || '').startsWith('context:')) return { neighbour: mesh.id, near };      // another part of the assembly this one is edited in (inPlace.js)
  const drawn = (mesh && solidOfMesh(mesh, source)) || faceBody;
  if (!drawn) return { error: 'That body has no name in the model, so its edges cannot be linked. Give it an output first.' };
  const body = solidBefore(source, drawn, sketch);
  if (!body) return { error: 'That body is made from this sketch, so its edges cannot go into it.' };
  return { body, ...newLink(model, session, body, 'face', profile), near };
}
// The answer put in the sketch: { model, text, names }. An edge brought in before is not brought in again.
export function withPicked(model, lists, items, body) {
  const edges = items.filter(item => item.t !== 'point' && item.name), corners = items.filter(item => item.t === 'point');
  const there = linkedTwin(model, edges.length ? edges[0] : corners[0], items);
  if (there && edges.length <= 1) return { model, names: [there], text: `${there} is that ${edges.length ? 'edge' : 'corner'}, and it is in the sketch already.`, known: true };
  return { model: { ...model, ...lists, items: [...model.items, ...items] }, names: (edges.length ? edges : corners).map(item => item.name),
    text: `Brought in ${edges.length ? `${edges.length} edge${edges.length === 1 ? '' : 's'}` : 'the corner'}, linked to ${body}: ${edges.length > 1 ? 'they follow' : 'it follows'} it when it changes.` };
}
// A linked item of the sketch at the same place as `item`, by name. `items`: where the points of `item` are.
function linkedTwin(model, item, items) {
  if (!item) return null;
  const spot = (list, name) => list.find(row => row.t === 'point' && row.name === name), near = (a, b) => a && b && Math.hypot(a.u - b.u, a.v - b.v) < 1e-7;
  if (item.t === 'point') return model.items.find(row => row.t === 'point' && row.linkedStatement && near(row, item))?.name || null;
  const ends = row => [row.a, row.b, row.c].filter(Boolean);
  return model.items.find(row => row.linkedStatement && row.t === item.t && (row.t === 'line' || row.t === 'circle') && ends(row).length === ends(item).length
    && ends(row).every(name => ends(item).some(other => near(spot(model.items, name), spot(items, other)))) && (row.t !== 'circle' || Math.abs(row.r - item.r) < 1e-7))?.name || null;
}

// ---- a link that is there
export const linkOf = (model, name) => model.items.find(item => item.name === name && item.linkedStatement)?.linkedStatement || copyOf(model, name)?.linkedStatement || null;
// What is asked when another edge takes the place of the lost edge `name` (its name and the sizes to it stay).
export function pickForLost(model, name, at, scale, px = 8) {
  const statement = linkOf(model, name);
  return statement ? { statement, near: { at: at.raw || at.world, reach: px / scale, for: name.slice(name.indexOf('.') + 1) } } : null;
}
export const withNewEdge = (model, statement, items) => relinked(model, statement, items);
// Break link: the shapes of the link stay where they are as plain fixed lines. Returns { model, many }.
export function brokenLink(model, name) {
  const statement = linkOf(model, name);
  if (!statement) return null;
  if (copyOf(model, name)) return unlinked(model, statement);
  const items = model.items.map(item => { if (item.linkedStatement !== statement) return item; const { linkedStatement, lost, ...plain } = item; return plain; });
  return { model: { ...model, items }, many: model.items.filter(item => item.linkedStatement === statement && item.t !== 'point' && item.name).length };
}

// The server gives a linked sketch in metres without a unit: once it is the user's own text it reads in mm. Only lengths: a spline's weights and knots have no unit.
const LENGTHS = { point: [2, 3], circle: [3], dim: [3] };
const inMillimetres = row => { const words = String(row).trim().split(/\s+/); return words.map((word, at) => (LENGTHS[words[0]]?.includes(at) && /^-?[\d.]+(e-?\d+)?$/i.test(word) ? `${Number((Number(word) * 1000).toFixed(9))}mm` : word)).join(' '); };
// A derived sketch without its link: a block of this sketch and one copy of it, which can be edited and exploded (SK-115).
function unlinked(model, statement) {
  const mine = model.items.filter(item => item.linkedStatement === statement), copy = readCopy(mine.find(isCopy).text), name = freshName(model, `${copy.name}_block`);
  const items = model.items.map(item => {
    if (item.linkedStatement !== statement) return item;
    const { linkedStatement, ...plain } = item;
    return { ...plain, text: isCopy(item) ? writeCopy({ ...copy, block: name }) : writeBlock(name, readBlock(item).rows.map(inMillimetres)) };
  });
  return { model: { ...model, items }, many: 1, block: name };
}

// ---- SK-082: a point drawn on a corner or an edge of the part
// The clicks that snapped to the part, kept until the point drawn there is in the sketch (a line's first click makes none): { at, kind } each.
export function snapSpot(at) {
  const snapped = at.onBody;
  return snapped && !at.noAuto && !at.point && ['corner', 'centre', 'midpoint', 'edge'].includes(snapped.kind) ? { at: snapped.at, kind: snapped.kind } : null;
}
// The drawn points that lie on a kept spot and are free: [{ spot, point }].
export function snappedPoints(model, spots, tolerance = 1e-8) {
  const held = new Set(model.items.filter(item => ['coincident', 'online'].includes(item.t)).flatMap(item => [item.a, item.b]));
  return spots.flatMap(spot => { const point = pointsOf(model).find(p => !p.fixed && !p.linkedStatement && !held.has(p.name) && Math.hypot(p.u - spot.at[0], p.v - spot.at[1]) < tolerance); return point ? [{ spot, point: point.name }] : []; });
}
// The sketch with the snapped point held to the linked edge or corner `names` came in as, or null when the point has gone since.
export function heldToPart(model, point, name) {
  if (!pointAt(model, point) || !name) return null;
  if (model.items.some(item => item.name === name && item.t === 'point')) return addMidpoint(model, point, name, 'coincident');
  const edge = model.items.find(item => item.name === name && item.t === 'line'), [a, b, p] = [pointAt(model, edge?.a), pointAt(model, edge?.b), pointAt(model, point)];
  const halfway = a && b && Math.hypot((a.u + b.u) / 2 - p.u, (a.v + b.v) / 2 - p.v) < 1e-8;      // snapped to the middle of the edge: it stays in the middle
  return addMidpoint(model, point, name, halfway ? 'midpoint' : 'online');
}
