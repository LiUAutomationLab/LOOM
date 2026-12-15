import { ORIGIN, addDimension, applySolved, dimBase, setAngle, edgesOf, pairDimension, pointAt, pointsOf } from './sketchModel.js';
import { addStatements } from './sketchTools.js';

// Fully Define Sketch (S-m): dimensions are added, one at a time, until the solver reports no free degrees of freedom. Each loose point gets its distance from the origin across
// and then up (ordinate dimensions from the origin, the way SolidWorks' Fully Define Sketch baselines them), each loose circle or arc its radius; a dimension the solver says repeats
// what is held already, or that breaks the sketch, is taken out again. `solveOnce(model)` returns the solver's answer ({ solved, dof, loose_points, loose_edges, redundant, failed,
// points, radii }); `only` (names of points) limits the work to the points of new shapes (the "Dimension new shapes fully" option). Pure but for that call: ui/test-sketch-fulldefine.mjs.

const mm = value => `${Number((Math.abs(value) * 1000).toFixed(3))} mm`;

// Audit SK-039 (2026-12-08): the options of SolidWorks' Fully Define Sketch. `relations`: first add the relations the drawing nearly keeps
// (the solver's AutoConstrain suggestions), then dimension. `scheme`: 'baseline' (each point from the datum), 'chain' (each from the one
// before it, left to right and bottom to top) or 'ordinate' (as baseline, drawn as ordinates: placeOutside marks them). `datumH` / `datumV`:
// the point the across (dx) and the up (dy) values are measured from (the origin unless another is chosen). `side`: where placeOutside
// puts the values, 'above' (rows above, columns right) or 'below' (rows below, columns left).
export const FULL_DEFINE_DEFAULTS = { relations: true, scheme: 'baseline', datumH: ORIGIN, datumV: ORIGIN, side: 'above', slanted: false };
export const FULL_DEFINE_SCHEMES = [['baseline', 'Baseline: each from the datum'], ['chain', 'Chain: each from the one before'], ['ordinate', 'Ordinate: from the datum']];
export const FULL_DEFINE_SIDES = [['above', 'Above and to the right'], ['below', 'Below and to the left']];
export function fullDefineOptions(values = {}) {
  const out = { ...FULL_DEFINE_DEFAULTS, ...values };
  return { relations: out.relations !== false, scheme: FULL_DEFINE_SCHEMES.some(([id]) => id === out.scheme) ? out.scheme : 'baseline',
    datumH: out.datumH || ORIGIN, datumV: out.datumV || ORIGIN, side: out.side === 'below' ? 'below' : 'above', slanted: out.slanted === true };
}

// The suggestions that touch the points being worked on (all of them when `only` is null): a statement's names are its words after the first.
function touching(model, texts, only) {
  if (!only) return texts;
  const ends = name => { const edge = edgesOf(model).find(row => row.name === name); return edge ? [edge.a, edge.b, edge.c, ...(edge.points || [])].filter(Boolean) : [name]; };
  return texts.filter(text => text.trim().split(/\s+/).slice(1).some(name => ends(name).some(point => only.has(point))));
}

export async function fullyDefine(model, solveOnce, { only = null, limit = 300, relations = false, scheme = 'baseline', datumH = ORIGIN, datumV = ORIGIN, slanted = false } = {}) {
  let m = model, added = 0, related = 0, answer = await solveOnce(m);
  if (!answer || !answer.solved) return { model, added: 0, relations: 0, dof: answer?.dof ?? null, stopped: 'The sketch does not solve yet: fix the conflict first.' };
  m = applySolved(m, answer.points, answer.radii, answer.ellipses, answer);
  const skipped = new Set(), redundantNow = a => (a.redundant || []).length;
  const better = result => result && result.solved && redundantNow(result) <= redundantNow(answer) && result.dof < answer.dof;
  // the relation step: all the suggestions at once, else one at a time (a pair of them can repeat each other)
  const offered = relations ? touching(m, answer.suggest || [], only) : [];
  if (offered.length && answer.dof > 0) {
    const all = addStatements(m, offered), result = await solveOnce(all);
    if (better(result)) { m = applySolved(all, result.points, result.radii, result.ellipses, result); answer = result; related = offered.length; }
    else for (const text of offered) {
      if (!(answer.dof > 0)) break;
      const one = addStatements(m, [text]), tried = await solveOnce(one);
      if (better(tried)) { m = applySolved(one, tried.points, tried.radii, tried.ellipses, tried); answer = tried; related++; }
    }
  }
  // a datum is a point, or an upright (across) or level (up) line, measured from its first end (DM-043)
  const datum = name => { const line = edgesOf(m).find(row => row.name === name && (row.t === 'line' || row.t === 'axis')), end = line ? line.a : name; return end && pointAt(m, end) ? end : ORIGIN; };
  let fromH = datum(datumH), fromV = datum(datumV);      // chain: the point the next value runs from
  for (let step = 0; step < limit && answer.dof > 0; step++) {
    const loosePoints = (answer.loose_points || []).filter(name => name !== ORIGIN && !skipped.has(`p:${name}`) && (!only || only.has(name)) && pointAt(m, name));
    const looseRounds = (answer.loose_edges || []).filter(name => !skipped.has(`e:${name}`) && edgesOf(m).some(edge => edge.name === name && (edge.t === 'circle' || edge.t === 'arc')));
    let trials = [];
    if (loosePoints.length) {
      if (scheme === 'chain') loosePoints.sort((x, y) => { const a = pointAt(m, x), b = pointAt(m, y); return a.u - b.u || a.v - b.v; });      // left to right, so the chain runs on
      const name = loosePoints[0], p = pointAt(m, name);
      const refH = scheme === 'chain' ? fromH : datum(datumH), refV = scheme === 'chain' ? fromV : datum(datumV);
      const h = refH === name ? ORIGIN : refH, v = refV === name ? ORIGIN : refV, ph = pointAt(m, h), pv = pointAt(m, v);
      trials = [{ key: `p:${name}`, axis: 'h', make: () => pairDimension(m, h, name, 'dx', mm(p.u - ph.u)) }, { key: `p:${name}`, axis: 'v', make: () => pairDimension(m, v, name, 'dy', mm(p.v - pv.v)) }];
      // a slanted line from a point that is held already: its length and its angle
      const loose = new Set(answer.loose_points || []), line = slanted && edgesOf(m).find(row => row.t === 'line' && (row.a === name ? !loose.has(row.b) : row.b === name && !loose.has(row.a)));
      if (line) {
        const a = pointAt(m, line.a), b = pointAt(m, line.b), turn = Math.atan2(b.v - a.v, b.u - a.u) * 180 / Math.PI;
        if (Math.abs(turn % 90) > 0.5 && Math.abs(turn % 90) < 89.5) trials = [{ make: () => addDimension(m, { kind: 'distance', a: line.a, b: line.b }, mm(Math.hypot(b.u - a.u, b.v - a.v))) },
          { make: () => setAngle(m, line, null, `${Number((((turn % 180) + 180) % 180).toFixed(3))} deg`) }];
      }
      skipped.add(`p:${name}`);
      if (scheme === 'chain') { fromH = name; fromV = name; }
    } else if (looseRounds.length) {
      const edge = edgesOf(m).find(row => row.name === looseRounds[0]), c = pointAt(m, edge.c);
      let r = edge.r;
      if (edge.t === 'arc') { const s = pointAt(m, edge.a); r = Math.hypot(s.u - c.u, s.v - c.v); }
      trials = [{ key: `e:${edge.name}`, make: () => (edge.t === 'circle' ? addDimension(m, { kind: 'diameter', edge: edge.name }, mm(2 * r)) : addDimension(m, { kind: 'radius', edge: edge.name }, mm(r))) }];
      skipped.add(`e:${edge.name}`);
    } else break;
    for (const trial of trials) {
      const candidate = trial.make();
      if (candidate === m) continue;
      const result = await solveOnce(candidate);
      if (better(result)) { m = applySolved(candidate, result.points, result.radii, result.ellipses, result); answer = result; added++; }
    }
  }
  return { model: m, added, relations: related, dof: answer.dof, stopped: answer.dof > 0 ? 'Some freedom is left that a dimension from the datum cannot remove (a relation is missing, or a shape is held by another).' : '' };
}

// The values Fully define added, put in rows outside the outline (SolidWorks puts them there; they used to sit on the shape, one on a
// filleted corner: sketch pass 11, again 2026-11-25, the user picked this). The across (dx) values go in rows above the sketch and the up (dy)
// values in columns to its right, the shortest nearest, as many to a row as fit side by side. `px` is one screen pixel on the plane (1 / the
// view's scale), so the rows keep their spacing on screen. Radii stay by their circles. Only the added dimensions move (fullyDefine appends).
// SK-039: `side` 'below' puts the rows below the sketch and the columns to its left; `ordinate` draws them as ordinates.
export function placeOutside(before, after, px, { first = 34, step = 24, width = 78, side = 'above', ordinate = false } = {}) {
  const had = before.items.filter(item => item.t === 'dim').length;
  const added = new Set(after.items.filter(item => item.t === 'dim').slice(had).filter(item => (item.kind === 'dx' || item.kind === 'dy') && !item.at));
  if (!added.size) return after;
  const spots = [[0, 0], ...pointsOf(after).map(p => [p.u, p.v])];
  for (const edge of edgesOf(after)) { const c = pointAt(after, edge.c), r = edge.t === 'circle' ? edge.r : 0; if (c && r > 0) spots.push([c.u - r, c.v - r], [c.u + r, c.v + r]); }
  const below = side === 'below', sign = below ? -1 : 1;
  const top = below ? Math.min(...spots.map(p => p[1])) : Math.max(...spots.map(p => p[1])), right = below ? Math.min(...spots.map(p => p[0])) : Math.max(...spots.map(p => p[0]));
  const placed = new Map(), span = item => { const a = pointAt(after, item.a), b = pointAt(after, item.b); return a && b ? Math.abs(item.kind === 'dx' ? b.u - a.u : b.v - a.v) : 0; };
  for (const kind of ['dx', 'dy']) {
    const rows = [];      // each row: the places along it already taken
    for (const item of [...added].filter(row => row.kind === kind).sort((x, y) => span(x) - span(y))) {
      const base = dimBase(after, item); if (!base) continue;
      const along = kind === 'dx' ? base[0] : base[1], room = (kind === 'dx' ? width : 22) * px;
      let row = rows.findIndex(taken => taken.every(other => Math.abs(other - along) >= room));
      if (row < 0) { rows.push([]); row = rows.length - 1; }
      rows[row].push(along);
      const out = sign * (first + row * (kind === 'dx' ? step : width)) * px;
      placed.set(item, kind === 'dx' ? [0, top + out - base[1]] : [right + out - base[0], 0]);
    }
  }
  return { ...after, items: after.items.map(item => placed.has(item) ? { ...item, at: placed.get(item), ...(ordinate ? { ordinate: true } : {}) } : item) };
}

// The dimensions `after` has and `before` does not, as readable lines for the preview list the user accepts before they are kept (fullyDefine only appends).
export function addedDimensionLines(before, after) {
  const had = before.items.filter(item => item.t === 'dim').length;
  return after.items.filter(item => item.t === 'dim').slice(had).map(item => {
    const raw = String(item.value ?? ''), value = raw.startsWith('#') ? after.dims[Number(raw.slice(1))] : raw;
    const where = item.kind === 'dx' ? `${item.a} to ${item.b}, across` : item.kind === 'dy' ? `${item.a} to ${item.b}, up` : item.kind === 'radius' || item.kind === 'diameter' ? `${item.kind} of ${item.edge}` : item.kind === 'distance' ? `length ${item.a} to ${item.b}` : `${item.kind} ${item.a ?? ''} ${item.b ?? ''}`.trim();
    return `${where}: ${value}`;
  });
}
// SK-039: the relations Fully define added (the items after `before`'s that are not dimensions or shapes), in words, for the proposal list.
const SHAPES = ['point', 'line', 'axis', 'arc', 'circle', 'ellipse', 'spline', 'dim', 'raw'];
export function addedRelationLines(before, after) {
  return after.items.slice(before.items.length).filter(item => !SHAPES.includes(item.t)).map(item => `${item.t[0].toUpperCase()}${item.t.slice(1)}: ${(item.refs || [item.a, item.b, item.c, item.edge, item.line].filter(Boolean)).join(', ')}`);
}

// The fields of the Fully define box (the proposal list is shown under them and follows them). `points`: the sketch's point names.
export function fullDefineFields(options, points = [], lines = { upright: [], level: [] }) {
  const o = fullDefineOptions(options), datums = [[ORIGIN, 'Origin'], ...points.filter(name => name !== ORIGIN).map(name => [name, `Point ${name}`])];
  const across = [...datums, ...lines.upright.map(name => [name, `Line ${name}`])], up = [...datums, ...lines.level.map(name => [name, `Line ${name}`])];
  return [
    { key: 'relations', type: 'check', label: 'Relations first (those the drawing nearly keeps)', value: o.relations },
    { key: 'scheme', type: 'select', label: 'Dimensions', options: FULL_DEFINE_SCHEMES, value: o.scheme },
    { key: 'datumH', type: 'select', label: 'Across from (horizontal datum)', options: across, value: across.some(([id]) => id === o.datumH) ? o.datumH : ORIGIN },
    { key: 'datumV', type: 'select', label: 'Up from (vertical datum)', options: up, value: up.some(([id]) => id === o.datumV) ? o.datumV : ORIGIN },
    { key: 'slanted', type: 'check', label: 'Slanted lines by length and angle', value: o.slanted },
    { key: 'side', type: 'select', label: 'Values placed', options: FULL_DEFINE_SIDES, value: o.side },
  ];
}

// The lines a size can be measured from: { upright, level }, by name (within a hundredth of a degree).
export function datumLines(model) {
  const out = { upright: [], level: [] };
  for (const row of edgesOf(model)) {
    const a = (row.t === 'line' || row.t === 'axis') && pointAt(model, row.a), b = a && pointAt(model, row.b); if (!b) continue;
    const du = Math.abs(b.u - a.u), dv = Math.abs(b.v - a.v);
    if (du < dv * 1.7e-4) out.upright.push(row.name); else if (dv < du * 1.7e-4) out.level.push(row.name);
  }
  return out;
}

// The points of the named edges (what "Selected entities" limits the work to), or null when nothing is named so the whole sketch is meant.
export function pointsOfEdges(model, names = []) {
  if (!names.length) return null;
  const out = new Set();
  for (const edge of model.items) {
    if (!names.includes(edge.name)) continue;
    for (const key of ['a', 'b', 'c']) if (edge[key]) out.add(edge[key]);
    for (const point of edge.points || []) out.add(point);
  }
  return out.size ? out : null;
}
