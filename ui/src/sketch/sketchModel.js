// A sketch as the editor holds it: the ordered statements of the MT Sketch module, as objects, and the list of dimension
// expressions they refer to (#0, #1 ...). Everything here is pure: each edit returns a new model. The grammar and the
// solver live in mtstudio/kernel/sketch.py; this file only reads and writes the statements.

export const ORIGIN = 'O';
// Rules that name lines (or circles) rather than points: how they are stored, written, and dropped when an edge goes. `construction` marks
// edges that only help the solver (drawn dashed, not part of the profile).
export const EDGE_RULES = ['horizontal', 'vertical', 'parallel', 'perpendicular', 'equal', 'tangent', 'construction', 'fixcurve'];
export const TOUCH_SIDES = ['inside', 'outside'];      // `tangent E F inside`: the last word is how they touch, not a shape
export const POINT_LINE_RULES = ['midpoint', 'online'];
// Statements kept as typed (raw) whose every word after the head names a shape or point, none made by them: `weight E P W`, `oneway L`,
// `concentric E F` ... (a shorthand's first word is its new name instead). Deleting what they name deletes them.
const NAMES_ONLY = new Set(['infinite', 'oneway', 'weight', 'concentric', 'collinear', 'bisect', 'along', 'smooth', 'curvature', 'flow', 'equallength']);     // a point and a line (a midpoint may name two points instead: `c`)
// Shorthands the server writes out as plain statements (rectangle R ..., slot S ..., polygon P ..., ellipse E ...): the editor keeps them
// as typed (raw items) and draws what the solver returns for their parts.
import { noteWords, takeNote } from './sketchDimText.js';
import { LENGTH_UNITS } from '../mtLexicon.js';
import { addUnits, lookupFor, withPrefix } from '../expressionHints.js';
import { keepSizeName, sizeBody, sizeName } from './sizeName.js';
import { usedInWords } from './sketchWords.js';
import { evaluateExpression } from '../mtValues.js';
import { isPattern, readPatternItem, skipCopies, writePatternItem } from './sketchPatternItem.js';
import { placementKind } from './sketchInput.js';
import { copiesAt, copyHeld, copyOf, holdCopy, isBlock, isCopy } from './blockText.js';
import { angleShown, lengthShown, lengthValue, mtLength } from '../format.js';
export const SHORTHANDS = ['rectangle', 'slot', 'polygon'];      // and an ellipse whose sizes are #i entries
const round = value => String(Number(Number(value).toFixed(9)));
// A length the editor writes: millimetres with the unit (`47.5mm`), so a sketch reads in the unit the editor shows, never bare metres.
const length = value => mtLength(value, 6);            // the one MT writer (format.js, audit X-001)
const placeLength = value => mtLength(value, 1);

export function emptySketch() { return { items: [], dims: [], angles: [] }; }

// A length in a statement: metres as a bare number, or a number with a unit straight after it (47.5mm, 2in), as the solver reads it. NaN otherwise.
export function lengthOf(text) {
  if (text === undefined || String(text).trim() === '') return NaN;
  if (Number.isFinite(Number(text))) return Number(text);
  const match = /^(.*?\d\.?)([A-Za-z]+)$/.exec(String(text).trim());
  return match && LENGTH_UNITS[match[2]] !== undefined && Number.isFinite(Number(match[1])) ? Number(match[1]) * LENGTH_UNITS[match[2]] : NaN;
}

// A statement the editor cannot read as one of its own (an unknown word, a missing field, an extra token, a number that is not a number) is kept
// as it was typed, as a `raw` item: it is written back unchanged, so nothing the user wrote is lost, and the server answers it with its own message.
const finite = text => Number.isFinite(lengthOf(text));
export function readSketch(entities = [], dimensions = [], angles = []) {
  const items = [];
  for (const text of Array.isArray(entities) ? entities : []) {
    if (typeof text !== 'string') continue;
    const t = text.trim().split(/\s+/);
    if (!t[0]) continue;
    // `... at DU DV` after a dimension: where its value is drawn, from the middle of what it measures (the two points' midpoint, the circle's
    // centre), in the sketch's lengths. Only the editor reads it; the solver leaves it out.
    let at = null, ordinate = false;
    const note = t[0] === 'dim' || t[0] === 'ref' ? takeNote(t) : null;      // DM-095: tolerance, text and decimals, the last words
    // `... at DU DV ordinate`: a dx or dy drawn as an ordinate (Dimension > Ordinate): a leader from its second point to the value. `flip`: the
    // arrowheads the other way (audit SK-058); `hidden`: this one dimension not drawn (SK-060). Words of the drawing, each once, after the place.
    const shown = (t[0] === 'dim' || t[0] === 'ref') ? shownWords(t) : [];
    if (shown.length) { ordinate = shown.includes('ordinate'); t.length -= shown.length; }
    if ((t[0] === 'dim' || t[0] === 'ref') && t.length >= 6 && t[t.length - 3] === 'at' && finite(t[t.length - 2]) && finite(t[t.length - 1])) {
      at = [lengthOf(t[t.length - 2]), lengthOf(t[t.length - 1])]; t.length -= 3;
    }
    // `... condition min K [max L]` after a distance (audit SK-010): to the near (min) or far (max) side of circle or arc K centred on one of its
    // points, not the centre. Kept as `arcs: [{ condition, edge }]`; anything else after `condition` leaves the statement as typed.
    let arcs = null;
    const cut = (t[0] === 'dim' || t[0] === 'ref') && (t[1] === 'distance' || t[1] === 'gap') ? t.indexOf('condition') : -1;
    if (cut > 0) {
      const words = t.slice(cut + 1), pairs = [];
      for (let i = 0; i + 1 < words.length; i += 2) pairs.push({ condition: words[i], edge: words[i + 1] });
      if (words.length && words.length % 2 === 0 && pairs.every(row => ['centre', 'min', 'max'].includes(row.condition))) { arcs = pairs; t.length = cut; }
    }
    // `ref distance P Q`: a driven (reference) dimension, read as the same dimension with a value of nothing and marked
    const driven = t[0] === 'ref' && t.length >= 3;
    if (driven) { t[0] = 'dim'; t.push('0'); }
    let n = t.length, item = null;
    let way = null;      // `dim angle L M D back|ahead` (audit DM-006): the way of the last line the angle is to
    if (t[0] === 'dim' && t[1] === 'angle' && !driven && n > 4 && ['back', 'ahead'].includes(t[n - 1])) { way = t.pop(); n -= 1; }
    if (t[0] === 'point') { if ((n === 4 || (n === 5 && t[4] === 'fixed')) && finite(t[2]) && finite(t[3])) item = { t: 'point', name: t[1], u: lengthOf(t[2]), v: lengthOf(t[3]), fixed: t[4] === 'fixed' }; }
    else if (t[0] === 'line' || t[0] === 'axis') { if (n === 4) item = { t: t[0], name: t[1], a: t[2], b: t[3] }; }
    else if (t[0] === 'arc') { if (n === 5 || (n === 6 && t[5] === 'cw')) item = { t: 'arc', name: t[1], c: t[2], a: t[3], b: t[4], cw: t[5] === 'cw' }; }
    else if (t[0] === 'circle') { if (n === 4 && finite(t[3])) item = { t: 'circle', name: t[1], c: t[2], r: lengthOf(t[3]) }; }
    else if (t[0] === 'spline') { if (n >= 4) item = readSpline(t); }
    else if (t[0] === 'ellipse') { if ((n === 5 || (n === 6 && Number.isFinite(Number(t[5])))) && finite(t[3]) && finite(t[4])) item = { t: 'ellipse', name: t[1], c: t[2], rx: lengthOf(t[3]), ry: lengthOf(t[4]), turn: n === 6 ? Number(t[5]) : 0 }; }
    else if (EDGE_RULES.includes(t[0])) { if (n >= 2) item = { t: t[0], refs: t.slice(1) }; }
    else if (t[0] === 'midpoint' && n === 4) item = { t: 'midpoint', a: t[1], b: t[2], c: t[3] };
    else if (POINT_LINE_RULES.includes(t[0])) { if (n === 3) item = { t: t[0], a: t[1], b: t[2] }; }
    else if (t[0] === 'symmetric') { if (n === 4) item = { t: 'symmetric', a: t[1], b: t[2], line: t[3] }; }
    else if (t[0] === 'fix') { if (n === 2) item = { t: 'fix', a: t[1] }; }
    else if (t[0] === 'coincident') { if (n === 3) item = { t: 'coincident', a: t[1], b: t[2] }; }
    else if (t[0] === 'fillet') { if (n === 5) item = { t: 'fillet', name: t[1], a: t[2], b: t[3], value: t[4] }; else if (n === 4) item = { t: 'fillet', name: t[1], p: t[2], value: t[3] }; }
    else if (t[0] === 'dim' && (t[1] === 'radius' || t[1] === 'diameter')) { if (n === 4) item = { t: 'dim', kind: t[1], edge: t[2], value: t[3] }; }
    else if (t[0] === 'dim' && t[1] === 'angle') { if (n === 5) item = { t: 'dim', kind: 'angle', a: t[2], b: t[3], value: t[4] }; else if (n === 4) item = { t: 'dim', kind: 'angle', a: t[2], b: null, value: t[3] }; }
    else if (t[0] === 'dim' && t[1] === 'corner') { if (n === 5) item = { t: 'dim', kind: 'corner', a: t[2], b: t[3], value: t[4] }; }
    else if (t[0] === 'dim' && ['dx', 'dy', 'distance', 'gap', 'between'].includes(t[1])) { if (n === 5) item = { t: 'dim', kind: t[1], a: t[2], b: t[3], value: t[4] }; }
    else if (t[0] === 'dim' && (t[1] === 'arclength' || t[1] === 'arcangle' || t[1] === 'major' || t[1] === 'minor')) { if (n === 4) item = { t: 'dim', kind: t[1], edge: t[2], value: t[3] }; }
    // audit SK-057 (round 3): the length of a path of edges, and an angle doubled about a centre line (sketch.py)
    else if (t[0] === 'dim' && t[1] === 'pathlength') { if (n >= 4) item = { t: 'dim', kind: 'pathlength', edges: t.slice(2, -1), value: t[n - 1] }; }
    else if (t[0] === 'dim' && t[1] === 'doubleangle') { if (n === 5) item = { t: 'dim', kind: 'doubleangle', a: t[2], b: t[3], value: t[4] }; }
    else if (t[0] === 'dim' && t[1] === 'anglepts') { if (n === 6) item = { t: 'dim', kind: 'anglepts', a: t[2], b: t[3], c: t[4], value: t[5] }; }
    if (way && item) item.way = way;
    if (driven && item?.t === 'dim') { item = { ...item, driven: true }; delete item.value; }
    if (at && item?.t === 'dim') item = { ...item, at, ...(ordinate ? { ordinate: true } : {}), ...(shown.includes('flip') ? { flip: true } : {}), ...(shown.includes('hidden') ? { hidden: true } : {}) };
    if (arcs && item?.t === 'dim') item = { ...item, arcs };
    if (note && item?.t === 'dim') item = { ...item, note };
    items.push(driven && item?.t !== 'dim' ? { t: 'raw', text: text.trim() } : item || { t: 'raw', text: text.trim() });
  }
  readAcross(items);
  return { items, dims: (Array.isArray(dimensions) ? dimensions : []).map(String), angles: (Array.isArray(angles) ? angles : []).map(String) };
}

// The drawing words after `at DU DV` (as the solver reads them, sketch.py _SHOWN_AS): [] when there are none, or they do not follow a place.
export const SHOWN_AS = ['ordinate', 'flip', 'hidden'];
function shownWords(t) {
  let words = 0;
  while (t.length - words >= 7 && SHOWN_AS.includes(t[t.length - 1 - words]) && !t.slice(t.length - words).includes(t[t.length - 1 - words])) words += 1;
  return words && t[t.length - 3 - words] === 'at' ? t.slice(t.length - words) : [];
}

// `spline NAME P1 ... Pn [handle P D ...]`: the fit points, and the tangent handles (P15) as [[point, direction text], ...]; a spline whose
// handles cannot be read is null (kept as typed). `handle P D pull W` (audit SK-069) keeps W as a third entry: [point, direction, pull].
function readSpline(t) {
  const first = t.indexOf('handle', 2), points = first < 0 ? t.slice(2) : t.slice(2, first), handles = [];
  for (let i = first; first >= 0 && i < t.length; i += 3) {
    if (t[i] !== 'handle' || i + 2 >= t.length) return null;
    if (t[i + 3] === 'pull') {
      if (i + 4 >= t.length) return null;
      handles.push([t[i + 1], t[i + 2], t[i + 4]]); i += 2;
    } else handles.push([t[i + 1], t[i + 2]]);
  }
  if (points.length < 2) return null;
  return handles.length ? { t: 'spline', name: t[1], points, handles } : { t: 'spline', name: t[1], points };
}

// A whole width across a centre line (DM-013): the size is the whole, and the statement holds half of it, `dim dx O p #0*0.5`. Kept as `across`, with the
// plain entry as its value. Other halves (a rectangle written out) stay as typed. An ellipse's half-axis written so is its whole width.
const ACROSS = /^(#\d+)\*0?\.5$/;
function readAcross(items) {
  if (!items.some(item => item.t === 'dim' && ACROSS.test(String(item.value)))) return;
  const helps = new Set(items.flatMap(item => (item.t === 'construction' ? item.refs : []))), middles = new Set(items.flatMap(item => (item.t === 'axis' || (item.t === 'line' && helps.has(item.name)) ? [item.name, item.a, item.b] : [])));
  items.forEach((item, index) => {
    const entry = item.t === 'dim' && ACROSS.exec(String(item.value))?.[1];
    if (entry && (['major', 'minor'].includes(item.kind) || (['dx', 'dy', 'distance', 'gap', 'between'].includes(item.kind) && (middles.has(item.a) || middles.has(item.b))))) items[index] = { ...item, value: entry, across: true };
  });
}

export function writeItem(written) {
  const item = written.across && !written.driven ? { ...written, value: `${written.value}*0.5` } : written;
  switch (item.t) {
    case 'point': return `point ${item.name} ${length(item.u)} ${length(item.v)}${item.fixed ? ' fixed' : ''}`;
    case 'line': case 'axis': return `${item.t} ${item.name} ${item.a} ${item.b}`;
    case 'arc': return `arc ${item.name} ${item.c} ${item.a} ${item.b}${item.cw ? ' cw' : ''}`;
    case 'circle': return `circle ${item.name} ${item.c} ${length(item.r)}`;
    case 'spline': return `spline ${item.name} ${item.points.join(' ')}${(item.handles || []).filter(([p]) => item.points.includes(p)).map(([p, d, w]) => ` handle ${p} ${d}${w != null && Number(w) !== 1 ? ` pull ${w}` : ''}`).join('')}`;
    case 'ellipse': return `ellipse ${item.name} ${item.c} ${length(item.rx)} ${length(item.ry)}${item.turn ? ` ${round(item.turn)}` : ''}`;
    case 'horizontal': case 'vertical': case 'parallel': case 'perpendicular': case 'equal': case 'tangent': case 'construction': case 'fixcurve': return `${item.t} ${item.refs.join(' ')}`;
    case 'midpoint': case 'online': return `${item.t} ${item.a} ${item.b}${item.c ? ` ${item.c}` : ''}`;
    case 'symmetric': return `symmetric ${item.a} ${item.b} ${item.line}`;
    case 'fix': return `fix ${item.a}`;
    case 'coincident': return `coincident ${item.a} ${item.b}`;
    case 'fillet': return item.p ? `fillet ${item.name} ${item.p} ${item.value}` : `fillet ${item.name} ${item.a} ${item.b} ${item.value}`;
    case 'raw': return item.text;
    default: {
      const line = item.kind === 'angle' ? `dim angle ${item.a}${item.b ? ` ${item.b}` : ''} ${item.value}${item.way && !item.driven ? ` ${item.way}` : ''}`
        : item.kind === 'anglepts' ? `dim anglepts ${item.a} ${item.b} ${item.c} ${item.value}`
        : item.kind === 'pathlength' ? `dim pathlength ${item.edges.join(' ')} ${item.value}`
        : EDGE_DIMS.includes(item.kind) ? `dim ${item.kind} ${item.edge} ${item.value}` : `dim ${item.kind} ${item.a} ${item.b} ${item.value}`;
      const held = (['distance', 'gap'].includes(item.kind) && item.arcs || []).filter(row => row.condition === 'min' || row.condition === 'max');      // centre is the plain distance: not written
      const condition = held.length ? ` condition ${held.map(row => `${row.condition} ${row.edge}`).join(' ')}` : '';
      const place = condition + (item.at ? ` at ${placeLength(item.at[0])} ${placeLength(item.at[1])}${item.ordinate ? ' ordinate' : ''}${item.flip ? ' flip' : ''}${item.hidden ? ' hidden' : ''}` : '') + noteWords(item.note);      // where the value is drawn (readSketch), to a tenth of a mm: a place on the page, not geometry
      return item.driven ? `ref${line.slice(3, line.lastIndexOf(' '))}${place}` : line + place;      // a driven dimension has no value to write
    }
  }
}
// The dimensions of one circle or arc (radius, diameter, arc length, arc sweep), and the ones whose value is an angle (plain degrees, or @i of the angles list).
export const EDGE_DIMS = ['radius', 'diameter', 'arclength', 'arcangle', 'major', 'minor'];      // major and minor: an ellipse's half-axes (the solver's `dim major E V`)
export const ANGLE_DIMS = ['angle', 'corner', 'anglepts', 'arcangle', 'doubleangle'];      // doubleangle: SK-057
export const writeSketch = model => model.items.map(writeItem);

// Construction edges: named by a `construction` statement. They guide the solver and are drawn dashed; the profile leaves them out.
export const isConstruction = (model, name) => model.items.some(item => item.t === 'construction' && item.refs.includes(name)) || Boolean(model.made && madeEdgesOf(model).find(edge => edge.name === name)?.construction);
// The edges that make the profile: not centre lines, not construction. Only these make a sketch an open profile (a lone centre line said
// "Open profile", sketch pass 3).
export const profileEdges = model => edgesOf(model).filter(edge => edge.t !== 'axis' && !isConstruction(model, edge.name));
// What the status line says of a sketch that does not close (`solved` is POST /api/sketch/solve's answer). Open chains alone (path_ok) build
// as paths, one per chain, and finish; anything else (a branch point, an arc of no length) is an open profile that cannot be built.
export const openLabel = solved => !solved?.path_ok ? 'Open profile' : (solved.open_paths || 1) > 1 ? `${solved.open_paths} open paths` : 'Open path';
// The Profile row of Inspect Sketch: closed (with any open lines beside the loops: they are paths, not profile), open chains, or why it is open.
export function profileSummary(solved) {
  if (!solved) return '...';
  const n = solved.open_paths || 0, paths = count => `${count} open chain${count === 1 ? '' : 's'} (${count === 1 ? 'a path' : 'paths'})`;
  if (solved.closed) return n ? `closed, and ${paths(n)} beside it` : 'closed';
  if (solved.path_ok) return n > 1 ? paths(n) : 'one open chain (a path)';
  return solved.profile_message || 'open';
}
export const curveFixed = (model, name) => model.items.some(item => item.t === 'fixcurve' && item.refs.includes(name));
export function setCurveFixed(model, name, fixed) {
  if (fixed === curveFixed(model, name)) return model;
  return fixed ? appended(model, { t: 'fixcurve', refs: [name] }) : { ...model, items: model.items.filter(item => item.t !== 'fixcurve' || !item.refs.includes(name)) };
}
export function heldByCurve(model, point) {
  return model.items.some(item => item.t === 'fixcurve' && item.refs.some(ref => {
    const edge = edgesOf(model).find(e => e.name === ref);
    return edge && endsOf(edge).includes(point);
  }));
}
export function setConstruction(model, name, on) {
  if (on === isConstruction(model, name)) return model;
  if (on) return appended(model, { t: 'construction', refs: [name] });
  return { ...model, items: model.items.map(item => item.t === 'construction' && item.refs.includes(name) ? { ...item, refs: item.refs.filter(ref => ref !== name) } : item).filter(item => item.t !== 'construction' || item.refs.length) };
}

// ---------------------------------------------------------------- queries
export const pointsOf = model => model.items.filter(item => item.t === 'point');
const EDGE_KINDS = ['line', 'axis', 'arc', 'circle', 'ellipse', 'spline'];
export const edgesOf = model => { const own = model.items.filter(item => EDGE_KINDS.includes(item.t)), made = madeEdgesOf(model); return made.length ? [...own, ...made] : own; };

// The sides of shapes kept as one statement (a rounded rectangle's r.s1, a slot's k.l1, an offset's of1.e1, a fillet's arc ...), under the names the
// solver gives them, so they are picked, related and sized like any drawn edge (audit SK-031: they were drawn and could not be clicked). Learnt
// from the last solve (`model.made`, applySolved): { name, t, a, b, c, r, points, cw, construction, made: the shape's own name }. A shape taken out
// of the sketch takes its sides with it. They have no statement of their own: what changes one side only (trim, delete, move) first puts plain
// lines in the place of the shape (writtenOut).
const madeLists = new WeakMap();
export function madeEdgesOf(model) {
  if (!model.made?.edges.length) return [];
  let list = madeLists.get(model.items);
  if (!list || list.from !== model.made) {
    const shapes = shapesOf(model), own = new Set(model.items.filter(item => EDGE_KINDS.includes(item.t)).map(item => item.name));
    list = { from: model.made, edges: model.made.edges.filter(edge => shapes.has(edge.made) && !own.has(edge.name)) };
    madeLists.set(model.items, list);
  }
  return list.edges;
}
// name -> the statement of each shape that makes edges (a fillet too)
function shapesOf(model) {
  const out = new Map();
  for (const item of model.items) {
    const name = item.t === 'fillet' ? item.name : item.t === 'raw' && !isBlock(item) && !NAMES_ONLY.has(item.text.trim().split(/\s+/)[0]) ? item.text.trim().split(/\s+/)[1] : null;
    if (name && !out.has(name)) out.set(name, item);
  }
  return out;
}
const KIND_OF = { line: 'line', axis: 'axis', arc: 'arc', circle: 'circle', ellipse: 'ellipse', spline: 'spline', bspline: 'spline', conic: 'spline' };
function madeFrom(model, answer) {
  const shapes = shapesOf(model), construction = new Set(answer.construction || []), edges = [];
  if (!shapes.size) return { edges, written: {}, parts: answer.parts };
  const heads = [...shapes.keys()];
  for (const [name, part] of Object.entries(answer.parts)) {
    const made = shapes.has(name) ? name : heads.find(head => name.startsWith(`${head}.`)), t = KIND_OF[part.kind], ends = part.points || [];
    if (!made || !t) continue;
    const edge = { t, name, made, construction: construction.has(name), ...(part.corner ? { corner: true } : {}) };
    if (t === 'spline') edges.push({ ...edge, points: ends });
    else if (t === 'circle' || t === 'ellipse') edges.push({ ...edge, c: part.center, r: answer.radii?.[name], rx: answer.ellipses?.[name]?.[0], ry: answer.ellipses?.[name]?.[1], turn: 0 });
    else edges.push({ ...edge, a: ends[0], b: ends[1], ...(t === 'arc' ? { c: part.center, cw: Boolean(part.cw) } : {}) });
  }
  return { edges, written: answer.written || {}, parts: answer.parts };
}
// The sketch with plain points, lines and rules in the place of each shape one of `names` is a side of: they keep the sides' names and the shape's
// own sizes and rules, so the drawing and everything that names a side stay as they are. A fillet's arc, a conic and a bspline are one edge and
// have nothing to be written as: those stay. A copy of a block stays a copy (its side alone cannot change) unless `explode` asks for it (SK-114).
export function writtenOut(model, names, explode = false) {
  const wanted = new Set(names), shapes = new Set(madeEdgesOf(model).filter(edge => wanted.has(edge.name)).map(edge => edge.made));
  if (!shapes.size) return model;
  const statements = shapesOf(model), radii = new Map(model.made.edges.map(edge => [edge.name, edge.r]));
  let changed = false;
  const own = new Set(model.items.filter(item => item.t === 'point').map(item => item.name));
  const items = model.items.flatMap(item => {
    const name = item.t === 'raw' && item.text.trim().split(/\s+/)[1];
    if (!name || !shapes.has(name) || statements.get(name) !== item || !model.made.written[item.text] || (isCopy(item) && !explode)) return [item];
    changed = true;
    return readSketch(model.made.written[item.text]).items.filter(row => row.t !== 'point' || !own.has(row.name)).map(row => {
      const at = row.t === 'point' && model.derived?.[row.name];
      if (at) return { ...row, u: at.u, v: at.v };
      return row.t === 'circle' && radii.get(row.name) > 0 ? { ...row, r: radii.get(row.name) } : row;
    });
  });
  if (!changed) return model;
  const gone = name => [...shapes].some(shape => name.startsWith(`${shape}.`)) && items.some(item => item.t === 'point' && item.name === name);
  return { ...model, items, derived: Object.fromEntries(Object.entries(model.derived || {}).filter(([name]) => !gone(name))) };
}
export const dimsOf = model => model.items.filter(item => item.t === 'dim');
// A shape held centred on a point (a centre rectangle): a point held at an edge's middle (midpoint P L) and held level or upright with the
// centre (horizontal|vertical C P). Each centre's rules, as { centre, rules: [item indices] }, so the editor marks them once at the centre:
// a centre rectangle showed six marks for its four helper rules (sketch pass 5).
export function centredGroups(model) {
  const middle = new Map();
  model.items.forEach((item, index) => { if (item.t === 'midpoint' && item.a) middle.set(item.a, index); });
  const groups = new Map();
  model.items.forEach((item, index) => {
    if ((item.t !== 'horizontal' && item.t !== 'vertical') || item.refs?.length !== 2) return;
    const held = item.refs.find(name => middle.has(name)), centre = held && item.refs.find(name => name !== held);
    if (!centre || middle.has(centre)) return;
    const row = groups.get(centre) || { centre, rules: [], held: [] };
    row.rules.push(index, middle.get(held)); row.held.push(held);
    groups.set(centre, row);
  });
  // `helpers`: held points nothing else uses (drawn by the centre rectangle only to hold it): freed together with the rules, else they stay
  // behind as loose points, which a sketch reads as hole centres
  const uses = (name, rules) => model.items.some((item, index) => !rules.includes(index) && !(item.t === 'point' && item.name === name) && JSON.stringify(item).includes(`"${name}"`));
  return [...groups.values()].map(row => { const rules = [...new Set(row.rules)].sort((a, b) => a - b); return { centre: row.centre, held: [...new Set(row.held)], rules, helpers: [...new Set(row.held)].filter(name => !uses(name, rules)) }; });
}
// Where two edges meet: the end they share (by name, else two ends at the same place), as [u, v]; null when they do not touch. A rule
// between two touching edges (tangent, perpendicular) is marked once there, not once on each edge: a slot drawn by hand showed ten marks.
export function jointOf(model, refs) {
  if (refs.length !== 2) return null;
  const ends = name => { const edge = edgesOf(model).find(item => item.name === name); return edge && (edge.t === 'line' || edge.t === 'axis' || edge.t === 'arc') ? [edge.a, edge.b] : []; };      // a centre line too (pass 4: ⊥ to the axis showed twice)
  const [first, second] = refs.map(ends);
  const shared = first.find(name => second.includes(name));
  if (shared) { const p = pointAt(model, shared); return p ? [p.u, p.v] : null; }
  for (const a of first) for (const b of second) {
    const p = pointAt(model, a), q = pointAt(model, b);
    if (p && q && Math.hypot(p.u - q.u, p.v - q.v) < 1e-7) return [p.u, p.v];
  }
  return null;
}
// P3: a sketch of 500 edges answered every pointer move with about a million comparisons (each edge looked its two ends up by scanning the item list). Past a small
// size the points are indexed by name once per items array (models are never changed in place, so an array keeps its answer; a new edit makes a new array).
const pointIndexes = new WeakMap();
const INDEX_FROM = 48;
export function pointAt(model, name) {
  if (name === ORIGIN) return { name, u: 0, v: 0, fixed: true };
  const items = model.items;
  if (items.length >= INDEX_FROM) {
    let index = pointIndexes.get(items);
    if (!index) { index = new Map(); for (const item of items) if (item.t === 'point' && !index.has(item.name)) index.set(item.name, item); pointIndexes.set(items, index); }
    return index.get(name) || model.derived?.[name] || undefined;
  }
  return items.find(item => item.t === 'point' && item.name === name) || model.derived?.[name] || undefined;
}
// The points a Fillet-tool arc makes (NAME.t1 and NAME.t2 where it touches its two edges, NAME.c its centre). They are real, named sketch
// points: the language lets any statement name them (`line l9 f1.t1 p7`, `coincident p3 f1.t2`, `dim dx O f1.c #0`), so they need no
// statement of their own and old files are unchanged. The editor learns where they are from each solve (applySolved) and keeps them in
// `model.derived`, beside the items, so they can be picked, snapped to, joined and given a typed place like any point (hand build item 32c).
export const FILLET_POINTS = ['t1', 't2', 'c'];
// the points beside an elliptical arc that its pieces are written with (NAME.t1 ...) are no points of the drawing
export const derivedPointsOf = model => { const arcs = (model.items || []).flatMap(item => (item.t === 'raw' && /^\s*earc\s+(\w+)/.exec(item.text)?.[1]) || []); return Object.values(model.derived || {}).filter(p => !arcs.length || !arcs.some(name => p.name.startsWith(`${name}.t`))); };
export const isDerivedPoint = (model, name) => Boolean(model.derived?.[name]) && !model.items.some(item => item.t === 'point' && item.name === name);
const takenNames = model => new Set([ORIGIN, ...model.items.map(item => item.name || (item.t === 'raw' && item.text.trim().split(/\s+/)[1])).filter(Boolean), ...[...(model.dims || []), ...(model.angles || []), ...(model.counts || [])].map(sizeName).filter(Boolean)]);      // a size's name is no shape's
export function fresh(model, prefix) {
  const taken = takenNames(model);
  let n = 1;
  while (taken.has(`${prefix}${n}`)) n += 1;
  return `${prefix}${n}`;
}
const appended = (model, ...items) => ({ ...model, items: [...model.items, ...items] });

// ---------------------------------------------------------------- drawing
export function addPoint(model, u, v) {
  const name = fresh(model, 'p');
  return [appended(model, { t: 'point', name, u, v, fixed: false }), name];
}
// A point put down with the Point tool is named placed1, placed2 ... where the end or centre a curve makes for itself is p1, p2 ...: the name is how the
// sketch, saved and opened again too, knows that the point was placed on purpose and stays when the curves on it are deleted or trimmed.
export function addPlacedPoint(model, u, v) {
  const name = fresh(model, 'placed');
  return [appended(model, { t: 'point', name, u, v, fixed: false }), name];
}
export const isPlacedPoint = name => /^placed\d+$/.test(name);
export function addEdge(model, t, fields) {
  const name = fresh(model, { line: 'l', axis: 'ax', arc: 'k', circle: 'c', ellipse: 'el', spline: 's' }[t]);
  return [appended(model, { t, name, ...fields }), name];
}
export function addRule(model, t, refs) {
  const same = model.items.some(item => item.t === t && item.refs?.join() === refs.join());
  return same ? model : appended(model, { t, refs });
}
// Whether a rule of its own holds this line level or upright (a one-line Horizontal or Vertical): a line drawn square or parallel to it then needs only its
// own H or V, since Perpendicular or Parallel to it would repeat that.
export function heldSquare(model, edge) {
  return model.items.some(item => (item.t === 'horizontal' || item.t === 'vertical') && item.refs?.length === 1 && item.refs[0] === edge);
}
export function addMidpoint(model, a, b, t = 'midpoint') {
  return model.items.some(item => item.t === t && item.a === a && item.b === b) ? model : appended(model, { t, a, b });
}
// `reuse` names points that already exist for the corner and the opposite corner (a click that snapped to one, such as the origin O), so the rectangle is attached to them.
export function addRectangle(model, corner, opposite, reuse = []) {
  let m = model, names = [];
  for (const [index, [u, v]] of [corner, [opposite[0], corner[1]], opposite, [corner[0], opposite[1]]].entries()) {
    const existing = index === 0 ? reuse[0] : index === 2 ? reuse[1] : null;
    if (existing && !names.includes(existing)) { names.push(existing); continue; }
    const [next, name] = addPoint(m, u, v);
    m = next; names.push(name);
  }
  const sides = [];
  for (let i = 0; i < 4; i++) {
    const [next, name] = addEdge(m, 'line', { a: names[i], b: names[(i + 1) % 4] });
    m = next; sides.push(name);
  }
  m = addRule(m, 'horizontal', [sides[0]]); m = addRule(m, 'vertical', [sides[1]]);
  m = addRule(m, 'horizontal', [sides[2]]); m = addRule(m, 'vertical', [sides[3]]);
  return m;
}

// A rectangle drawn from its centre, held symmetric about it: a point at the middle of the bottom side sits straight below the centre and
// one at the middle of the left side level with it, so a width or height dimension grows or shrinks the rectangle about the centre.
// `centreName` is an existing point the centre click snapped to (the origin O): the rectangle is then tied to it.
export function addCentreRectangle(model, centre, half, centreName = null) {
  const [cu, cv] = centre, [hu, hv] = half;
  let m = addRectangle(model, [cu - hu, cv - hv], [cu + hu, cv + hv]);
  const sides = m.items.filter(item => item.t === 'line').slice(-4);     // bottom, right, top, left
  let c = centreName, bottom, left;
  if (!c || !pointAt(m, c)) [m, c] = addPoint(m, cu, cv);
  [m, bottom] = addPoint(m, cu, cv - hv);
  [m, left] = addPoint(m, cu - hu, cv);
  m = addMidpoint(m, bottom, sides[0].name); m = addRule(m, 'vertical', [c, bottom]);
  m = addMidpoint(m, left, sides[3].name); m = addRule(m, 'horizontal', [c, left]);
  return m;
}

// A regular polygon (hand build item 24), written as plain shapes so every corner and side can be dimensioned and constrained: corners on a
// construction circle about the centre (the polygon language statement's own build), sides all equal. The first corner is where `corner` was
// clicked, so that click sets the size and the turn. `centreName` is an existing point the centre click landed on.
export function polygonCorners(centre, corner, sides) {
  const r = Math.hypot(corner[0] - centre[0], corner[1] - centre[1]), start = Math.atan2(corner[1] - centre[1], corner[0] - centre[0]);
  return Array.from({ length: sides }, (_, i) => [centre[0] + r * Math.cos(start + 2 * Math.PI * i / sides), centre[1] + r * Math.sin(start + 2 * Math.PI * i / sides)]);
}
export function addPolygon(model, centre, corner, sides, centreName = null) {
  const r = Math.hypot(corner[0] - centre[0], corner[1] - centre[1]);
  if (!(r > 1e-9) || !(sides >= 3 && sides <= 64)) return model;
  let m = model, c = centreName, ring, corners = [], lines = [];
  if (!c || !pointAt(m, c)) [m, c] = addPoint(m, centre[0], centre[1]);
  [m, ring] = addEdge(m, 'circle', { c, r });
  m = setConstruction(m, ring, true);
  for (const [u, v] of polygonCorners(centre, corner, sides)) { let name; [m, name] = addPoint(m, u, v); corners.push(name); m = addMidpoint(m, name, ring, 'online'); }
  for (let i = 0; i < sides; i++) { let name; [m, name] = addEdge(m, 'line', { a: corners[i], b: corners[(i + 1) % sides] }); lines.push(name); }
  for (const line of lines.slice(1)) m = addRule(m, 'equal', [lines[0], line]);
  return m;
}
// A straight slot round two centres, `half` its half width, as the slot statement builds it: two side lines tangent to two end arcs of equal
// radius. Its outline as a polyline for the preview comes from slotOutline.
export function slotOutline(first, second, half, steps = 16) {
  const length = Math.hypot(second[0] - first[0], second[1] - first[1]) || 1, du = (second[0] - first[0]) / length, dv = (second[1] - first[1]) / length, turn = Math.atan2(dv, du);
  const end = (c, from) => Array.from({ length: steps + 1 }, (_, i) => [c[0] + half * Math.cos(from + Math.PI * i / steps), c[1] + half * Math.sin(from + Math.PI * i / steps)]);
  const out = [...end(second, turn - Math.PI / 2), ...end(first, turn + Math.PI / 2)];
  return [...out, out[0]];
}
export function addSlot(model, first, second, half, names = []) {
  const length = Math.hypot(second[0] - first[0], second[1] - first[1]);
  if (!(length > 1e-9) || !(half > 1e-9)) return model;
  const nu = -(second[1] - first[1]) / length, nv = (second[0] - first[0]) / length;
  let m = model, c1 = names[0], c2 = names[1];
  if (!c1 || !pointAt(m, c1)) [m, c1] = addPoint(m, first[0], first[1]);
  if (!c2 || !pointAt(m, c2) || c2 === c1) [m, c2] = addPoint(m, second[0], second[1]);
  let a1, b1, a2, b2, l1, l2, k1, k2;
  [m, a1] = addPoint(m, first[0] + nu * half, first[1] + nv * half); [m, b1] = addPoint(m, first[0] - nu * half, first[1] - nv * half);
  [m, a2] = addPoint(m, second[0] + nu * half, second[1] + nv * half); [m, b2] = addPoint(m, second[0] - nu * half, second[1] - nv * half);
  [m, l1] = addEdge(m, 'line', { a: a1, b: a2 }); [m, k2] = addEdge(m, 'arc', { c: c2, a: b2, b: a2, cw: false });
  [m, l2] = addEdge(m, 'line', { a: b1, b: b2 }); [m, k1] = addEdge(m, 'arc', { c: c1, a: a1, b: b1, cw: false });
  for (const line of [l1, l2]) for (const arc of [k1, k2]) m = addRule(m, 'tangent', [line, arc]);
  m = addRule(m, 'equal', [k1, k2]);
  let centreLine;
  [m, centreLine] = addEdge(m, 'line', { a: c1, b: c2 });      // the slot's centre line, as in SolidWorks: construction, so it can be given a midpoint, a length or an angle
  return setConstruction(m, centreLine, true);
}

// The circle through three points, for the three-point arc tool: centre, and whether start -> end through `through` runs clockwise.
export function arcThrough(a, b, through) {
  const d = 2 * (a[0] * (b[1] - through[1]) + b[0] * (through[1] - a[1]) + through[0] * (a[1] - b[1]));
  if (Math.abs(d) < 1e-14) return null;
  const sq = p => p[0] * p[0] + p[1] * p[1];
  const u = (sq(a) * (b[1] - through[1]) + sq(b) * (through[1] - a[1]) + sq(through) * (a[1] - b[1])) / d;
  const v = (sq(a) * (through[0] - b[0]) + sq(b) * (a[0] - through[0]) + sq(through) * (b[0] - a[0])) / d;
  const angle = p => Math.atan2(p[1] - v, p[0] - u);
  const tau = 2 * Math.PI, ccw = (x, y) => ((y - x) % tau + tau) % tau;
  const cw = ccw(angle(a), angle(through)) > ccw(angle(a), angle(b));
  return { center: [u, v], cw };
}

// ---------------------------------------------------------------- trim and extend (lines, arcs and circles)
import { TAU, arcShape, carrierCrossings, param } from './sketchIntersect.js';
import { finer, offLine, strays } from './sketchSplineFit.js';
import { cornerOval, ovalOf, trimOval } from './sketchEllipseTrim.js';

const CUTTERS = ['line', 'arc', 'circle'];     // what a trim stops at and an extend runs to (centre lines and splines are left alone)

function shapeOfEdge(model, edge) {
  if (edge.t === 'line' || edge.t === 'axis') { const a = pointAt(model, edge.a), b = pointAt(model, edge.b); return { k: 'line', a: [a.u, a.v], b: [b.u, b.v] }; }
  const c = pointAt(model, edge.c);
  if (edge.t === 'circle') return { k: 'circle', c: [c.u, c.v], r: edge.r };
  const a = pointAt(model, edge.a), b = pointAt(model, edge.b);
  return arcShape([c.u, c.v], [a.u, a.v], [b.u, b.v], edge.cw);
}

// The pieces another edge cuts with: its own line, arc or circle, or for a spline its drawn outline (the solver's polyline, `curves[name]`) as
// short lines. A cut on a spline lands on that outline and is held on the spline itself by `online P S`, which the solver meets exactly.
export function cutterPieces(model, other, curves) {
  if (CUTTERS.includes(other.t)) return endsOf(other).some(point => !pointAt(model, point)) ? [] : [shapeOfEdge(model, other)];
  const run = (other.t === 'spline' || other.t === 'ellipse') && curves?.[other.name];
  return run && run.length > 1 ? run.slice(1).map((b, i) => ({ k: 'line', a: run[i], b })) : [];
}
// A fillet or chamfer at an end of the edge itself: it only touches it there, and goes with the corner.
const roundsEnd = (model, other, edge) => Boolean(other.corner) && endsOf(other).some(point => model.made?.parts?.[edge.name]?.points?.includes(point));
export const canCut = other => CUTTERS.includes(other.t) || other.t === 'spline' || other.t === 'ellipse';
const splineEnds = edge => [edge.points[0], edge.points[edge.points.length - 1]];
// trimEdge and extendEdge take `samples` as the clicked spline's own outline (an array, as before) or the solver's outlines of every spline by
// name (an object), which also lets the other splines cut and be run on to.
function splitSamples(samples, name) {
  if (Array.isArray(samples) || !samples) return { own: samples, curves: null };
  return { own: samples[name] || null, curves: samples };
}
// Every crossing of an edge's carrier by the other edges that can cut it: {t (where along the edge), u, v, line (the edge it crosses)}.
function crossingsOn(model, edge, curves = null) {
  const own = shapeOfEdge(model, edge), out = [];
  for (const other of edgesOf(model)) {
    if (other.name === edge.name || !canCut(other) || roundsEnd(model, other, edge)) continue;
    for (const piece of cutterPieces(model, other, curves)) {
      for (const [u, v] of carrierCrossings(own, piece)) {      // a crossing at a joint of a spline's outline is found twice
        if (!out.some(cut => cut.line === other.name && Math.hypot(cut.u - u, cut.v - v) < 1e-9)) out.push({ t: param(own, [u, v]), u, v, line: other.name });
      }
    }
  }
  return out.sort((x, y) => x.t - y.t);
}

// The listed points are dropped when nothing uses them any more (never the origin).
// The ends of a cut edge that nothing draws any more go, and with them the rules and dimensions that only held them: a point another
// edge, a shorthand or a fillet uses stays. A rule alone does not keep a point (21 Nov, in the app: after a corner trim of a line and an
// arc, `point p6` and `online p6 l1` stayed behind, a stray point on top of the corner).
// A point placed on purpose (isPlacedPoint) stays.
const RAW_RULES = new Set([...NAMES_ONLY, ...EDGE_RULES, ...POINT_LINE_RULES, 'symmetric']);      // relations kept as typed: `along P E 0.3`, `tangent E F P` ...
const wordsOfRaw = item => item.text.replace(/"(?:[^"\\]|\\.)*"/g, ' ').trim().split(/\s+/);      // without the letters of a text
const holdsOnly = item => EDGE_RULES.includes(item.t) || POINT_LINE_RULES.includes(item.t) || ['symmetric', 'fix', 'coincident', 'dim'].includes(item.t)
  || item.t === 'raw' && (word => word !== 'weight' && RAW_RULES.has(word) || word === 'dim' || word === 'ref')(wordsOfRaw(item)[0]);
export function dropLoosePoints(model, candidates) {
  const used = new Set();
  for (const item of model.items) {
    if (item.t === 'point' || holdsOnly(item) || isBlock(item)) continue;      // a block's shapes have names of their own
    for (const key of ['a', 'b', 'c', 'p']) if (typeof item[key] === 'string') used.add(item[key]);
    if (item.points) item.points.forEach(name => used.add(name));
    if (item.refs) item.refs.forEach(name => used.add(name));
    if (item.t === 'raw') wordsOfRaw(item).forEach(name => used.add(name));      // a shorthand (rectangle R P Q) names its points too
  }
  const dead = new Set(candidates.filter(name => name && name !== ORIGIN && !isPlacedPoint(name) && !used.has(name) && model.items.some(item => item.t === 'point' && item.name === name)));
  if (!dead.size) return model;
  // the points a rectangle was drawn from, tied to its corners (r1.p1 ...) when it was written out as lines, go once those corners do
  const tied = model.items.filter(item => item.t === 'coincident' || item.t === 'midpoint' && item.c).map(item => [item.a, item.b, item.c]).filter(row => row.some(name => name?.includes('.') && dead.has(name))).flat();
  const next = removeDependents({ ...model, items: model.items.filter(item => !(item.t === 'point' && dead.has(item.name))) }, new Set(), dead);
  return tied.length ? dropLoosePoints(next, tied) : next;
}

// A new point where an edge was cut, held on the edge it meets.
// When the cut lands on an end of the edge it meets (a line trimmed back to an arc's end, say), that end is reused, so the
// outline is joined; a second point on top of it left the profile open ("point p6 is a loose end").
// An end that is already held on the edge being cut (`cutting`: a line trimmed back to a spline earlier, `online P S`) is that same place even
// when the cut, found on the spline's drawn outline, misses it by the outline's chord error (about 0.01 mm): it is reused within 0.1 mm, so
// cutting the spline at that line next joins them, where a second point a hair away left the profile open.
export function cutPoint(model, cut, cutting = null) {
  const other = edgesOf(model).find(item => item.name === cut.line);
  const heldOnCut = name => cutting && model.items.some(item => item.t === 'online' && item.a === name && item.b === cutting);
  for (const name of !other ? [] : other.t === 'spline' ? splineEnds(other) : [other.a, other.b]) {
    const end = typeof name === 'string' && pointAt(model, name);
    if (end && Math.hypot(end.u - cut.u, end.v - cut.v) < (heldOnCut(name) ? 1e-4 : 1e-7)) return [model, name];
  }
  const [m, point] = addPoint(model, cut.u, cut.v);
  return [cut.line ? addMidpoint(m, point, cut.line, 'online') : m, point];
}

// The rules on a line or spline being trimmed that still hold for what is left, set aside under a stand-in name while the old edge and its
// other rules go, then given to the piece they belong to (keepRules). Before, a trimmed line lost every rule but level and upright: a point
// held on it (another line ending on it), its parallel, perpendicular and tangent rules, its angle and gap dimensions; a trimmed spline lost
// the points held on the part that stays. Its equal rule and its middle do not hold for a shorter piece and go, as before.
const STAND_IN = '\u0000';
const CARRIED = { line: ['parallel', 'perpendicular', 'tangent', 'fixcurve'], spline: [] };
function setRulesAside(model, edge) {
  const name = edge.name, stand = STAND_IN + name, kinds = CARRIED[edge.t] || [];
  const swap = ref => ref === name ? stand : ref;
  return { ...model, items: model.items.map(item => {
    if (kinds.includes(item.t) && item.refs.includes(name) && item.refs.length > 1) return { ...item, refs: item.refs.map(swap), carried: true };
    if (item.t === 'online' && item.b === name && !item.c) return { ...item, b: stand, carried: true };
    if (edge.t === 'line' && item.t === 'dim' && !item.driven && ['angle', 'between'].includes(item.kind) && (item.a === name || item.b === name)) return { ...item, a: swap(item.a), b: item.b && swap(item.b), carried: true };
    if (edge.t === 'line' && item.t === 'dim' && item.kind === 'gap' && item.b === name) return { ...item, b: stand, carried: true };
    return item;
  }) };
}
// pieceFor(item) names the piece a set-aside rule now names (null: it goes); the rules are moved after the pieces (MT is read top to bottom).
function keepRules(model, edge, pieceFor) {
  const stand = STAND_IN + edge.name, kept = [], items = [];
  for (const item of model.items) {
    if (!item.carried) { items.push(item); continue; }
    const piece = pieceFor(item);
    const { carried, ...rest } = item;
    if (!piece) continue;
    const swap = ref => ref === stand ? piece : ref;
    kept.push(rest.refs ? { ...rest, refs: rest.refs.map(swap) } : rest.t === 'online' ? { ...rest, b: piece } : { ...rest, a: swap(rest.a), b: rest.b && swap(rest.b) });
  }
  return pruneDimensions({ ...model, items: [...items, ...kept] });
}
// The piece of a trimmed line whose span holds `point` (along the old line), else the one nearest it.
function pieceAlong(model, own, pieces, point) {
  const p = pointAt(model, point);
  if (!p || !pieces.length) return pieces[0] || null;
  const t = param(own, [p.u, p.v]);
  const span = piece => { const ends = [piece.a, piece.b].map(name => pointAt(model, name)).map(q => param(own, [q.u, q.v])).sort((x, y) => x - y); return t < ends[0] ? ends[0] - t : t > ends[1] ? t - ends[1] : 0; };
  return pieces.reduce((best, piece) => span(piece) < span(best) ? piece : best).name;
}

// Which piece of a trimmed line a set-aside rule goes to: a held point to the piece it lies on (none when it is now a piece's end), a rule with
// another shape to the piece that still touches that shape, else the first piece.
function linePieceFor(model, edge, own, pieces, item) {
  if (item.t === 'online') return pieces.some(piece => piece.a === item.a || piece.b === item.a) ? null : pieceAlong(model, own, pieces, item.a);
  const other = item.refs ? item.refs.find(ref => ref !== STAND_IN + edge.name) : null;
  const touching = other && pieces.find(piece => endsOf(edgesOf(model).find(row => row.name === other) || {}).some(end => end === piece.a || end === piece.b));
  return (touching || pieces[0])?.name || null;
}

// Cut the part of a line between the crossings either side of the clicked spot (u, v). A line with no crossing goes entirely.
function trimStraight(model, edge, u, v, curves = null) {
  const own = shapeOfEdge(model, edge), here = param(own, [u, v]);
  const cuts = crossingsOn(model, edge, curves).filter(cut => cut.t > 1e-7 && cut.t < 1 - 1e-7);
  const before = [...cuts].reverse().find(cut => cut.t < here), after = cuts.find(cut => cut.t > here);
  if (!before && !after) return removeSelected(model, new Set([`e:${edge.name}`]));
  let m = model, near = null, far = null;
  if (before) [m, near] = cutPoint(m, before, edge.name);
  if (after) [m, far] = cutPoint(m, after, edge.name);
  // The old edge and every rule on it go first: a piece may take the old name, and its own rules must not be swept away with the old ones.
  // The rules that still hold are set aside first and given to the pieces after.
  m = removeDependents({ ...setRulesAside(m, edge), items: setRulesAside(m, edge).items.filter(item => item !== edge) }, new Set([edge.name]));
  const level = model.items.filter(item => ['horizontal', 'vertical'].includes(item.t) && item.refs.length === 1 && item.refs[0] === edge.name);
  const pieces = [];
  for (const piece of [near && { a: edge.a, b: near }, far && { a: far, b: edge.b }].filter(Boolean)) {
    const [next, fresh] = addEdge(m, 'line', piece); m = next; pieces.push({ ...piece, name: fresh });
    for (const rule of level) m = addRule(m, rule.t, [fresh]);      // a trimmed horizontal line is still horizontal
  }
  m = keepRules(m, edge, item => linePieceFor(m, edge, own, pieces, item));
  return dropLoosePoints(m, [edge.a, edge.b]);
}

// The radius dimension and the edge rules (equal, ...) of a trimmed circle or arc move to `fresh`, and every statement that names a new
// arc is written after the arcs (MT is read top to bottom: "dim radius k2" above "arc k2" failed). `extra` rules are added at the end.
function carryOver(model, name, fresh, extra = []) {
  const moved = new Set();
  let items = model.items.map(item => {
    let next = item;
    if (EDGE_RULES.includes(item.t) && item.refs.includes(name)) next = { ...item, refs: item.refs.map(ref => ref === name ? fresh : ref) };
    else if (item.t === 'dim' && (item.kind === 'radius' || item.kind === 'diameter') && item.edge === name) next = { ...item, edge: fresh };
    else if (item.t === 'dim' && item.arcs?.some(row => row.edge === name)) next = { ...item, arcs: item.arcs.map(row => row.edge === name ? { ...row, edge: fresh } : row) };      // a distance to its side (SK-010)
    else if (POINT_LINE_RULES.includes(item.t) && item.b === name) next = { ...item, b: fresh };
    if (next !== item) moved.add(next);
    return next;
  });
  let m = { ...model, items: [...items.filter(item => !moved.has(item)), ...items.filter(item => moved.has(item))] };
  for (const rule of extra) m = addRule(m, rule.t, rule.refs);
  return m;
}

// An arc loses the part between the crossings either side of the click: up to two arcs remain, on the same centre and turning the same way.
// They are pieces of one circle, so when two remain they are held equal (B28: before, the radius dimension was dropped and the two
// pieces could take different radii); the first piece takes over the arc's radius dimension and rules.
function trimArc(model, edge, u, v, curves = null) {
  const own = shapeOfEdge(model, edge), here = param(own, [u, v]);
  const cuts = crossingsOn(model, edge, curves).filter(cut => cut.t > 1e-7 && cut.t < own.sweep - 1e-7);
  const before = [...cuts].reverse().find(cut => cut.t < here), after = cuts.find(cut => cut.t > here);
  if (!before && !after) return removeSelected(model, new Set([`e:${edge.name}`]));
  let m = model, near = null, far = null;
  if (before) [m, near] = cutPoint(m, before, edge.name);
  if (after) [m, far] = cutPoint(m, after, edge.name);
  m = { ...m, items: m.items.filter(item => item !== edge) };
  const pieces = [];
  for (const piece of [near && { a: edge.a, b: near }, far && { a: far, b: edge.b }].filter(Boolean)) { let name; [m, name] = addEdge(m, 'arc', { c: edge.c, a: piece.a, b: piece.b, cw: edge.cw }); pieces.push(name); }
  m = carryOver(m, edge.name, pieces[0], pieces.length === 2 ? [{ t: 'equal', refs: pieces }] : []);
  return dropLoosePoints(m, [edge.a, edge.b]);
}

// A circle becomes the arc that is left when the part between the crossings either side of the click is cut out; with fewer than two
// crossings nothing sensible is left and it goes. Its radius dimension and its equal rules move to the arc.
function trimCircle(model, edge, u, v, curves = null) {
  const own = shapeOfEdge(model, edge), here = param(own, [u, v]), cuts = crossingsOn(model, edge, curves);
  if (cuts.length < 2) return removeSelected(model, new Set([`e:${edge.name}`]));
  const before = [...cuts].reverse().find(cut => cut.t < here) || cuts[cuts.length - 1], after = cuts.find(cut => cut.t > here) || cuts[0];
  let m = model, near, far;
  [m, near] = cutPoint(m, before, edge.name); [m, far] = cutPoint(m, after, edge.name);
  const [withArc, arc] = addEdge(m, 'arc', { c: edge.c, a: far, b: near, cw: false });
  return carryOver({ ...withArc, items: withArc.items.filter(item => item !== edge) }, edge.name, arc);
}

// A spline is cut along its sampled outline (the solver's polyline for it): the part between the crossings either side of the click goes, and
// each part that is left becomes a new spline through the control points that lie on it plus the new end, which is held on what it meets.
// The new splines get points of the old curve where they need them to stay on it (heldToOutline). A closed spline is not cut.
function splineRun(samples) {      // the outline measured along: { total, cumulative, along(point): how far along it the nearest spot to a point is }
  const cumulative = [0];
  for (let i = 1; i < samples.length; i++) cumulative.push(cumulative[i - 1] + Math.hypot(samples[i][0] - samples[i - 1][0], samples[i][1] - samples[i - 1][1]));
  const along = point => {
    let best = { distance: Infinity, at: 0 };
    for (let i = 1; i < samples.length; i++) {
      const [ax, ay] = samples[i - 1], [bx, by] = samples[i], dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
      const t = length2 ? Math.max(0, Math.min(1, ((point[0] - ax) * dx + (point[1] - ay) * dy) / length2)) : 0;
      const distance = Math.hypot(point[0] - ax - t * dx, point[1] - ay - t * dy);
      if (distance < best.distance) best = { distance, at: cumulative[i - 1] + t * Math.sqrt(length2) };
    }
    return best.at;
  };
  return { total: cumulative[cumulative.length - 1], cumulative, along };
}
// `bounds`: [name, name], the only edges that cut (Trim inside or outside); `keep` is then what stays: 'outside' them, or 'inside'.
function trimSpline(model, edge, u, v, samples, curves = null, bounds = null, keep = 'outside') {
  if (!samples || samples.length < 2 || edge.points[0] === edge.points[edge.points.length - 1]) return model;
  samples = finer(samples);
  const { total, cumulative, along } = splineRun(samples);
  if (total < 1e-12) return model;
  const cuts = [];
  for (let i = 1; i < samples.length; i++) {
    const segment = { k: 'line', a: samples[i - 1], b: samples[i] }, length = cumulative[i] - cumulative[i - 1];
    for (const other of edgesOf(model)) {
      if (other.name === edge.name || !canCut(other) || roundsEnd(model, other, edge) || bounds && !bounds.includes(other.name)) continue;
      for (const piece of cutterPieces(model, other, curves)) {
        for (const [x, y] of carrierCrossings(segment, piece)) {
          const t = param(segment, [x, y]);
          if (t >= -1e-9 && t <= 1 + 1e-9) cuts.push({ t: cumulative[i - 1] + t * length, u: x, v: y, line: other.name });     // inclusive: a crossing exactly at a sample is found by both neighbours
        }
      }
    }
  }
  // An end of another shape held on this spline (a line trimmed or extended to it: `online P S`) is a cut at that point. It sits on the true
  // curve, a hair off the drawn outline, so the outline need not cross that shape at all: the spline was deleted whole instead of cut there.
  for (const rule of model.items) {
    if (rule.t !== 'online' || rule.b !== edge.name) continue;
    const held = pointAt(model, rule.a), owner = held && edgesOf(model).find(other => other.name !== edge.name && canCut(other) && (other.t === 'spline' ? splineEnds(other) : [other.a, other.b]).includes(rule.a));
    if (!owner || bounds && !bounds.includes(owner.name)) continue;
    for (let i = cuts.length - 1; i >= 0; i--) if (cuts[i].line === owner.name && Math.hypot(cuts[i].u - held.u, cuts[i].v - held.v) < 1e-4) cuts.splice(i, 1);      // the outline's own crossing there, a hair away
    cuts.push({ t: along([held.u, held.v]), u: held.u, v: held.v, line: owner.name });
  }
  cuts.sort((a, b) => a.t - b.t);
  const unique = cuts.filter((cut, i) => i === 0 || cut.t - cuts[i - 1].t > total * 1e-7 || cut.line !== cuts[i - 1].line);
  const inside = unique.filter(cut => cut.t > total * 1e-6 && cut.t < total * (1 - 1e-6));
  const here = along([u, v]);
  const before = [...inside].reverse().find(cut => cut.t < here), after = inside.find(cut => cut.t > here);
  if (bounds) {      // the span round the click from one bound to the other; with none there, the two crossings nearest each other
    let pair = before && after && before.line !== after.line ? [before, after] : null;
    if (!pair) for (const x of inside) for (const y of inside) if (x.line === bounds[0] && y.line === bounds[1] && (!pair || Math.abs(x.t - y.t) < pair[1].t - pair[0].t)) pair = x.t < y.t ? [x, y] : [y, x];
    return pair ? splineLeft(model, edge, samples, ...pair, keep) : model;
  }
  if (!before && !after) return removeSelected(model, new Set([`e:${edge.name}`]));
  return splineLeft(model, edge, samples, before, after);
}
// A piece of a spline keeps the old curve within 0.01 mm: points of the old outline are put between its own where the curve through them would stray (2026-12-14: a
// piece with its two ends alone was a straight line, 1.25 mm off a bow of 20 mm). A piece that stays in place as it is gets none. strayOf says what is left.
const HELD = 8e-6, MOST = 40;
function heldToOutline(model, names, samples) {
  const { along } = splineRun(samples), own = names.map(name => { const p = pointAt(model, name); return [p.u, p.v]; }), where = own.map(along), long = where.at(-1) - where[0];
  // as few points as do it, of two ways to add them: every run between two of its own points in equal parts, or the run that strays most cut in half each time
  const held = HELD + Math.max(...own.map(spot => offLine(spot, samples)[0])) * 1.2;      // an end that was put a hair off the curve stays there
  const offs = cuts => strays(where.flatMap((at, i) => [own[i], ...(cuts[i] || []).map(s => pointAlong(samples, s))]), samples), none = where.slice(1).map(() => []), count = cuts => cuts.flat().length;
  const even = () => { let best = null; for (let parts = 1; parts <= MOST && !(best?.off <= held); parts += 1) { const cuts = where.slice(1).map((end, i) => { const n = Math.max(1, Math.round((end - where[i]) / long * parts)); return Array.from({ length: n - 1 }, (_, k) => where[i] + (end - where[i]) * (k + 1) / n); }), off = Math.max(...offs(cuts)); if (!best || off < best.off) best = { off, cuts }; } return best; };
  const halved = () => { let cuts = none, best = null; while (count(cuts) <= MOST) { const off = offs(cuts), most = Math.max(...off); if (!best || most < best.off) best = { off: most, cuts }; if (most <= held) break;
    let at = off.indexOf(most); cuts = cuts.map((run, i) => { if (at < 0 || at > run.length) { at -= run.length + 1; return run; } const stops = [where[i], ...run, where[i + 1]], half = (stops[at] + stops[at + 1]) / 2; at = -1; return [...run, half].sort((x, y) => x - y); }); } return best; };
  const ways = [even(), halved()], best = ways.sort((x, y) => (x.off > held) - (y.off > held) || (x.off > held ? x.off - y.off : count(x.cuts) - count(y.cuts)))[0];
  const list = [];
  names.forEach((name, i) => { list.push(name); for (const at of best.cuts[i] || []) { let made; [model, made] = addPoint(model, ...pointAlong(samples, at)); list.push(made); } });
  return [model, list];
}
function pointAlong(samples, s) {
  const { cumulative } = splineRun(samples), found = cumulative.findIndex(at => at >= s), i = Math.max(1, found < 0 ? samples.length - 1 : found), span = cumulative[i] - cumulative[i - 1], t = span ? (s - cumulative[i - 1]) / span : 0;
  return samples[i].map((value, k) => samples[i - 1][k] + t * (value - samples[i - 1][k]));
}
// How far (metres) the new splines of `after` stray from the splines of `before` that a trim took away: more than 0.01 mm is said in words.
export function strayOf(before, after, samples) {
  const had = new Set(before.items), now = new Set(after.items), old = before.items.filter(item => item.t === 'spline' && !now.has(item) && samples?.[item.name]?.length > 1).map(item => finer(samples[item.name]));
  const made = after.items.filter(item => item.t === 'spline' && !had.has(item) && item.points.every(name => pointAt(after, name)));
  return old.length ? Math.max(0, ...made.map(item => { const spots = item.points.map(name => { const p = pointAt(after, name); return [p.u, p.v]; }); return Math.min(...old.map(line => Math.max(...strays(spots, line)))); })) : 0;
}
// What is left of a spline: up to the cut `before` and on from the cut `after` (either may be null), or the part between them (keep 'inside').
function splineLeft(model, edge, samples, before, after, keep = 'outside') {
  const { total, along } = splineRun(samples);
  const control = edge.points.map(name => { const p = pointAt(model, name); return { name, at: along([p.u, p.v]) }; });
  let m = model, near = null, far = null;
  if (before) [m, near] = cutPoint(m, before, edge.name);
  if (after) [m, far] = cutPoint(m, after, edge.name);
  m = setRulesAside(m, edge);
  m = { ...m, items: m.items.filter(item => item !== edge) };
  const pieces = [], add = names => { const [held, list] = heldToOutline(m, names, samples); return addEdge(held, 'spline', { points: list }); };
  if (keep === 'inside') { let name; [m, name] = add([near, ...control.filter(row => row.at > before.t + total * 1e-6 && row.at < after.t - total * 1e-6).map(row => row.name), far]); pieces.push({ name, from: before.t, to: after.t }); }
  else if (near) { let name; [m, name] = add([...control.filter(row => row.at < before.t - total * 1e-6).map(row => row.name), near]); pieces.push({ name, to: before.t }); }
  if (far && keep !== 'inside') { let name; [m, name] = add([far, ...control.filter(row => row.at > after.t + total * 1e-6).map(row => row.name)]); pieces.push({ name, from: after.t }); }
  m = removeDependents(m, new Set([edge.name]));
  // a point held on the spline stays held on the piece it lies on; one on the part cut away (or an end of a piece) is let go
  m = keepRules(m, edge, item => {
    const p = pointAt(m, item.a);
    if (!p || pieces.some(piece => (m.items.find(row => row.name === piece.name)?.points || []).includes(item.a))) return null;
    const at = along([p.u, p.v]), tol = total * 1e-6;
    return pieces.find(piece => (piece.to === undefined || at < piece.to - tol) && (piece.from === undefined || at > piece.from + tol))?.name || null;
  });
  return dropLoosePoints(m, edge.points);
}

export const trimEdge = (model, name, u, v, samples = null) => onLines(model, [name], plain => trimEdgePlain(plain, name, u, v, samples));
function trimEdgePlain(model, name, u, v, samples = null) {
  if (ovalOf(model, name)) return trimOval(model, name, [u, v], Array.isArray(samples) ? null : samples);      // an ellipse or an elliptical arc
  const edge = model.items.find(item => item.name === name && ['line', 'arc', 'circle', 'spline'].includes(item.t));
  if (!edge) return model;
  if (endsOf(edge).some(point => !pointAt(model, point))) return model;      // an edge that points at a missing point cannot be cut
  const { own, curves } = splitSamples(samples, name);
  if (edge.t === 'spline') return trimSpline(model, edge, u, v, own, curves);
  return edge.t === 'line' ? trimStraight(model, edge, u, v, curves) : edge.t === 'arc' ? trimArc(model, edge, u, v, curves) : trimCircle(model, edge, u, v, curves);
}
export const trimLine = trimEdge;

// Trim along a path (P15): every piece of a line, arc, circle or spline that a dragged path `path` ([[u, v], ...]) crosses is trimmed, as if
// each were clicked where the path crosses it. samples: the solver's outline of each spline by name (a spline made by an earlier cut in the
// same drag has none, and is left alone). trimPathHits is the dry run: where the path crosses what, with nothing changed.
const TRIMMABLE = ['line', 'arc', 'circle', 'ellipse', 'spline'];
function onShape(shape, p) {
  const t = param(shape, p);
  if (shape.k === 'line') return t >= -1e-9 && t <= 1 + 1e-9;
  return shape.k === 'circle' || t <= shape.sweep + 1e-9;
}
export function trimPathHits(model, path = [], samples = {}) {
  const hits = [];
  for (const edge of edgesOf(model)) {
    if (!TRIMMABLE.includes(edge.t) || endsOf(edge).some(point => !pointAt(model, point))) continue;
    let pieces;
    if (edge.t === 'spline' || edge.t === 'ellipse') {
      const run = samples?.[edge.name];
      if (!run || run.length < 2 || edge.t === 'ellipse' && edge.construction && edge.made !== edge.name) continue;      // the ellipse an arc is part of
      pieces = run.slice(1).map((b, i) => ({ k: 'line', a: run[i], b }));
    } else pieces = [shapeOfEdge(model, edge)];
    for (let i = 1; i < path.length; i++) {
      const stroke = { k: 'line', a: path[i - 1], b: path[i] };
      for (const piece of pieces) {
        for (const [u, v] of carrierCrossings(stroke, piece)) {
          if (onShape(stroke, [u, v]) && onShape(piece, [u, v]) && !hits.some(hit => hit.edge === edge.name && Math.hypot(hit.u - u, hit.v - v) < 1e-9)) hits.push({ edge: edge.name, u, v });
        }
      }
    }
  }
  return hits;
}
export function trimAlongPath(model, path = [], samples = {}) {
  let m = model;
  const tried = new Set();
  for (let round = 0; round < 200; round++) {
    const hit = trimPathHits(m, path, samples).find(row => !tried.has(`${row.edge}@${row.u.toFixed(9)},${row.v.toFixed(9)}`));
    if (!hit) break;
    tried.add(`${hit.edge}@${hit.u.toFixed(9)},${hit.v.toFixed(9)}`);
    m = trimEdge(m, hit.edge, hit.u, hit.v, samples);      // every outline: the other splines cut too
  }
  return m;
}

// ---- trim variants (S-i). Lines only for these two.
// The end `key` ('a' or 'b') of a line is put at (u, v): the point itself moves when only this line uses it, else (a shared corner, the origin) the line gets a new point there.
function reend(model, edge, key, u, v) {
  const old = edge[key];
  const shared = old === ORIGIN || model.items.some(item => item !== edge && item.t !== 'point' && (['a', 'b', 'c', 'p'].some(k => item[k] === old) || item.points?.includes(old) || item.refs?.includes(old)));
  if (!shared) return { ...model, items: model.items.map(item => item.t === 'point' && item.name === old ? { ...item, u, v } : item) };
  const [m, fresh] = addPoint(model, u, v);
  return { ...m, items: m.items.map(item => item === edge ? { ...item, [key]: fresh } : item) };
}
// Corner trim: two lines or arcs are cut back (or lengthened) to the corner where their carriers meet, keeping the sides that were clicked, and joined there.
// `clickA`, `clickB` are [u, v]. Of the two places a line and a circle (or two circles) meet, the one nearer the clicks is the corner. The same model when either is
// a circle, a spline or the like, they are one edge, or their carriers never meet (parallel lines).
// A spline is cut back to the corner too, where its drawn outline (`samples`) crosses the other one; it is not made longer.
export const cornerTrim = (model, nameA, clickA, nameB, clickB, samples = null) => onLines(model, [nameA, nameB], plain => cornerTrimPlain(plain, nameA, clickA, nameB, clickB, samples));
function cornerTrimPlain(model, nameA, clickA, nameB, clickB, samples = null) {
  if (ovalOf(model, nameA) || ovalOf(model, nameB)) return cornerOval(model, nameA, clickA, nameB, clickB, samples);
  const open = item => item.t === 'spline' && samples?.[item.name]?.length > 1 && item.points[0] !== item.points.at(-1);
  const pick = name => model.items.find(item => item.name === name && (item.t === 'line' || item.t === 'arc' || open(item)));
  const one = pick(nameA), two = pick(nameB);
  if (!one || !two || one === two || [one, two].some(edge => endsOf(edge).some(point => !pointAt(model, point)))) return model;
  const carrier = edge => {      // the whole line or circle the edge lies on (a line stretched far past its ends)
    if (edge.t === 'spline') return cutterPieces(model, edge, { [edge.name]: finer(samples[edge.name]) });
    const shape = shapeOfEdge(model, edge);
    if (shape.k === 'line') { const d = [shape.b[0] - shape.a[0], shape.b[1] - shape.a[1]], far = 1e4; return [{ k: 'line', a: [shape.a[0] - far * d[0], shape.a[1] - far * d[1]], b: [shape.b[0] + far * d[0], shape.b[1] + far * d[1]] }]; }
    return [{ k: 'circle', c: shape.c, r: shape.r }];
  };
  const others = carrier(two), corners = carrier(one).flatMap(own => others.flatMap(other => carrierCrossings(own, other).filter(spot => own.k !== 'line' || [param(own, spot)].every(t => t > -1e-9 && t < 1 + 1e-9))));
  if (!corners.length) return model;
  const reach = spot => Math.hypot(spot[0] - clickA[0], spot[1] - clickA[1]) + Math.hypot(spot[0] - clickB[0], spot[1] - clickB[1]);
  const corner = corners.reduce((best, spot) => reach(spot) < reach(best) ? spot : best);
  if (one.t === 'spline' || two.t === 'spline') return curvedCorner(model, [[one, clickA], [two, clickB]], corner, samples);
  let m = model;
  const cut = (edgeName, click) => {      // the clicked side stays: the end on the other side of the corner moves to it
    const edge = m.items.find(item => item.name === edgeName), own = shapeOfEdge(m, edge), here = param(own, click), at = param(own, corner);
    let key;
    if (own.k === 'line') { if (Math.abs(here - at) < 1e-9) return false; key = here < at ? 'b' : 'a'; }
    else {
      if (Math.abs(here - at) < 1e-9) return false;
      key = at <= own.sweep ? (here < at ? 'b' : 'a') : (at - own.sweep <= TAU - at ? 'b' : 'a');
    }
    m = reend(m, edge, key, corner[0], corner[1]);
    return true;
  };
  if (!cut(nameA, clickA) || !cut(nameB, clickB)) return model;
  const atCorner = edge => [edge.a, edge.b].find(name => { const point = pointAt(m, name); return point && Math.hypot(point.u - corner[0], point.v - corner[1]) < 1e-9; });
  const first = atCorner(m.items.find(item => item.name === nameA)), second = atCorner(m.items.find(item => item.name === nameB));
  return dropLoosePoints(first && second && first !== second ? mergePoints(m, first, second) : m, [one.a, one.b, two.a, two.b]);     // an end a rule held got a fresh point (reend): the old one goes
}

// An open shape that ends at `spot` on it, the side that was clicked kept: { model, name (a spline gets a new one), end (the point there) }; null when the
// click is at the spot. `other`: the shape it meets there, which the end of a spline is then held on.
export function cutBackTo(model, edge, click, spot, samples = null, other = null) {
  if (edge.t === 'spline') {
    const run = finer(samples?.[edge.name]), { along, total } = splineRun(run), at = along(spot), here = along(click), cut = { t: at, u: spot[0], v: spot[1], line: other }, had = new Set(model.items);
    if (Math.abs(here - at) < total * 1e-6) return null;
    const left = here < at, m = left ? splineLeft(model, edge, run, cut, null) : splineLeft(model, edge, run, null, cut), piece = edgesOf(m).find(row => row.t === 'spline' && !had.has(row));
    return { model: m, name: piece.name, end: left ? piece.points.at(-1) : piece.points[0] };
  }
  const own = shapeOfEdge(model, edge), here = param(own, click), at = param(own, spot);
  if (Math.abs(here - at) < 1e-9) return null;
  const key = own.k === 'line' || at <= own.sweep ? (here < at ? 'b' : 'a') : (at - own.sweep <= TAU - at ? 'b' : 'a'), m = reend(model, edge, key, spot[0], spot[1]);
  return { model: m, name: edge.name, end: edgesOf(m).find(row => row.name === edge.name)[key] };
}
// A corner with a spline in it: the line or arc is brought to the corner first, then each spline ends at that point.
function curvedCorner(model, picks, corner, samples) {
  let m = model, met = null;
  for (const [edge, click] of [...picks].sort((x, y) => (x[0].t === 'spline') - (y[0].t === 'spline'))) {
    const made = cutBackTo(m, edge, click, corner, samples, met || picks.find(pick => pick[0] !== edge)[0].name);
    if (!made) return model;
    m = made.model; met = made.name;
  }
  return dropLoosePoints(m, picks.flatMap(([edge]) => (edge.t === 'spline' ? edge.points : [edge.a, edge.b])));
}

// Trim inside or outside: two lines or arcs bound a span of a line (`edgeName`); `keep` 'outside' takes the span between them away, 'inside' keeps only that span.
// Works where the line crosses both bounds (the line stretched, as Trim does); the same model otherwise.
// `click` [u, v], where the line, arc or circle was clicked: on an arc or circle, which crosses a bound more than once, the span between the bounds is the one
// round the click (a circle between two parallel lines has two such spans, left and right).
// `samples`: the solver's outlines by name, so a spline or an ellipse can be a bound too, and a spline can be the shape that is cut (audit SK-033).
export const trimBetween = (model, boundA, boundB, edgeName, keep = 'outside', click = null, samples = null) => onLines(model, [edgeName], plain => trimBetweenPlain(plain, boundA, boundB, edgeName, keep, click, samples));
function trimBetweenPlain(model, boundA, boundB, edgeName, keep = 'outside', click = null, samples = null) {
  if (ovalOf(model, edgeName)) return boundA === boundB || !click ? model : trimOval(model, edgeName, click, samples, [boundA, boundB], keep);
  const curve = model.items.find(item => item.name === edgeName && item.t === 'spline');
  if (curve) return boundA === boundB || !click ? model : trimSpline(model, curve, click[0], click[1], samples?.[edgeName], samples, [boundA, boundB], keep);
  const round = model.items.find(item => item.name === edgeName && (item.t === 'arc' || item.t === 'circle'));
  if (round) return trimBetweenRound(model, boundA, boundB, round, keep, click, samples);
  const edge = model.items.find(item => item.name === edgeName && item.t === 'line');
  const bounds = [boundA, boundB].map(name => edgesOf(model).find(item => item.name === name && canCut(item)));
  if (!edge || bounds.some(bound => !bound) || bounds[0] === bounds[1] || bounds.includes(edge) || endsOf(edge).some(point => !pointAt(model, point)) || bounds.some(bound => endsOf(bound).some(point => !pointAt(model, point)))) return model;
  const own = shapeOfEdge(model, edge);
  const hits = bounds.map(bound => cutterPieces(model, bound, samples).flatMap(piece => carrierCrossings(own, piece)).map(([u, v]) => ({ t: param(own, [u, v]), u, v, line: bound.name })));
  if (hits.some(list => !list.length)) return model;
  // the pair of crossings, one on each bound, nearest each other (a circle crosses twice)
  let best = null;
  for (const x of hits[0]) for (const y of hits[1]) { const gap = Math.abs(x.t - y.t); if (gap > 1e-9 && (!best || gap < best.gap)) best = { gap, low: x.t < y.t ? x : y, high: x.t < y.t ? y : x }; }
  if (!best || best.high.t <= 1e-7 || best.low.t >= 1 - 1e-7) return model;
  const eps = 1e-7;
  let m = model;
  const spot = hit => hit.t <= eps ? [edge.a, true] : hit.t >= 1 - eps ? [edge.b, true] : [null, false];
  const make = hit => { const [end, ends] = spot(hit); if (ends) return end; const [next, name] = cutPoint(m, hit, edge.name); m = next; return name; };
  const low = make(best.low), high = make(best.high);
  const pieces = keep === 'inside' ? [{ a: low, b: high }] : [low !== edge.a && { a: edge.a, b: low }, high !== edge.b && { a: high, b: edge.b }].filter(Boolean);
  if (keep === 'inside' && low === edge.a && high === edge.b) return model;      // the span is the whole line: nothing to take away
  const level = model.items.filter(item => ['horizontal', 'vertical'].includes(item.t) && item.refs.length === 1 && item.refs[0] === edge.name);
  const aside = setRulesAside(m, edge);      // the rules that still hold go to the pieces, as Trim does (trimStraight)
  m = removeDependents({ ...aside, items: aside.items.filter(item => item !== edge) }, new Set([edge.name]));
  const made = [];
  for (const piece of pieces) {
    const [next, fresh] = addEdge(m, 'line', piece); m = next; made.push({ ...piece, name: fresh });
    for (const rule of level) m = addRule(m, rule.t, [fresh]);
  }
  m = keepRules(m, edge, item => linePieceFor(m, edge, own, made, item));
  return dropLoosePoints(m, [edge.a, edge.b, low, high]);
}

// The same for an arc or a circle (S-i): the two crossings, one on each bound, that lie nearest each other along it. On an arc they must lie on the arc itself;
// a circle becomes the arc that is kept (inside: from the first crossing to the second, counter-clockwise; outside: the rest).
function trimBetweenRound(model, boundA, boundB, edge, keep, click = null, samples = null) {
  const bounds = [boundA, boundB].map(name => edgesOf(model).find(item => item.name === name && canCut(item)));
  if (bounds.some(bound => !bound) || bounds[0] === bounds[1] || bounds.includes(edge) || endsOf(edge).some(point => !pointAt(model, point)) || bounds.some(bound => endsOf(bound).some(point => !pointAt(model, point)))) return model;
  const own = shapeOfEdge(model, edge), full = edge.t === 'circle', span = full ? 2 * Math.PI : own.sweep, eps = 1e-7;
  const hits = bounds.map(bound => cutterPieces(model, bound, samples).flatMap(piece => carrierCrossings(own, piece)).map(([u, v]) => ({ t: param(own, [u, v]), u, v, line: bound.name })).filter(hit => full || (hit.t > eps && hit.t < span - eps)));
  if (hits.some(list => !list.length)) return model;
  let best = null;
  // With a click: the span round it, from a crossing on one bound to the next on the other (21 Nov, in the app: Outside on a circle between
  // two lines, clicked on its right, kept the left arc, the pair of crossings nearest each other, whichever side that was). On a circle the
  // span may run on past 2 pi (low to high counter-clockwise); without a click, or no span round it, the two crossings nearest each other.
  const at = click && param(own, click), turn = t => ((t % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
  if (Number.isFinite(at)) for (const x of hits[0]) for (const y of hits[1]) for (const [low, high] of [[x, y], [y, x]]) {
    const gap = full ? turn(high.t - low.t) : high.t - low.t, into = full ? turn(at - low.t) : at - low.t;
    if (gap > 1e-9 && into > 0 && into < gap && (!best || gap < best.gap)) best = { gap, low, high };
  }
  if (!best) for (const x of hits[0]) for (const y of hits[1]) { const gap = Math.abs(x.t - y.t); if (gap > 1e-9 && (!best || gap < best.gap)) best = { gap, low: x.t < y.t ? x : y, high: x.t < y.t ? y : x }; }
  if (!best) return model;
  let m = model, lowName, highName;
  [m, lowName] = cutPoint(m, best.low, edge.name); [m, highName] = cutPoint(m, best.high, edge.name);
  const level = [];
  let pieces;
  if (full) pieces = [keep === 'inside' ? { a: lowName, b: highName } : { a: highName, b: lowName }];
  else pieces = keep === 'inside' ? [{ a: lowName, b: highName }] : [{ a: edge.a, b: lowName }, { a: highName, b: edge.b }];
  const cw = full ? false : edge.cw;
  m = { ...m, items: m.items.filter(item => item !== edge) };
  const made = [];
  for (const piece of pieces) { let name; [m, name] = addEdge(m, 'arc', { c: edge.c, a: piece.a, b: piece.b, cw }); made.push(name); }
  m = carryOver(m, edge.name, made[0], made.length === 2 ? [{ t: 'equal', refs: made }] : []);
  void level;
  return dropLoosePoints(m, full ? [lowName, highName] : [edge.a, edge.b, lowName, highName]);
}

// Lengthen the end of a line or an arc nearest the clicked spot (u, v) to the first edge it would meet; an arc grows along its own circle.
// A spline (P15) runs on along its end tangent (from its drawn outline, `samples`): the place it meets is added as a new last (or first) fit
// point, held on what it meets, so the curve passes through its old end and on to there.
export const extendEdge = (model, name, u, v, samples = null) => onLines(model, [name], plain => extendEdgePlain(plain, name, u, v, samples));
function extendEdgePlain(model, name, u, v, samples = null) {
  const { own: ownSamples, curves } = splitSamples(samples, name);
  const spline = model.items.find(item => item.name === name && item.t === 'spline');
  if (spline) return extendSpline(model, spline, u, v, ownSamples, curves);
  const edge = model.items.find(item => item.name === name && (item.t === 'line' || item.t === 'arc'));
  if (!edge) return model;
  if (endsOf(edge).some(point => !pointAt(model, point))) return model;
  const own = shapeOfEdge(model, edge), a = pointAt(model, edge.a), b = pointAt(model, edge.b);
  const end = Math.hypot(u - a.u, v - a.v) <= Math.hypot(u - b.u, v - b.v) ? 'a' : 'b';
  const touching = new Set([edge.a, edge.b]);
  let best = null;
  for (const cut of crossingsOn(model, edge, curves)) {
    const other = edgesOf(model).find(item => item.name === cut.line);
    if ((other.t === 'spline' ? splineEnds(other) : [other.a, other.b]).some(point => touching.has(point))) continue;      // a neighbour that already shares an end is not what it runs on to
    let reach;
    if (edge.t === 'line') reach = end === 'b' ? cut.t - 1 : -cut.t;
    else reach = end === 'b' ? cut.t - own.sweep : TAU - cut.t;
    if (reach > 1e-7 && (!best || reach < best.reach)) best = { ...cut, reach };
  }
  if (!best) return model;
  // An end that other shapes also use (a polyline or rectangle corner) is detached: the extended edge gets its own new end point, so the neighbour keeps its end where it was.
  const shared = model.items.some(item => item !== edge && item.t !== 'point' && (['a', 'b', 'c', 'p'].some(key => item[key] === edge[end]) || item.points?.includes(edge[end]) || item.refs?.includes(edge[end])));
  if (shared) {
    const [withPoint, made] = addPoint(model, best.u, best.v);
    const detached = { ...withPoint, items: withPoint.items.map(item => item === edge ? { ...item, [end]: made } : item) };
    return addMidpoint(detached, made, best.line, 'online');
  }
  const moved = { ...model, items: model.items.map(item => item.t === 'point' && item.name === edge[end] ? { ...item, u: best.u, v: best.v } : item) };
  return addMidpoint(moved, edge[end], best.line, 'online');
}
export const extendLine = extendEdge;
// Trim to closest, drag form: press on a line or arc and drag from `from` to `to` (sketch coordinates). The end nearest the press is run on to the next shape when the drag points
// along the shape away from its other end (outward past that end); a drag across the shape or back inward does nothing. Returns the model, unchanged when nothing applies.
export const dragExtend = (model, name, from, to, samples = null) => onLines(model, [name], plain => dragExtendPlain(plain, name, from, to, samples));
function dragExtendPlain(model, name, from, to, samples = null) {
  const edge = model.items.find(item => item.name === name && (item.t === 'line' || item.t === 'arc'));
  if (!edge) return model;
  const a = pointAt(model, edge.a), b = pointAt(model, edge.b);
  if (!a || !b) return model;
  const nearA = Math.hypot(from[0] - a.u, from[1] - a.v) <= Math.hypot(from[0] - b.u, from[1] - b.v);
  const [tip, rest] = nearA ? [a, b] : [b, a];
  const out = [tip.u - rest.u, tip.v - rest.v], drag = [to[0] - from[0], to[1] - from[1]];
  const size = Math.hypot(...out) * Math.hypot(...drag);
  if (size < 1e-18 || (out[0] * drag[0] + out[1] * drag[1]) / size < 0.5) return model;      // within 60 degrees of the way the end points
  return extendEdge(model, name, tip.u, tip.v, samples);
}
function extendSpline(model, edge, u, v, samples, curves = null) {
  if (!samples || samples.length < 2 || edge.points[0] === edge.points[edge.points.length - 1]) return model;
  if (edge.points.some(point => !pointAt(model, point))) return model;
  const first = pointAt(model, edge.points[0]), last = pointAt(model, edge.points[edge.points.length - 1]);
  const atStart = Math.hypot(u - first.u, v - first.v) < Math.hypot(u - last.u, v - last.v);
  const [tip, behind] = atStart ? [samples[0], samples[1]] : [samples[samples.length - 1], samples[samples.length - 2]];
  const du = tip[0] - behind[0], dv = tip[1] - behind[1], length = Math.hypot(du, dv);
  if (length < 1e-12) return model;
  const ray = { k: 'line', a: tip, b: [tip[0] + du / length, tip[1] + dv / length] };      // one metre on: param is the reach in metres
  let best = null;
  for (const other of edgesOf(model)) {
    if (other.name === edge.name || !canCut(other) || roundsEnd(model, other, edge)) continue;
    if ((other.t === 'spline' ? splineEnds(other) : [other.a, other.b]).some(point => edge.points.includes(point))) continue;       // a neighbour that already shares an end
    for (const piece of cutterPieces(model, other, curves)) {
      for (const [cu, cv] of carrierCrossings(ray, piece)) {
        const reach = param(ray, [cu, cv]);
        if (reach > 1e-7 && (!best || reach < best.reach)) best = { u: cu, v: cv, reach, line: other.name };
      }
    }
  }
  if (!best) return model;
  const [withPoint, made] = addPoint(model, best.u, best.v);
  const points = atStart ? [made, ...edge.points] : [...edge.points, made];
  const grown = { ...withPoint, items: withPoint.items.map(item => item === edge ? { ...item, points } : item) };
  return addMidpoint(grown, made, best.line, 'online');
}

// Extend to a surface: lengthen the end of a line or an arc nearest (u, v) up to the first place it meets the body where the sketch plane cuts it
// (`segments`: [[u1, v1], [u2, v2]] pieces of that section, as meshSection gives them). Nothing is added to the sketch but the moved end point.
export const extendEdgeToSegments = (model, name, u, v, segments) => onLines(model, [name], plain => extendEdgeToSegmentsPlain(plain, name, u, v, segments));
function extendEdgeToSegmentsPlain(model, name, u, v, segments) {
  const edge = model.items.find(item => item.name === name && (item.t === 'line' || item.t === 'arc'));
  if (!edge || !segments?.length) return model;
  if (endsOf(edge).some(point => !pointAt(model, point))) return model;
  const own = shapeOfEdge(model, edge), a = pointAt(model, edge.a), b = pointAt(model, edge.b);
  const end = Math.hypot(u - a.u, v - a.v) <= Math.hypot(u - b.u, v - b.v) ? 'a' : 'b';
  let best = null;
  for (const [p, q] of segments) {
    for (const [cu, cv] of carrierCrossings(own, { k: 'line', a: p, b: q })) {
      const t = param(own, [cu, cv]);
      const reach = edge.t === 'line' ? (end === 'b' ? t - 1 : -t) : (end === 'b' ? t - own.sweep : TAU - t);
      if (reach > 1e-7 && (!best || reach < best.reach)) best = { u: cu, v: cv, reach };
    }
  }
  if (!best) return model;
  return { ...model, items: model.items.map(item => item.t === 'point' && item.name === edge[end] ? { ...item, u: best.u, v: best.v } : item) };
}

// ---------------------------------------------------------------- 2D fillet
// The two lines or arcs that end at a point (construction edges aside), as [edge, edge]; null when it is not exactly two.
export function cornerEdges(model, pointName) {
  const edges = edgesOf(model).filter(item => (item.t === 'line' || item.t === 'arc') && (item.a === pointName || item.b === pointName) && !isConstruction(model, item.name));
  return edges.length === 2 ? edges : null;
}
// The two straight lines that meet at a point, as [line, line] (null when it is not exactly two lines).
export function cornerLines(model, pointName) {
  const edges = cornerEdges(model, pointName);
  return edges && edges.every(edge => edge.t === 'line') ? edges : null;
}
export const filletsOf = model => model.items.filter(item => item.t === 'fillet');
// The corner point a fillet rounds: the one it names, or the end its two edges share.
export function filletPoint(model, item) {
  if (item.p) return item.p;
  const named = edgesOf(model), first = named.find(row => row.name === item.a), second = named.find(row => row.name === item.b);
  return first && second ? [first.a, first.b].find(name => name === second.a || name === second.b) || null : null;
}
// Round the corner at `pointName` (two lines, a line and an arc, or two arcs) with a `fillet` statement: the solver puts the arc of `radius`
// (metres; `text` is the expression typed, kept in the dimensions list so it can follow a parameter) where it touches both edges and draws
// the edges cut back to it, the same as `fillet NAME P R` typed by hand. The corner point stays, so dimensions to it still hold. A corner of
// two lines too short for that radius is refused here (null); the solver refuses the rest with its own message.
export function filletCorner(model, pointName, radius, text = null) {
  const edges = cornerEdges(model, pointName), corner = pointAt(model, pointName);
  if (!edges || !corner || !(radius > 0)) return null;
  if (filletsOf(model).some(item => filletPoint(model, item) === pointName)) return null;      // already rounded
  if (edges.every(edge => edge.t === 'line')) {
    const far = line => pointAt(model, line.a === pointName ? line.b : line.a);
    const [pa, pb] = [far(edges[0]), far(edges[1])];
    if (!pa || !pb) return null;
    const lengthA = Math.hypot(pa.u - corner.u, pa.v - corner.v), lengthB = Math.hypot(pb.u - corner.u, pb.v - corner.v);
    if (lengthA < 1e-12 || lengthB < 1e-12) return null;
    const ua = [(pa.u - corner.u) / lengthA, (pa.v - corner.v) / lengthA], ub = [(pb.u - corner.u) / lengthB, (pb.v - corner.v) / lengthB];
    const cross = ua[0] * ub[1] - ua[1] * ub[0], dot = ua[0] * ub[0] + ua[1] * ub[1];
    if (Math.abs(cross) < 1e-9) return null;                       // the lines run along each other: there is no corner
    const reach = radius / Math.tan(Math.acos(Math.max(-1, Math.min(1, dot))) / 2);
    if (reach >= lengthA - 1e-9 || reach >= lengthB - 1e-9) return null;
  }
  const name = fresh(model, 'f');
  const shared = edges[0].a === edges[1].a || edges[0].a === edges[1].b ? edges[0].a : edges[0].b;
  const other = edges[0].a === shared ? edges[0].b : edges[0].a;
  const both = other === edges[1].a || other === edges[1].b;      // the two meet at both ends (a chord and its arc): name the corner
  const item = both ? { t: 'fillet', name, p: pointName, value: `#${model.dims.length}` } : { t: 'fillet', name, a: edges[0].name, b: edges[1].name, value: `#${model.dims.length}` };
  return { ...model, items: [...model.items, item], dims: [...model.dims, text ?? mtLength(radius, 6, ' ')] };
}

// ---------------------------------------------------------------- copying: mirror and pattern
// A copy of some edges through a map of points. Points the map leaves where they are (on a mirror line) are shared with the original, so a
// shape that touches the line stays joined to its mirror image; every other point gets a new name. Rules among the copied edges come along
// when `keepRules(kind)` says they still hold under the map.
const endsOf = item => item.t === 'spline' ? item.points : (item.t === 'circle' || item.t === 'ellipse') ? [item.c] : item.t === 'arc' ? [item.c, item.a, item.b] : [item.a, item.b];
// The two edges a fillet or chamfer of its own statement rounds, in the order the statement has them (null: it is a side of a shape).
function cornerBetween(model, item) {
  const row = item.corner && shapesOf(model).get(item.name);
  if (!row) return null;
  const words = row.t === 'fillet' ? [null, null, row.a, row.b] : row.text.trim().split(/\s+/), edges = edgesOf(model).filter(edge => !edge.corner);
  const named = [words[2], words[3]];
  if (named.every(name => edges.some(edge => edge.name === name))) return named;
  const at = endsOf(item), touching = edges.filter(edge => model.made?.parts?.[edge.name]?.points?.some(point => at.includes(point))).map(edge => edge.name);      // given by its corner point
  const order = name => (model.made.parts[name].points.includes(at[0]) ? 0 : 1);
  return touching.length === 2 ? touching.sort((x, y) => order(x) - order(y)) : null;
}
const COPYABLE = ['line', 'axis', 'arc', 'circle', 'ellipse', 'spline'];      // an ellipse was missing: Mirror and Pattern silently copied nothing (sketch pass 10)

// A copied circle keeps its original's radius, and a copied ellipse its half-axes (its major and minor dimensions are written again for the copy, on the same
// entries): the copy's size follows the original instead of being left free. `edge` maps each original edge name to its copy.
function keepSizes(m, model, edges, edge) {
  for (const item of edges) if (item.t === 'circle' && edge.has(item.name)) m = addRule(m, 'equal', [item.name, edge.get(item.name)]);
  for (const item of edges) {
    if (item.t !== 'ellipse' || !edge.has(item.name)) continue;
    const sizes = model.items.filter(row => row.t === 'dim' && (row.kind === 'major' || row.kind === 'minor') && row.edge === item.name);
    m = { ...m, items: [...m.items, ...sizes.map(row => ({ ...row, edge: edge.get(item.name), at: undefined }))] };
  }
  return m;
}

function copyEdges(model, names, map, { flip = false, keepRules = () => true, link = null, made = null } = {}) {
  const wanted = new Set(names), all = edgesOf(model).filter(item => wanted.has(item.name) && COPYABLE.includes(item.t));
  const corners = all.filter(item => item.corner).map(item => ({ item, between: cornerBetween(model, item) })).filter(row => row.between?.every(name => wanted.has(name)));      // a fillet or chamfer copied with its two edges is written again at the copy's corner
  const edges = all.filter(item => !corners.some(row => row.item === item));
  if (!edges.length) return model;
  let m = model; const point = new Map(), edge = new Map(), pairs = [];
  const copyPoint = name => {
    if (point.has(name)) return point.get(name);
    const old = pointAt(m, name), [u, v] = map(old.u, old.v);
    if (Math.hypot(u - old.u, v - old.v) < 1e-9) { point.set(name, name); return name; }     // on the mirror line: the same point
    const [next, fresh] = addPoint(m, u, v); m = next; point.set(name, fresh); pairs.push([name, fresh]); return fresh;
  };
  for (const item of edges) {
    const mapped = endsOf(item).map(copyPoint);
    if (mapped.every((name, index) => name === endsOf(item)[index])) continue;      // every point stays: the copy would lie on the original
    let fields;
    if (item.t === 'line' || item.t === 'axis') fields = { a: mapped[0], b: mapped[1] };
    else if (item.t === 'arc') fields = { c: mapped[0], a: mapped[1], b: mapped[2], cw: flip ? !item.cw : item.cw };
    else if (item.t === 'circle') fields = { c: mapped[0], r: item.r };
    else if (item.t === 'ellipse') {      // the long axis turns as the map turns a direction along it (a mirror flips the turn, a pattern turns it)
      const old = pointAt(model, item.c), angle = (item.turn || 0) * Math.PI / 180, [u0, v0] = map(old.u, old.v), [u1, v1] = map(old.u + Math.cos(angle) * 1e-3, old.v + Math.sin(angle) * 1e-3);
      fields = { c: mapped[0], rx: item.rx, ry: item.ry, turn: Number((Math.atan2(v1 - v0, u1 - u0) * 180 / Math.PI).toFixed(6)) };
    }
    else fields = { points: mapped };
    const [next, name] = addEdge(m, item.t, fields); m = next; edge.set(item.name, name);
  }
  for (const { item, between } of corners) {
    const [a, b] = between.map(name => edge.get(name)), row = shapesOf(model).get(item.name);
    if (!a || !b) continue;
    const name = fresh(m, row.t === 'fillet' ? 'f' : 'ch');
    if (row.t === 'fillet') m = appended(m, { t: 'fillet', name, a, b, value: row.value });
    else { const words = row.text.trim().split(/\s+/); m = appended(m, { t: 'raw', text: ['chamfer', name, a, b, ...words.slice(words[2] === between[0] || words[2] === between[1] ? 4 : 3)].join(' ') }); }
  }
  for (const [original, copy] of edge) if (isConstruction(model, original)) m = setConstruction(m, copy, true);      // a copy of construction geometry is construction (a mirrored polygon's circle made the profile invalid)
  if (made) { made.pairs = pairs; made.edges = [...edge.values()]; made.map = edge; }
  if (link) {     // linked: every copied point is the mirror image of its original, and a copied circle keeps its original's radius, so edits follow
    for (const [original, copy] of pairs) m = { ...m, items: [...m.items, { t: 'symmetric', a: original, b: copy, line: link }] };
    return keepSizes(m, model, edges, edge);
  }
  for (const rule of model.items) {
    if (!EDGE_RULES.includes(rule.t) || !keepRules(rule.t) || !rule.refs.every((ref, i) => edge.has(ref) || i > 1 && TOUCH_SIDES.includes(ref))) continue;
    m = addRule(m, rule.t, rule.refs.map(ref => edge.get(ref) ?? ref));
  }
  return m;
}

// Copies of the named edges reflected in a line (a line or centre line edge of the sketch).
// The origin's own axes, H (along the first axis) and V (along the second): lines the solver knows by those names, so a mirror or a symmetric rule
// can use them with no line drawn (sketch pass 10: Mirror about the origin's vertical axis needed a centre line drawn on top of it)
export const ORIGIN_AXES = { H: { a: { u: 0, v: 0 }, b: { u: 1, v: 0 } }, V: { a: { u: 0, v: 0 }, b: { u: 0, v: 1 } } };
export function mirrorEdges(model, names, axisName, linked = false) {
  const axis = ORIGIN_AXES[axisName] ? { ...ORIGIN_AXES[axisName], builtin: true } : edgesOf(model).find(item => (item.t === 'line' || item.t === 'axis') && item.name === axisName);
  if (!axis || names.includes(axisName)) return model;
  const a = axis.builtin ? axis.a : pointAt(model, axis.a), b = axis.builtin ? axis.b : pointAt(model, axis.b), length = Math.hypot(b.u - a.u, b.v - a.v);
  if (length < 1e-12) return model;
  const du = (b.u - a.u) / length, dv = (b.v - a.v) / length;
  const level = Math.abs(dv) < 1e-9 || Math.abs(du) < 1e-9;      // horizontal and vertical rules survive a mirror in a level or upright line only
  const map = (u, v) => { const x = u - a.u, y = v - a.v, along = x * du + y * dv; return [a.u + 2 * along * du - x, a.v + 2 * along * dv - y]; };
  return copyEdges(model, names, map, { flip: true, keepRules: kind => level || (kind !== 'horizontal' && kind !== 'vertical'), link: linked ? axisName : null });
}

// `count` copies in all, the original included, each one a step (du, dv) further along. Linked, each copy is tied to the one before it by
// `dim dx` and `dim dy` between matching points, all sharing the same two dimension entries: change the step once and every copy follows.
// Options (SolidCraft's rectangular pattern): `count2` copies along a second step (du2, dv2) make a grid; `align` 'left' (the copies run
// on from the original: the default), 'centre' (the original in the middle of the row) or 'right' (the copies run back from it);
// `reversed` turns both steps round.
export function patternEdges(model, names, count, du, dv, linked = false, options = {}) {
  if (!(count >= 2) || !(Math.abs(du) > 1e-9 || Math.abs(dv) > 1e-9)) return model;      // one copy is the original; with no step the copies would lie on one another
  const { count2 = 1, du2 = 0, dv2 = 0, align = 'left', reversed = false } = options;
  const turn = reversed ? -1 : 1;
  const split = n => align === 'centre' || align === 'center' ? [n - 1 - Math.floor((n - 1) / 2), Math.floor((n - 1) / 2)] : align === 'right' ? [0, n - 1] : [n - 1, 0];
  const text = value => mtLength(Math.abs(value), 6, ' ');
  let m = model;
  const row = (current, n, su, sv) => {      // copies of `current` along (su, sv): n - 1 of them, split forward and back by the alignment
    const [ahead, back] = split(n), sets = [current];
    if (!linked) {
      for (let i = 1; i <= ahead; i++) { const made = {}; m = copyEdges(m, current, (u, v) => [u + i * su, v + i * sv], { made }); sets.push(made.edges || []); }
      for (let i = 1; i <= back; i++) { const made = {}; m = copyEdges(m, current, (u, v) => [u - i * su, v - i * sv], { made }); sets.push(made.edges || []); }
      return sets;
    }
    const shared = {};
    for (const [axis, step] of [['dx', su], ['dy', sv]]) if (Math.abs(step) > 1e-9) { shared[axis] = m.dims.length; m = { ...m, dims: [...m.dims, text(step)] }; }
    for (const [steps, sign] of [[ahead, 1], [back, -1]]) {
      let from = current;
      for (let i = 0; i < steps; i++) {
        const made = {};
        m = copyEdges(m, from, (u, v) => [u + sign * su, v + sign * sv], { made, keepRules: () => false });     // the offsets hold the copy's shape: its rules would only repeat them
        for (const [original, copy] of made.pairs || []) {
          for (const [axis, step] of [['dx', sign * su], ['dy', sign * sv]]) {
            // a step with none along one axis keeps the copy level (or upright) with its original: its position there would otherwise stay free
            if (shared[axis] === undefined) { m = addRule(m, axis === 'dx' ? 'vertical' : 'horizontal', [original, copy]); continue; }
            const [a, b] = step > 0 ? [original, copy] : [copy, original];       // written so the value is positive
            m = { ...m, items: [...m.items, { t: 'dim', kind: axis, a, b, value: `#${shared[axis]}` }] };
          }
        }
        if (made.map) m = keepSizes(m, m, m.items.filter(row => row.name && made.map.has(row.name)), made.map);      // the originals this copy was made from
        from = made.edges || []; sets.push(from);
      }
    }
    return sets;
  };
  const first = row(names, count, turn * du, turn * dv);
  if (count2 >= 2 && (Math.abs(du2) > 1e-9 || Math.abs(dv2) > 1e-9)) for (const set of first) row(set, count2, turn * du2, turn * dv2);
  return m;
}

// "3, 20, 0": the number of copies and the step along each axis in millimetres. "3, 20, 0, 2, 0, 15" adds a second direction (a grid of
// 3 x 2); a last word centre|right sets where the original sits in each row, and reversed turns the steps round.
// `parameters`: a count or a step may then be an expression (`n, pitch, 0`, between commas); `texts` says which were, as typed (SK-045).
export function readPattern(text, parameters = null) {
  if (parameters && /[,;]/.test(text)) {
    const cells = String(text).split(/[,;]/).map(cell => cell.trim()), last = /^(.*?)((?:\s+(?:reversed|reverse|left|centre|center|right))+)$/i.exec(cells[cells.length - 1]), texts = {};
    if (last) cells[cells.length - 1] = last[1].trim();
    const plain = cells.map((cell, index) => {
      if (!cell || Number.isFinite(Number(cell))) return cell;
      const typed = withPrefix(cell, parameters), value = index % 3 === 0 ? evalCount(typed, parameters) : evalDimension(typed, parameters) * 1000;
      texts[['count', 'du', 'dv', 'count2', 'du2', 'dv2'][index]] = cell;
      return Number.isFinite(value) ? String(value) : 'x';
    });
    const rule = readPattern(plain.join(', ') + (last ? last[2] : ''));
    return rule && Object.keys(texts).length ? { ...rule, texts } : rule;
  }
  const words = String(text).split(/[,;\s]+/).filter(Boolean);
  const extra = {};
  while (words.length && /^[a-z]+$/i.test(words[words.length - 1])) {
    const word = words.pop().toLowerCase();
    if (word === 'reversed' || word === 'reverse') extra.reversed = true;
    else if (['left', 'centre', 'center', 'right'].includes(word)) extra.align = word === 'center' ? 'centre' : word;
    else return null;
  }
  const parts = words.map(Number);
  if ((parts.length !== 3 && parts.length !== 6) || parts.some(value => !Number.isFinite(value)) || !Number.isInteger(parts[0]) || parts[0] < 2 || parts[0] > 100) return null;
  if (Math.hypot(parts[1], parts[2]) < 1e-6) return null;
  const out = { count: parts[0], du: parts[1] / 1000, dv: parts[2] / 1000 };
  if (parts.length === 6) {
    if (!Number.isInteger(parts[3]) || parts[3] < 1 || parts[3] > 100 || (parts[3] > 1 && Math.hypot(parts[4], parts[5]) < 1e-6)) return null;
    Object.assign(out, { count2: parts[3], du2: parts[4] / 1000, dv2: parts[5] / 1000 });
  }
  return Object.assign(out, extra);
}

// ---------------------------------------------------------------- editing
// `ellipses` {name: [major, minor]}: an ellipse's sizes as its dimensions set them (a `dim major` edited to 28 mm left the statement, the snaps and
// the properties panel at the 20 mm it was drawn with, and deleting the dimension sprang it back to 20 mm).
// `answer`: the whole of the solver's answer, for the sides of the shapes (madeEdgesOf) and the region names (namedRegions).
export function applySolved(model, points = {}, radii = {}, ellipses = {}, answer = null) {
  if (answer) model = { ...namedRegions(model, answer), ...(answer.parts ? { made: madeFrom(model, answer) } : {}) };
  const moved = answer?.blocks && copiesAt(model.items, answer.blocks);      // a copy of a block is where the solver put it (SK-114)
  if (moved) {
    const written = { ...model.made?.written };
    for (const [old, text] of moved.texts) if (written[old]) written[text] = written[old];
    model = { ...model, items: moved.items, ...(model.made ? { made: { ...model.made, written } } : {}) };
  }
  const derived = {};
  const own = new Set(model.items.filter(item => item.t === 'point').map(item => item.name));
  for (const item of model.items) {
    if (item.t === 'raw') {      // a shorthand's points (R.p1, k.c, off.q0 ...) can be picked and snapped to like a fillet's (P3)
      const head = item.text.split(/\s+/)[1];
      if (!head) continue;
      for (const [name, at] of Object.entries(points)) if (name.startsWith(`${head}.`) && !own.has(name)) derived[name] = { t: 'point', name, u: at[0], v: at[1], derived: true, raw: head };
      continue;
    }
    if (item.t !== 'fillet' || !item.name) continue;
    for (const suffix of FILLET_POINTS) {
      const name = `${item.name}.${suffix}`, at = points[name];
      if (at) derived[name] = { t: 'point', name, u: at[0], v: at[1], derived: true, fillet: item.name };
    }
  }
  return { ...model, derived, items: model.items.map(item => {
    if (item.t === 'point' && points[item.name]) return { ...item, u: points[item.name][0], v: points[item.name][1] };
    if (item.t === 'circle' && radii[item.name] !== undefined) return { ...item, r: radii[item.name] };
    if (item.t === 'ellipse' && Array.isArray(ellipses?.[item.name])) { const [rx, ry] = ellipses[item.name]; return rx === item.rx && ry === item.ry ? item : { ...item, rx, ry }; }
    return item;
  }) };
}
// What changes one side of a shape (`run`) works on the shape written out; when it changed nothing the shape stays the statement it is.
function onLines(model, names, run) { if (names.some(name => copyOf(model, name))) return model; const plain = writtenOut(model, names), out = run(plain); return out === plain ? model : out; }
// A region statement says which edges are round it, by the side it lies on (audit SK-101: a place alone was another region, or none, once the
// sizes changed). The solver writes the names (`region_statements`, one for each region statement, in order).
export function namedRegions(model, answer) {
  const rows = answer.region_statements || [], regions = model.items.filter(isRegion);
  if (!rows.length || rows.length !== regions.length || rows.every((text, index) => text === regions[index].text)) return model;
  return { ...model, items: model.items.map(item => { const at = regions.indexOf(item); return at < 0 ? item : { ...item, text: rows[at] }; }) };
}
export const isRegion = item => item.t === 'raw' && /^region\s/.test(item.text.trim());
// A region statement without the names of edges that are gone; the next solve names what is round it now.
function regionWithout(item, dead) {
  const words = item.text.trim().split(/\s+/), sides = { left: [], right: [] };
  let side = null;
  for (const word of words.slice(3)) if (sides[word]) side = word; else if (side && !dead(word)) sides[side].push(word);
  return { ...item, text: [...words.slice(0, 3), ...Object.entries(sides).flatMap(([key, names]) => (names.length ? [key, ...names] : []))].join(' ') };
}
export function movePoint(model, name, u, v) {
  return { ...model, items: model.items.map(item => item.t === 'point' && item.name === name ? { ...item, u, v } : item) };
}

// The points that a vertical rule (axis 'u': same across) or a horizontal one (axis 'v': same height) ties to `name`, `name` among them:
// a vertical line's two ends, two points held vertical, and so on through the chain.
export function ruleGroup(model, name, axis) {
  const rule = axis === 'u' ? 'vertical' : 'horizontal', lines = new Map(model.items.filter(item => item.t === 'line').map(item => [item.name, item]));
  const links = [];
  for (const item of model.items) {
    if (item.t !== rule || !item.refs) continue;
    if (item.refs.length === 1 && lines.has(item.refs[0])) links.push([lines.get(item.refs[0]).a, lines.get(item.refs[0]).b]);
    else if (item.refs.length === 2 && item.refs.every(ref => !lines.has(ref))) links.push(item.refs);
  }
  const group = new Set([name]);
  for (let grew = true; grew;) {
    grew = false;
    for (const [a, b] of links) if (group.has(a) !== group.has(b)) { group.add(group.has(a) ? b : a); grew = true; }
  }
  return [...group];
}
// A point given a typed position (Across, Up): the points tied to it by vertical rules move across with it and those tied by horizontal
// rules move up with it, so the solver is not left to split the move between them (hand build item 8: 78 typed came out 78.25). Returns
// the moved model and the targets to hold while solving ({ name: [u, v] }).
export function moveTyped(model, name, u, v) {
  const here = pointAt(model, name);
  if (!here) return { model, targets: {} };
  const du = u - here.u, dv = v - here.v, shift = new Map();
  const add = (point, step) => { const now = shift.get(point) || [0, 0]; shift.set(point, [now[0] + step[0], now[1] + step[1]]); };
  if (Math.abs(du) > 0) for (const point of ruleGroup(model, name, 'u')) add(point, [du, 0]);
  if (Math.abs(dv) > 0) for (const point of ruleGroup(model, name, 'v')) add(point, [0, dv]);
  if (!shift.size) shift.set(name, [0, 0]);
  const targets = {};
  let m = model;
  for (const [point, [su, sv]] of shift) {
    const at = pointAt(m, point); if (!at || point === ORIGIN) continue;
    targets[point] = [at.u + su, at.v + sv]; m = movePoint(m, point, at.u + su, at.v + sv);
  }
  return { model: m, targets };
}

// Typed positions are kept (hand build item 31): each point given Across/Up in the properties panel is held where it was typed in every later
// solve (the solver moves the other points first), until it is typed again or dragged. Returns the solver's `drag` targets: the holds of
// points that still exist, with `extra` (this edit's own targets) on top; null when there is nothing to hold.
export function heldTargets(model, holds = {}, extra = null) {
  const out = {};
  for (const [name, at] of Object.entries(holds)) if (pointAt(model, name)) out[name] = at;
  Object.assign(out, extra || {});
  return Object.keys(out).length ? out : null;
}

// Two points become one: every reference moves to `keep`, and an edge left with both ends on it is removed.
export function mergePoints(model, keep, drop) {
  if (keep === drop) return model;
  if (isDerivedPoint(model, drop) && (keep === ORIGIN || isDerivedPoint(model, keep)) && (copyOf(model, drop) || copyOf(model, keep))) return appended(model, { t: 'coincident', a: drop, b: keep });      // two copies joined: a joint (SK-139)
  if (drop === ORIGIN) return mergePoints(model, drop, keep);      // the origin is the one point that always stays
  if (isDerivedPoint(model, drop)) {                                 // a fillet's own point has no statement to drop: the other point joins it
    if (isDerivedPoint(model, keep) || keep === ORIGIN) return model;
    return mergePoints(model, drop, keep);
  }
  const swap = name => name === drop ? keep : name;
  const dropped = new Set();
  const items = model.items.filter(item => !(item.t === 'point' && item.name === drop)).map(item => {
    if (item.t === 'line' || item.t === 'axis') { const next = { ...item, a: swap(item.a), b: swap(item.b) }; if (next.a === next.b) { dropped.add(item.name); return null; } return next; }
    if (item.t === 'arc') { const next = { ...item, c: swap(item.c), a: swap(item.a), b: swap(item.b) }; if (next.a === next.b) { dropped.add(item.name); return null; } return next; }
    if (item.t === 'circle' || item.t === 'ellipse') return { ...item, c: swap(item.c) };
    if (item.t === 'spline') return { ...item, points: item.points.map(swap) };
    if (EDGE_RULES.includes(item.t)) return { ...item, refs: item.refs.map(swap) };
    if (POINT_LINE_RULES.includes(item.t) && item.c) { const next = { ...item, a: swap(item.a), b: swap(item.b), c: swap(item.c) }; return next.b === next.c ? null : next; }
    if (POINT_LINE_RULES.includes(item.t)) return { ...item, a: swap(item.a) };
    if (item.t === 'symmetric') { const next = { ...item, a: swap(item.a), b: swap(item.b) }; return next.a === next.b ? null : next; }
    if (item.t === 'fix') return { ...item, a: swap(item.a) };
    if (item.t === 'fillet' && item.p) return { ...item, p: swap(item.p) };
    if (item.t === 'coincident') { const next = { ...item, a: swap(item.a), b: swap(item.b) }; return next.a === next.b ? null : next; }      // joined by the merge already
    if (item.t === 'dim' && item.kind === 'anglepts') { const next = { ...item, a: swap(item.a), b: swap(item.b), c: swap(item.c) }; return new Set([next.a, next.b, next.c]).size < 3 ? null : next; }
    if (item.t === 'dim' && item.kind === 'gap') return { ...item, a: swap(item.a) };
    // EDGE_DIMS holds the ellipse's major and minor too: a list typed out here once left them out and a merge dropped them (corner trim of two arcs)
    if (item.t === 'dim' && !EDGE_DIMS.includes(item.kind) && !['angle', 'corner', 'between'].includes(item.kind)) { const next = { ...item, a: swap(item.a), b: swap(item.b) }; return next.a === next.b ? null : next; }
    return item;
  }).filter(Boolean);
  return removeDependents({ ...model, items }, dropped);
}

function removeDependents(model, deadEdges, deadPoints = new Set()) {
  // A construction list keeps the names still there; a statement kept as text (offset, a pattern, a linked copy ...) that names a shape or
  // point that is gone goes with it: Select all + Delete left an offset of deleted lines, drawn on with nothing under it (sketch pass 7)
  const dead = name => deadEdges.has(name) || deadPoints.has(name);
  // a distance to the side of a circle that is gone measures to its centre again (SK-010): the condition goes, the dimension stays while its points do
  const items = model.items.map(item => (item.t === 'construction' && item.refs?.some(dead) ? { ...item, refs: item.refs.filter(name => !dead(name)) }
    : item.t === 'dim' && item.arcs?.some(row => deadEdges.has(row.edge)) ? { ...item, arcs: item.arcs.filter(row => !deadEdges.has(row.edge)) }
    : isPattern(item) && item.text.trim().split(/\s+/).slice(2).some(dead) ? patternWithout(item, dead)
    : isRegion(item) ? regionWithout(item, dead) : item)).filter(item => {
    if (item.t === 'construction') return item.refs?.length !== 0;
    if (isRegion(item) || isBlock(item) || isCopy(item)) return true;
    if (item.t === 'raw') { const words = item.text.trim().split(/\s+/); return !words.slice(RAW_RULES.has(words[0]) ? 1 : 2).some(dead); }
    if (EDGE_RULES.includes(item.t)) return !item.refs.some(ref => deadEdges.has(ref) || deadPoints.has(ref));
    if (POINT_LINE_RULES.includes(item.t) && item.c) return ![item.a, item.b, item.c].some(name => deadPoints.has(name));
    if (POINT_LINE_RULES.includes(item.t)) return !deadPoints.has(item.a) && !deadEdges.has(item.b);
    if (item.t === 'symmetric') return !dead(item.a) && !dead(item.b) && !deadEdges.has(item.line);      // two points, or two shapes
    if (item.t === 'fix') return !deadPoints.has(item.a);
    if (item.t === 'fillet') return item.p ? !deadPoints.has(item.p) : !deadEdges.has(item.a) && !deadEdges.has(item.b);
    if (item.t === 'coincident') return !deadPoints.has(item.a) && !deadPoints.has(item.b);
    if (item.t === 'dim') {
      if (EDGE_DIMS.includes(item.kind)) return !deadEdges.has(item.edge);
      if (item.kind === 'angle' || item.kind === 'corner' || item.kind === 'between' || item.kind === 'doubleangle') return !deadEdges.has(item.a) && !(item.b && deadEdges.has(item.b));
      if (item.kind === 'pathlength') return !item.edges.some(name => deadEdges.has(name));
      if (item.kind === 'anglepts') return ![item.a, item.b, item.c].some(name => deadPoints.has(name));
      if (item.kind === 'gap') return !deadPoints.has(item.a) && !deadEdges.has(item.b);
      return !deadPoints.has(item.a) && !deadPoints.has(item.b);
    }
    return true;
  });
  const corners = deadEdges.size ? cornersGone(items) : [];      // a fillet or chamfer given by its corner goes with either line there: the solver refused the sketch
  if (corners.length) {
    const names = new Set(corners.map(item => item.name || item.text.trim().split(/\s+/)[1]).filter(Boolean));
    const points = new Set(Object.keys(model.derived || {}).filter(name => names.has(name.split('.').slice(0, -1).join('.'))));
    return removeDependents({ ...model, items: items.filter(item => !corners.includes(item)) }, names, points);
  }
  return pruneDimensions({ ...model, items });
}
// A pattern with one of the shapes it copies gone copies the others; without its centre, or with nothing left to copy, it goes too.
function patternWithout(item, dead) {
  const p = readPatternItem(item), items = p.items.filter(name => !dead(name));
  return items.length ? writePatternItem({ ...p, items }) : item;
}
// The fillets and chamfers given by a drawn point where fewer than two lines or arcs end now. A point some other statement names may have a side of
// a shape there: left to the solver.
function cornersGone(items) {
  const ends = new Map(), drawn = new Set(items.filter(item => item.t === 'point').map(item => item.name));
  for (const item of items) if (item.t === 'line' || item.t === 'axis' || item.t === 'arc') for (const name of [item.a, item.b]) ends.set(name, (ends.get(name) || 0) + 1);
  return items.filter(item => {
    const words = item.t === 'raw' ? item.text.trim().split(/\s+/) : [], at = item.t === 'fillet' ? item.p : words[0] === 'chamfer' ? words[2] : null;
    return at && drawn.has(at) && (ends.get(at) || 0) < 2 && !items.some(other => other !== item && other.t === 'raw' && other.text.trim().split(/\s+/).slice(2).includes(at));
  });
}

// An `offset NAME [-]#i E1 ...` statement (kept as a raw item) whose distance is entry i of the dimensions list: { index, minus, scale ('' or '*k'),
// name, edges } or null (a distance typed in the statement itself, or another kind of statement). The solver's `offset` reads #i like any size.
export function offsetRef(item) {
  if (item?.t !== 'raw') return null;
  const words = item.text.trim().split(/\s+/), match = words[0] === 'offset' && words.length >= 4 ? /^(-?)#(\d+)(\*[\d.]+)?$/.exec(words[2]) : null;
  return match ? { index: Number(match[2]), minus: match[1] === '-', scale: match[3] || '', name: words[1], edges: words.slice(3).filter(word => !['symmetric', 'both', 'count', 'free', 'capline', 'caparc'].includes(word) && !/^-?[#\d]/.test(word)) } : null;
}
// A `chamfer NAME ... #i [#j | angle A]` statement whose distances are entries of the dimensions list: { name, indexes (the #i entries in order) } or null.
export function chamferRef(item) {
  if (item?.t !== 'raw') return null;
  const words = item.text.trim().split(/\s+/);
  if (words[0] !== 'chamfer' || words.length < 4) return null;
  const indexes = words.slice(3).filter(word => /^#\d+$/.test(word)).map(word => Number(word.slice(1)));
  const at = words.indexOf('angle'), angle = at > 0 && at + 1 < words.length && /^-?[\d.]+$/.test(words[at + 1]) ? Number(words[at + 1]) : null;     // distance and angle: the angle is a number in the statement
  return indexes.length ? { name: words[1], indexes, angle } : null;
}
export const offsetsOf = model => model.items.map((item, index) => ({ item, index, ref: offsetRef(item) })).filter(row => row.ref).map(row => ({ ...row.ref, item: row.item, itemIndex: row.index }));

// Dimensions nothing refers to are dropped, and the #i references close up.
export function pruneDimensions(model) {
  if (model.editing) {      // a block is open: the sketch round it reads the same lists (SK-114)
    const many = model.items.length, all = pruneDimensions({ ...model, editing: null, items: [...model.items, ...model.editing.outer] });
    return { ...all, items: all.items.slice(0, many), editing: { ...model.editing, outer: all.items.slice(many) } };
  }
  const place = new Map(), used = [];     // old index -> new index; a value several statements share stays one entry
  const items = model.items.map(item => {
    const offset = offsetRef(item);      // `offset NAME -#i E...`: the distance is a dimension entry too
    if (offset) {
      if (!place.has(offset.index)) { place.set(offset.index, used.length); used.push(offset.index); }
      const words = item.text.trim().split(/\s+/);
      words[2] = `${offset.minus ? '-' : ''}#${place.get(offset.index)}${offset.scale}`;
      return { ...item, text: words.join(' ') };
    }
    const renumber = (all, before, digits) => { const old = Number(digits); if (!place.has(old)) { place.set(old, used.length); used.push(old); } return `${before}#${place.get(old)}`; };
    // any other statement kept as typed: a chamfer's distances, `rectangle R O #0 #1`, a pattern's step ... (a rectangle's were dropped: its sizes were then another dimension's)
    if (item.t === 'raw') return /#\d/.test(item.text) ? { ...item, text: item.text.replace(/"[^"]*"|(\s-?)#(\d+)/g, (all, before, digits) => (digits === undefined ? all : renumber(all, before, digits))) } : item;
    if (item.t === 'spline' && item.handles) return { ...item, handles: item.handles.map(([p, turn, ...pull]) => [p, turn, ...pull.map(text => String(text).replace(/^()#(\d+)/, renumber))]) };      // DM-020
    if ((item.t !== 'dim' && item.t !== 'fillet') || !/^-?#\d/.test(String(item.value))) return item;
    return { ...item, value: String(item.value).replace(/^(-?)#(\d+)/, renumber) };      // `#0*0.5` too: half the width, in a rectangle written out
  });
  return pruneAngles({ ...model, items, dims: [...used, ...stillRead(model, model.dims, used)].map(index => model.dims[index]) });
}

// The named sizes no statement uses that another size, or another step of the model (model.keepSizes), still reads: they stay.
function stillRead(model, list, used) {
  const left = list.map((text, index) => index).filter(index => !used.includes(index) && sizeName(list[index]));
  if (!left.length) return [];
  const read = new Set([...(model.keepSizes || []), ...usedInWords(model.items.map(item => (item.t === 'raw' ? item.text : '')))]);
  for (const rows of [model.dims || [], model.angles || [], model.counts || []]) for (const [index, text] of rows.entries()) {
    if (rows === list && left.includes(index)) continue;
    for (const word of sizeBody(text).match(/[A-Za-z_]\w*/g) || []) read.add(word);
  }
  const keep = [];
  for (let more = true; more;) {
    more = false;
    for (const index of left) if (!keep.includes(index) && read.has(sizeName(list[index]))) { keep.push(index); more = true; for (const word of sizeBody(list[index]).match(/[A-Za-z_]\w*/g) || []) read.add(word); }
  }
  return keep;
}

// The same tidying for the angles list (entries an angle statement refers to as @i).
function pruneAngles(model) {
  const place = new Map(), used = [];
  const renumber = (all, before, digits) => { const old = Number(digits); if (!place.has(old)) { place.set(old, used.length); used.push(old); } return `${before}@${place.get(old)}`; };
  const items = model.items.map(item => {
    if (item.t === 'raw') return /@\d/.test(item.text) ? { ...item, text: item.text.replace(/"[^"]*"|(\s-?)@(\d+)/g, (all, before, digits) => (digits === undefined ? all : renumber(all, before, digits))) } : item;
    if (item.t === 'spline' && item.handles) return { ...item, handles: item.handles.map(([p, turn, ...pull]) => [p, String(turn).replace(/^()@(\d+)/, renumber), ...pull]) };
    if (item.t !== 'dim' || !ANGLE_DIMS.includes(item.kind) || !/^-?@\d/.test(String(item.value))) return item;
    return { ...item, value: String(item.value).replace(/^(-?)@(\d+)/, renumber) };
  });
  return { ...model, items, angles: [...used, ...stillRead(model, model.angles || [], used)].map(index => (model.angles || [])[index]) };
}

// Delete edges, points and rules by selection key ('p:name', 'e:name', 'r:index'); a deleted point takes its edges with it.
// A side of a shape kept as one statement: the shape is written out as plain lines and that side goes; all its sides, or a shape that is one edge
// (a fillet, a conic), take the statement with them.
export function removeSelected(model, keys) {
  ({ model, keys } = skipCopies(model, keys));      // a whole copy of a pattern is skipped, and the pattern stays one statement (SK-044)
  const picked = madeEdgesOf(model).filter(edge => keys.has(`e:${edge.name}`)), whole = new Set(), names = new Set(), ends = new Set();
  for (const shape of new Set(picked.map(edge => edge.made))) {
    const sides = madeEdgesOf(model).filter(edge => edge.made === shape), item = shapesOf(model).get(shape);
    if (item.t !== 'raw') continue;      // a fillet goes by its own name
    if (sides.length === 1 || isCopy(item) || !model.made.written[item.text] || sides.every(edge => edge.construction || keys.has(`e:${edge.name}`))) { whole.add(item); sides.forEach(edge => names.add(edge.name)); names.add(shape); }
  }
  if (picked.length) {
    if ([...keys].some(key => key.startsWith('r:')) && (whole.size || picked.length)) {      // the marks are known by their place in the list, which is about to change
      model = removeSelected(model, new Set([...keys].filter(key => key.startsWith('r:'))));
      keys = new Set([...keys].filter(key => !key.startsWith('r:')));
    }
    if (whole.size) {
      const points = new Set(Object.values(model.derived || {}).filter(point => names.has(point.raw)).map(point => point.name));
      const linked = new Set([...whole].map(item => item.linkedStatement).filter(Boolean));      // a derived sketch is two statements of one link
      for (const item of whole) if (!isPattern(item) && !isCopy(item)) wordsOfRaw(item).slice(2).forEach(word => ends.add(word));      // the corners or centres it was drawn from (a pattern's centre is another shape's)
      model = removeDependents({ ...model, items: model.items.filter(item => !linked.has(item.linkedStatement) && !(item.t === 'raw' && [...whole].some(row => row.text.trim().split(/\s+/)[1] === item.text.trim().split(/\s+/)[1] && !NAMES_ONLY.has(item.text.trim().split(/\s+/)[0])))) }, names, points);
    }
    model = writtenOut(model, picked.filter(edge => !names.has(edge.name)).map(edge => edge.name));
  }
  const deadPoints = new Set([...keys].filter(key => key.startsWith('p:')).map(key => key.slice(2)).filter(name => name !== ORIGIN));
  const deadEdges = new Set([...keys].filter(key => key.startsWith('e:')).map(key => key.slice(2)));
  const deadRules = new Set([...keys].filter(key => key.startsWith('r:')).map(key => Number(key.slice(2))));
  for (const item of model.items) {
    const ends = item.t === 'spline' ? item.points : (item.t === 'circle' || item.t === 'ellipse') ? [item.c] : item.t === 'arc' ? [item.c, item.a, item.b] : item.t === 'line' || item.t === 'axis' ? [item.a, item.b] : [];
    if (ends.some(name => deadPoints.has(name))) deadEdges.add(item.name);
  }
  const textGone = item => item.t === 'raw' && /^\s*text\s/.test(item.text) && deadEdges.has(item.text.trim().split(/\s+/)[1]);
  const items = model.items.filter((item, index) => !deadRules.has(index) && !(item.t === 'point' && deadPoints.has(item.name)) && !(item.name && deadEdges.has(item.name)) && !textGone(item));
  // The end, centre and control points of what is deleted go with it when no other curve is drawn on them, as in SolidWorks, and with them the sizes
  // and relations that held them: a size or relation alone kept a point, so a line with a length left both its ends behind (2026-12-24)
  for (const item of model.items) {
    if (textGone(item)) ends.add(item.text.trim().split(/\s+/)[2]);
    if (!item.name || !deadEdges.has(item.name)) continue;
    [...(item.t === 'spline' ? item.points : []), ...(['circle', 'ellipse', 'arc'].includes(item.t) ? [item.c] : []), ...(['line', 'axis', 'arc'].includes(item.t) ? [item.a, item.b] : [])].forEach(name => ends.add(name));
  }
  // a centre rectangle's own points: the one in the middle of a side goes with that side, the centre with the last side that held it
  if (deadEdges.size) for (const { centre, held } of centredGroups(model)) {
    const off = held.filter(name => model.items.some(item => item.t === 'midpoint' && item.a === name && deadEdges.has(item.b)));
    off.forEach(name => ends.add(name));
    if (off.length === held.length) ends.add(centre);
  }
  return dropLoosePoints(removeDependents({ ...model, items }, deadEdges, deadPoints), [...ends]);
}

// A dimension pick placed by a click at `world`: where its value goes (`at`, from the middle of what it measures: the two points' midpoint, the
// circle's or arc's centre) and, for two points or a line with no kind chosen yet, the kind the place says (placementKind: above or below them
// horizontal, beside them vertical, between them straight). null when its points are gone.
export function placedTarget(model, target, world) {
  if (target.kind === 'gap' || target.kind === 'between') { const base = dimBase(model, target); return base ? { ...target, at: [world[0] - base[0], world[1] - base[1]] } : null; }
  target = doubledAcross(model, target, world);
  if (target.edge) {
    const edge = edgesOf(model).find(row => row.name === target.edge), c = edge?.c && pointAt(model, edge.c);
    return c ? { ...target, at: [world[0] - c.u, world[1] - c.v] } : null;
  }
  const p = pointAt(model, target.a), q = pointAt(model, target.b);
  if (!p || !q) return null;
  const kind = target.kind || placementKind([p.u, p.v], [q.u, q.v], world);
  return { ...target, kind, at: [world[0] - (p.u + q.u) / 2, world[1] - (p.v + q.v) / 2] };
}
// Doubled dimensions across a centre line (SolidWorks: a point or line dimensioned to a centre line and placed beyond it measures the full
// width). The side of the centre line `world` is on, as -1 / 0 / 1.
// A line a width can be measured across: a centre line, or an ordinary line drawn as construction (DM-013).
export const isCentreLine = (model, row) => row?.t === 'axis' || (row?.t === 'line' && isConstruction(model, row.name));
export function axisSide(model, axis, world) {
  const edge = edgesOf(model).find(row => row.name === axis), a = edge && pointAt(model, edge.a), b = edge && pointAt(model, edge.b);
  if (!a || !b) return 0;
  const cross = (b.u - a.u) * (world[1] - a.v) - (b.v - a.v) * (world[0] - a.u), size = Math.hypot(b.u - a.u, b.v - a.v) || 1;
  return Math.abs(cross / size) < 1e-9 ? 0 : Math.sign(cross);
}
// A point's mirror image in a centre line: itself when it lies on the line, else the point a symmetric rule pairs it with across that line.
export function mirrorPartner(model, name, axis) {
  const p = pointAt(model, name);
  if (!p) return null;
  if (axisSide(model, axis, [p.u, p.v]) === 0) return name;
  const rule = model.items.find(item => item.t === 'symmetric' && item.line === axis && (item.a === name || item.b === name));
  return rule ? (rule.a === name ? rule.b : rule.a) : null;
}
// A line's mirror image in a centre line: the line joining its ends' mirror images (null when there is none, or it is the line itself).
export function partnerLine(model, line, axis) {
  const edge = edgesOf(model).find(row => row.name === line);
  if (!edge || edge.t !== 'line') return null;
  const ends = [mirrorPartner(model, edge.a, axis), mirrorPartner(model, edge.b, axis)];
  if (!ends[0] || !ends[1]) return null;
  const found = edgesOf(model).find(row => row.t === 'line' && row.name !== line && [row.a, row.b].sort().join() === [...ends].sort().join());
  return found ? found.name : null;
}
// A point-to-centre-line pick placed on the far side of the centre line measures the full width: to the point's mirror image when the drawing
// has one (a plain dx/dy/distance between the two), else marked `doubled` (the value typed is the whole width; the dimension holds half).
export function doubledAcross(model, target, world) {
  if (!target.toLine || !target.a) return target;
  const axis = edgesOf(model).find(row => row.name === target.toLine);
  if (!isCentreLine(model, axis)) return target;
  const p = pointAt(model, target.a), side = p && axisSide(model, axis.name, [p.u, p.v]);
  const { doubled, ...plain } = target;
  if (!side || axisSide(model, axis.name, world) !== -side) return plain;
  const partner = mirrorPartner(model, target.a, axis.name);
  // no mirror image (a revolved profile drawn on one side): still the full width, held as half of what is typed (the Doubled box, halfText)
  if (!partner || partner === target.a) return { ...plain, doubled: true };
  const { toLine, ...rest } = plain;
  return { ...rest, b: partner };
}
// Where a dimension's `at` is measured from, [u, v]: a circle's or arc's centre; for a point to a sloping line (gap) the middle between the point and
// its foot on the line; for two parallel lines (between) the middle between the second line's middle and its foot on the first; else the middle of
// the two points written. null when what it measures is gone.
export function dimBase(model, item) {
  if (item.edge) { const edge = edgesOf(model).find(row => row.name === item.edge), c = edge?.c && pointAt(model, edge.c); return c ? [c.u, c.v] : null; }
  if (item.kind === 'gap') { const found = pointLine(model, item.a, item.b), p = pointAt(model, item.a); return found && p ? [(p.u + found.foot[0]) / 2, (p.v + found.foot[1]) / 2] : null; }
  if (item.kind === 'between') { const found = lineGap(model, item.a, item.b); return found ? [(found.mid[0] + found.foot[0]) / 2, (found.mid[1] + found.foot[1]) / 2] : null; }
  const p = pointAt(model, item.a), q = pointAt(model, item.b);
  return p && q ? [(p.u + q.u) / 2, (p.v + q.v) / 2] : null;
}
// Where a dimension's value sits now, as `at` (see placedTarget), from where it is drawn on screen (`anchor`, px) and the view's toWorld.
export function atOfAnchor(model, item, anchor, toWorld) {
  const [u, v] = toWorld(anchor[0], anchor[1]), base = dimBase(model, item);
  return base ? [u - base[0], v - base[1]] : null;
}
// Where the placed values (at) stand on the plane, [[u, v], ...]: what Fit frames besides the shapes.
export function placedLabelSpots(model) {
  return dimsOf(model).flatMap(item => {
    if (!item.at || !PLACED_KINDS.includes(item.kind)) return [];
    const base = dimBase(model, item);
    return base ? [[base[0] + item.at[0], base[1] + item.at[1]]] : [];
  });
}
export const PLACED_KINDS = ['dx', 'dy', 'distance', 'radius', 'diameter', 'gap', 'between'];      // the dimensions whose value can be put anywhere (at)
export function addDimension(model, fields, text) {
  return { ...model, items: [...model.items, { t: 'dim', ...fields, value: `#${model.dims.length}` }], dims: [...model.dims, text] };
}
// Entry `index` held as the whole width across a centre line (DM-013); false when another statement reads it too, so it has to stay what it is.
export function setAcross(model, index) {
  const token = `#${index}`, uses = model.items.filter(item => new RegExp(`#${index}(?!\\d)`).test(writeItem(item)));
  return uses.length === 1 && uses[0].t === 'dim' && uses[0].value === token ? { ...model, items: model.items.map(item => (item === uses[0] ? { ...item, across: true } : item)) } : false;
}
export function setDimension(model, index, text) { return { ...model, dims: model.dims.map((row, i) => i === index ? keepSizeName(row, text) : row) }; }      // a size keeps its name

// ---------------------------------------------------------------- properties: what the properties panel reads and writes
// The rules that touch an edge or a point, as {index, label} (the index is the item's place in model.items, which is what a delete needs).
// relation: the icon each row is drawn with (audit SK-013: the same icons in Properties, the menus and on the drawing)
export function rulesOf(model, kind, name) {
  const rows = [];
  model.items.forEach((item, index) => {
    if (EDGE_RULES.includes(item.t) && kind === 'e' && item.refs.includes(name)) {
      const others = item.refs.filter(ref => ref !== name);
      rows.push({ index, relation: item.t, label: others.length ? `${item.t} to ${others.join(', ')}` : item.t === 'fixcurve' ? 'Fixed curve' : item.t });
    } else if (EDGE_RULES.includes(item.t) && kind === 'p' && item.refs.includes(name)) rows.push({ index, relation: item.t, label: item.t });
    else if (item.t === 'midpoint' || item.t === 'online') {
      if (kind === 'p' && item.a === name) rows.push({ index, relation: item.t, label: `${item.t === 'online' ? 'on' : 'midpoint of'} ${item.b}${item.c ? ` and ${item.c}` : ''}` });
      if (kind === 'p' && item.c && (item.b === name || item.c === name)) rows.push({ index, relation: item.t, label: `${item.a} halfway to ${item.b === name ? item.c : item.b}` });
      if (kind === 'e' && item.b === name) rows.push({ index, relation: item.t, label: `${item.t === 'online' ? 'holds' : 'middle at'} ${item.a}` });
    } else if (item.t === 'symmetric') {
      if (kind === 'p' && (item.a === name || item.b === name)) rows.push({ index, relation: 'symmetric', label: `mirror of ${item.a === name ? item.b : item.a} in ${item.line}` });
      if (kind === 'e' && item.line === name) rows.push({ index, relation: 'symmetric', label: `mirror line of ${item.a}, ${item.b}` });
    } else if (item.t === 'fillet') {
      if ((kind === 'e' && (item.a === name || item.b === name)) || (kind === 'p' && filletPoint(model, item) === name)) rows.push({ index, label: `fillet ${item.name}` });
    } else if (item.t === 'coincident' && kind === 'p' && (item.a === name || item.b === name)) rows.push({ index, relation: 'coincident', label: 'coincident' });
    else if (item.t === 'fix' && kind === 'p' && item.a === name) rows.push({ index, relation: 'fix', label: 'fixed' });
  });
  return rows;
}

export function removeRule(model, index) { return removeSelected(model, new Set([`r:${index}`])); }

// The dimension that fixes the length of a line, or the radius of a circle or arc, if there is one: its index in model.dims, else -1.
export function dimensionIndexOf(model, edge) {
  const item = model.items.find(row => row.t === 'dim' && !row.driven && (edge.t === 'line' || edge.t === 'axis'
    ? row.kind === 'distance' && ((row.a === edge.a && row.b === edge.b) || (row.a === edge.b && row.b === edge.a))
    : row.kind === 'radius' && row.edge === edge.name));
  return item && String(item.value).startsWith('#') ? Number(String(item.value).slice(1)) : -1;
}

// Give a line its length, or a circle or arc its radius: edit the dimension that is already there, or add one.
export function setSize(model, edge, text) {
  const index = dimensionIndexOf(model, edge);
  if (index >= 0) return setDimension(model, index, text);
  // a diameter dimension on the circle becomes a radius dimension of the new value
  const diameter = edge.t !== 'line' && edge.t !== 'axis' && model.items.find(row => row.t === 'dim' && !row.driven && row.kind === 'diameter' && row.edge === edge.name && String(row.value).startsWith('#'));
  if (diameter) return setDimension({ ...model, items: model.items.map(row => row === diameter ? { ...row, kind: 'radius' } : row) }, Number(String(diameter.value).slice(1)), text);
  return addDimension(model, edge.t === 'line' || edge.t === 'axis' ? { kind: 'distance', a: edge.a, b: edge.b } : { kind: 'radius', edge: edge.name }, text);
}

export function setFixed(model, name, fixed) {
  if (copyHeld(model, name) !== null) return holdCopy(model, name, fixed);      // a point of a block's copy: the copy is held as one piece (SK-114)
  return { ...model, items: model.items.map(item => item.t === 'point' && item.name === name ? { ...item, fixed } : item) };
}

// The way (du, dv) points, in degrees from 0 up to (not with) `full`. The least bit below the line is 0, not 360 (hand-built assembly GAP-024).
export function turnOf(du, dv, full = 360) {
  const turn = Math.round(Math.atan2(dv, du) * 180 / Math.PI * 1e6) / 1e6;
  return (turn % full + full) % full;
}

// Measured values for the panel, in metres and degrees.
export function measure(model, edge) {
  if (endsOf(edge).some(point => !pointAt(model, point))) return {};
  if (edge.t === 'line' || edge.t === 'axis') {
    const a = pointAt(model, edge.a), b = pointAt(model, edge.b), du = b.u - a.u, dv = b.v - a.v;
    return { length: Math.hypot(du, dv), angle: turnOf(du, dv, 180) };
  }
  if (edge.t === 'circle') { const c = pointAt(model, edge.c); return { radius: edge.r, centre: [c.u, c.v] }; }
  if (edge.t === 'arc') { const c = pointAt(model, edge.c), s = pointAt(model, edge.a); return { radius: Math.hypot(s.u - c.u, s.v - c.v), centre: [c.u, c.v] }; }
  if (edge.t === 'ellipse') { const c = pointAt(model, edge.c); return { major: edge.rx, minor: edge.ry, turn: edge.turn || 0, centre: [c.u, c.v] }; }
  return {};
}

// ---------------------------------------------------------------- ellipses
// The outline of an ellipse item (centre point c, half-axes rx along `turn` degrees and ry across it), as a closed polyline.
export function ellipsePoints(model, edge, count = 64) {
  const c = pointAt(model, edge.c);
  if (!c) return [];
  const turn = (edge.turn || 0) * Math.PI / 180, cos = Math.cos(turn), sin = Math.sin(turn);
  return Array.from({ length: count + 1 }, (_, i) => {
    const x = edge.rx * Math.cos(2 * Math.PI * i / count), y = edge.ry * Math.sin(2 * Math.PI * i / count);
    return [c.u + x * cos - y * sin, c.v + x * sin + y * cos];
  });
}
// The ellipse the Ellipse tool draws from its three clicks: the centre, the end of the first half-axis (its length and turn) and a point
// giving the other half-axis (its distance from the first axis). null when either half-axis has no length.
export function ellipseFrom(centre, major, minor) {
  const du = major[0] - centre[0], dv = major[1] - centre[1], rx = Math.hypot(du, dv);
  if (rx < 1e-6) return null;
  const ry = Math.abs(du * (minor[1] - centre[1]) - dv * (minor[0] - centre[0])) / rx;
  if (ry < 1e-6) return null;
  return { rx, ry, turn: Number((Math.atan2(dv, du) * 180 / Math.PI).toFixed(6)) };
}
// Drive an ellipse's half-axes: `dim major` and `dim minor` entries (the solver sets the ellipse's A and B from them). An empty text adds nothing.
export function addEllipseDims(model, name, majorText, minorText) {
  let m = model;
  if (majorText) m = addDimension(m, { kind: 'major', edge: name }, majorText);
  if (minorText) m = addDimension(m, { kind: 'minor', edge: name }, minorText);
  return m;
}
// Set an ellipse's half-axes (metres) or turn (degrees) from the properties panel.
export function setEllipse(model, name, fields) {
  return { ...model, items: model.items.map(item => item.t === 'ellipse' && item.name === name ? { ...item, ...fields } : item) };
}

// ---------------------------------------------------------------- angles (degrees, counter-clockwise, as the solver reads them)
const wrap = degrees => { let d = ((degrees % 360) + 360) % 360; if (d > 180) d -= 360; return d === -180 ? 180 : d; };
const directionOf = (model, edge) => { const a = pointAt(model, edge.a), b = pointAt(model, edge.b); return a && b ? [b.u - a.u, b.v - a.v] : [NaN, NaN]; };
// The angle of a line from the first axis, or from one line to another, in (-180, 180].
export function angleOf(model, edge, from = null) {
  const d = directionOf(model, edge), f = from ? directionOf(model, from) : [1, 0];
  return wrap((Math.atan2(d[1], d[0]) - Math.atan2(f[1], f[0])) * 180 / Math.PI);
}
// Which way of the line a changed angle is to (audit DM-006: 20 degrees changed to 120 turned the line to -60). A line at 20 and at 200 degrees is
// the same line, so the value alone does not say: it is the way the old value was measured (a new angle: the one shown, 0 up to 180 degrees).
// `back` says it is against the way the line runs, `ahead` that it is not; a word is written only where the drawing alone would be read as the other
// (wayDrawn, as sketch.py _angle_way), or where the value follows a parameter, which changes when nobody looks at the drawing.
function angleWay(model, edge, from, found, degrees, text) {
  const here = angleOf(model, edge, from), known = Number.isFinite(degrees);
  const old = found ? evalAngle(String(found.value).startsWith('@') ? model.angles?.[Number(String(found.value).slice(1))] : found.value) * 180 / Math.PI : ((here % 180) + 180) % 180;
  if (!Number.isFinite(here) || !Number.isFinite(old)) return found?.way || null;
  let wanted = found?.way || (Math.abs(wrap(here - old)) > 90 ? 'back' : 'ahead');
  if (!found && known && !(degrees >= 0 && degrees < 180)) wanted = Math.abs(wrap(here - degrees)) > 90 ? 'back' : 'ahead';      // not as it is shown (-120, 180): the nearer of the two
  if (found?.way || (wanted === 'back' && /\binputs\./.test(text))) return wanted;
  return known && wanted !== wayDrawn(edge, from, wrap(here - degrees)) ? wanted : null;
}
// The way the solver reads an angle without a word: `off` degrees from where the line runs to the value.
function wayDrawn(edge, from, off) {
  off = Math.abs(off);
  if (off <= 90) return 'ahead';
  const shared = from ? [edge.a, edge.b].filter(name => name === from.a || name === from.b) : [];
  if (shared.length === 1 && 180 - off > 2) return (from.a === shared[0]) === (edge.a === shared[0]) ? 'ahead' : 'back';
  return 180 - off <= 30 ? 'back' : 'ahead';
}
// Give a line an angle to the first axis (`from` null) or to another line: edit the angle dimension that is there, or add one. A plain number
// of degrees is written into the statement; `tilt = 30 deg`, `inputs.tilt` or `0.5 rad` goes into the sketch's angles list (so it can be a
// model parameter) and the statement refers to it as @i.
export function setAngle(model, edge, from, input) {
  const names = from ? [from.name, edge.name] : [edge.name];
  const found = model.items.find(item => item.t === 'dim' && !item.driven && item.kind === 'angle' && item.a === names[0] && (item.b || null) === (names[1] || null));
  input = namedAngle(model, found, input);
  const degrees = readDegrees(input);
  let angles = [...(model.angles || [])], value;
  if (Number.isFinite(degrees)) value = String(Number(degrees.toFixed(6)));
  else if (found && String(found.value).startsWith('@')) { value = found.value; angles[Number(value.slice(1))] = angleEntry(input); }
  else { value = `@${angles.length}`; angles = [...angles, angleEntry(input)]; }
  const way = angleWay(model, edge, from, found, evalAngle(input) * 180 / Math.PI, String(input));
  const { way: _, ...kept } = found || { t: 'dim', kind: 'angle', a: names[0], b: names[1] || null }, row = { ...kept, value, ...(way ? { way } : {}) };
  const next = { ...model, angles, items: found ? model.items.map(item => item === found ? row : item) : [...model.items, row] };
  return pruneAngles(next);
}

// An angle's text as MT wants it: a bare number added or subtracted is degrees (`90 - 30` -> `90 deg - 30 deg`), a leading `name =` is kept.
// What is typed for an angle that has a name (`turn := 30 deg`) is that size's new value; without one, as typed.
const namedAngle = (model, found, input) => (found && String(found.value).startsWith('@') ? keepSizeName(model.angles?.[Number(String(found.value).slice(1))], input) : input);
function angleEntry(input) {
  const size = sizeName(input), text = sizeBody(input).trim(), named = /^(#?[A-Za-z_]\w*\s*=(?!=)\s*)([\s\S]+)$/.exec(text);
  return (size ? `${size} := ` : '') + (named ? named[1] + addUnits(named[2].trim(), 'deg') : addUnits(text, 'deg'));
}
// The radians an angle expression stands for: `30`, `30 deg`, `0.5 rad`, `tilt = 30 deg`, `inputs.tilt` (a parameter's default). NaN when unreadable.
export function evalAngle(text, parameters = [], depth = 0) {
  let source = sizeBody(text).trim();
  const named = /^[A-Za-z_]\w*\s*=(?!=)\s*(.+)$/s.exec(source);
  if (named) source = named[1].trim();
  const reference = /^inputs\.(\w+)$/.exec(source);
  if (reference) { const row = parameters.find(item => !item.size && item.name === reference[1]); return row && depth < 4 ? evalAngle(row.default, parameters, depth + 1) : NaN; }
  const match = /^(-?\d*\.?\d+)\s*(deg|°|rad)?$/i.exec(source);
  if (!match) {      // arithmetic, as for lengths: `90 - 30`, `inputs.tilt / 2` (the hint worked them out and Enter refused them)
    if (!source || depth > 8) return NaN;
    try { const quantity = evaluateExpression(addUnits(source, 'deg'), sketchLookup(parameters, depth + 1)); return quantity.dimension === 'angle' ? quantity.value : NaN; } catch { return NaN; }
  }
  return /^rad$/i.test(match[2] || '') ? Number(match[1]) : Number(match[1]) * Math.PI / 180;
}

// How an angle reads on the canvas: the degrees, or the parameter's name with them.
// An angle dimension on something that is not a pair of lines: the angle at three points, or the sweep of an arc. `match` finds the one that is
// already there (it is edited), `fields` makes a new one. A plain number is degrees; anything else is an entry of the angles list.
export function setAngleDimension(model, match, fields, input) {
  const found = model.items.find(item => item.t === 'dim' && !item.driven && match(item));
  input = namedAngle(model, found, input);
  const degrees = readDegrees(input);
  let angles = [...(model.angles || [])], value;
  if (Number.isFinite(degrees)) value = String(Number(degrees.toFixed(6)));
  else if (found && String(found.value).startsWith('@')) { value = found.value; angles[Number(value.slice(1))] = angleEntry(input); }
  else { value = `@${angles.length}`; angles = [...angles, angleEntry(input)]; }
  const next = found
    ? { ...model, angles, items: model.items.map(item => item === found ? { ...item, value } : item) }
    : { ...model, angles, items: [...model.items, { t: 'dim', ...fields, value }] };
  return pruneAngles(next);
}
// Editing an angle dimension that is there (audit SK-011): the text its box starts from (degrees, or its entry of the angles list, which a circular
// pattern's steps share), and the new value written in place, so every angle sharing an entry follows.
export function angleEditText(model, item) {
  const value = String(item?.value ?? '');
  return value.startsWith('@') ? String(model.angles?.[Number(value.slice(1))] ?? '') : value;
}
export function editAngle(model, index, input) {
  const item = model.items[index], lines = item?.kind === 'angle' && !item.driven ? [item.a, item.b].map(name => name && edgesOf(model).find(edge => edge.name === name)) : [];
  if (lines[0] && (lines[1] || !item.b)) return setAngle(model, lines[1] || lines[0], lines[1] ? lines[0] : null, input);      // the line keeps its way (DM-006)
  return setAngleDimension(model, row => row === item, {}, input);
}
// A reference (driven) angle made driving: it holds the degrees it measured.
export function drivingAngle(model, index, degrees) {
  const row = model.items[index];
  if (!row || row.t !== 'dim' || !row.driven || !ANGLE_DIMS.includes(row.kind)) return model;
  const fields = Object.fromEntries(['kind', 'a', 'b', 'c', 'edge', 'at'].filter(key => row[key] !== undefined).map(key => [key, row[key]]));
  const without = { ...model, items: model.items.filter((_, number) => number !== index) };
  return setAngleDimension(without, () => false, fields, String(Number(degrees.toFixed(6))));
}
export const anglePointsDimension = (model, a, vertex, c, input) =>
  setAngleDimension(model, item => item.kind === 'anglepts' && item.b === vertex && item.a === a && item.c === c, { kind: 'anglepts', a, b: vertex, c }, input);
export const arcAngleDimension = (model, edge, input) => setAngleDimension(model, item => item.kind === 'arcangle' && item.edge === edge, { kind: 'arcangle', edge }, input);

// The angle at `vertex` from the ray to `a` round to the ray to `c`, counter-clockwise, 0 up to 360 degrees.
export function pointsAngle(model, a, vertex, c) {
  const p = pointAt(model, a), v = pointAt(model, vertex), q = pointAt(model, c);
  if (!p || !v || !q) return NaN;
  const [x1, y1, x2, y2] = [p.u - v.u, p.v - v.v, q.u - v.u, q.v - v.v];
  return ((Math.atan2(x1 * y2 - y1 * x2, x1 * x2 + y1 * y2) * 180 / Math.PI) + 360) % 360;
}
// A driven (reference) dimension: it measures, and holds nothing. The same one twice is one.
export function addDriven(model, fields) {
  const sides = row => writeItem({ ...row, t: 'dim', driven: true, at: null });      // the same points with another arc condition (SK-010) is another reference
  const same = item => item.t === 'dim' && item.driven && item.kind === fields.kind && ['a', 'b', 'c', 'edge'].every(key => (item[key] ?? null) === (fields[key] ?? null)) && sides(item) === sides(fields);
  return model.items.some(same) ? model : { ...model, items: [...model.items, { t: 'dim', ...fields, driven: true }] };
}
// How far a point is from the (infinite) line through a line's two ends, square to it, and where that meets the line: {distance, foot: [u, v]}.
export function pointLine(model, pointName, lineName) {
  const line = edgesOf(model).find(row => row.name === lineName && (row.t === 'line' || row.t === 'axis')), p = pointAt(model, pointName);
  const a = line && pointAt(model, line.a), b = line && pointAt(model, line.b);
  if (!a || !b || !p) return null;
  const [dx, dy] = [b.u - a.u, b.v - a.v], length = Math.hypot(dx, dy) || 1e-12, along = ((p.u - a.u) * dx + (p.v - a.v) * dy) / (length * length);
  const foot = [a.u + along * dx, a.v + along * dy];
  return { distance: Math.hypot(p.u - foot[0], p.v - foot[1]), foot };
}
// The distance from the middle of line M to the line through line L: what `dim between L M` measures (the gap, when the two are parallel).
export function lineGap(model, lineName, otherName) {
  const other = edgesOf(model).find(row => row.name === otherName && (row.t === 'line' || row.t === 'axis')), a = other && pointAt(model, other.a), b = other && pointAt(model, other.b);
  const line = edgesOf(model).find(row => row.name === lineName && (row.t === 'line' || row.t === 'axis')), c = line && pointAt(model, line.a), d = line && pointAt(model, line.b);
  if (!a || !b || !c || !d) return null;
  const [dx, dy] = [d.u - c.u, d.v - c.v], length = Math.hypot(dx, dy) || 1e-12, mid = [(a.u + b.u) / 2, (a.v + b.v) / 2];
  const along = ((mid[0] - c.u) * dx + (mid[1] - c.v) * dy) / (length * length), foot = [c.u + along * dx, c.v + along * dy];
  return { distance: Math.hypot(mid[0] - foot[0], mid[1] - foot[1]), mid, foot };
}
// An arc: its centre, radius, the angle it starts at and how far it sweeps (radians, counter-clockwise unless `cw`), and the middle of it.
export function arcGeometry(model, edge) {
  const row = typeof edge === 'string' ? edgesOf(model).find(item => item.name === edge && item.t === 'arc') : edge;
  const c = row && pointAt(model, row.c), s = row && pointAt(model, row.a), e = row && pointAt(model, row.b);
  if (!c || !s || !e) return null;
  const start = Math.atan2(s.v - c.v, s.u - c.u), end = Math.atan2(e.v - c.v, e.u - c.u), full = 2 * Math.PI;
  const sweep = row.cw ? ((start - end) % full + full) % full : ((end - start) % full + full) % full, signed = row.cw ? -sweep : sweep, r = Math.hypot(s.u - c.u, s.v - c.v);
  const mid = start + signed / 2;
  return { c: [c.u, c.v], r, start, sweep, length: r * sweep, mid: [c.u + r * Math.cos(mid), c.v + r * Math.sin(mid)], midAngle: mid };
}

// `display` ({ units, decimals }, documentSettings.js): the document's precision (audit SK-007); without it 2 decimals, as before.
export function angleLabel(model, item, parameters = [], display = { decimals: 2 }) {
  const text = String(item.value).startsWith('@') ? (model.angles || [])[Number(String(item.value).slice(1))] : item.value;
  const radians = evalAngle(text, parameters), shown = Number.isFinite(radians) ? angleShown(radians * 180 / Math.PI, display) : '?';
  const name = sizeName(text) || /^([A-Za-z_]\w*)\s*=(?!=)/.exec(String(text).trim())?.[1] || /^inputs\.(\w+)$/.exec(String(text).trim())?.[1];
  return name ? `${name} ${shown}` : shown;
}
// An angle is a plain number of degrees: "30", "30 deg" or "30°". NaN when it is anything else.
export function readDegrees(text) {
  const match = /^\s*(-?\d*\.?\d+)\s*(?:deg|°)?\s*$/i.exec(String(text));
  return match ? Number(match[1]) : NaN;
}

// ---------------------------------------------------------------- properties of several shapes together
// Across, up or straight-line distance between two points: edit the dimension that is there or add one. Across and up are written
// with the later point second, so the value stays positive, as the Dimension tool does.
export function pairDimension(model, a, b, kind, text) {
  const p = pointAt(model, a), q = pointAt(model, b);
  if (!p || !q) return model;
  let first = a, second = b;
  if ((kind === 'dx' && q.u < p.u) || (kind === 'dy' && q.v < p.v)) [first, second] = [b, a];
  const found = model.items.find(item => item.t === 'dim' && !item.driven && item.kind === kind && ((item.a === first && item.b === second) || (kind === 'distance' && item.a === second && item.b === first)));
  if (found && String(found.value).startsWith('#')) return setDimension(model, Number(String(found.value).slice(1)), text);
  return addDimension(model, { kind, a: first, b: second }, text);
}

// The same one-edge rule on each named line (horizontal, vertical).
export function ruleEach(model, kind, names) { return names.reduce((m, name) => addRule(m, kind, [name]), model); }

// Every named edge made equal to the first (a chain of pairs, so each rule stays a plain two-edge statement).
export function equalAll(model, names) { return names.slice(1).reduce((m, name) => addRule(m, 'equal', [names[0], name]), model); }

// ---------------------------------------------------------------- dimension expressions
// One reading for the box, its "= 15 mm" hint, the solver and the MT text (audit SK-001): the feature panel's rule (expressionHints.js addUnits)
// and the code view's arithmetic (mtValues.js evaluateExpression). A bare number alone, or added or subtracted at the top level, is millimetres;
// one that multiplies or divides is a plain factor. So `10 + 5` is 15 mm (it was 15 m), `10 mm + 5` is 15 mm and `inputs.h / 2` halves h.

// The quantity of a name in a sketch dimension: `inputs.x` (a document parameter) or a constant (pi); a bare parameter name is not read, as in MT.
function sketchLookup(parameters, depth) {
  const constants = lookupFor([]);
  return name => {
    const wanted = /^(?:inputs|parameters|configuration)\.(\w+)$/.exec(name)?.[1];      // a parameter's own default reads parameters.w
    const row = parameters.find(item => (wanted ? !item.size && item.name === wanted : item.size && item.name === name));      // a bare name: another size of this sketch
    if (!wanted && !row) return constants(name);
    if (!row || depth > 8) return null;
    if (row.type && row.type !== 'Length') { try { return evaluateExpression(String(row.default ?? ''), sketchLookup(parameters, depth + 1)); } catch { return null; } }
    const value = evalDimension(row.default, parameters, depth + 1);
    return Number.isFinite(value) ? { value, dimension: 'length' } : null;
  };
}

// The metres an expression stands for: `45 mm`, `0.1 m`, `inputs.height`, `inputs.height / 2 + 3`, `height = 120 mm`. NaN when it cannot be read
// or is not a length (`2 * 3`).
export function evalDimension(text, parameters = [], depth = 0) {
  let source = sizeBody(text).trim();
  const named = /^#?[A-Za-z_]\w*\s*=(?!=)\s*(.+)$/s.exec(source);
  if (named) source = named[1].trim();
  if (/^-?\d*\.?\d+$/.test(source)) return Number(source) * 0.001;
  if (!source) return NaN;
  try {
    const quantity = evaluateExpression(addUnits(source, 'mm'), sketchLookup(parameters, depth));
    return quantity.dimension === 'length' ? quantity.value : NaN;
  } catch { return NaN; }
}

// An entry of the sketch's counts list (%0 in a pattern: a count that follows an Integer parameter): a whole number, or NaN.
export function evalCount(text, parameters = [], depth = 0) {
  const source = sizeBody(text).trim().replace(/^[A-Za-z_]\w*\s*=(?!=)\s*/, '');
  if (/^\d+$/.test(source)) return Number(source);
  try {
    const quantity = evaluateExpression(source, sketchLookup(parameters, depth));
    return Number.isInteger(quantity.value) ? quantity.value : NaN;
  } catch { return NaN; }
}

// Expression text as MT wants it, by the same rule: `45` -> `45 mm`, `10 + 5` -> `10 mm + 5 mm`, `inputs.h / 2` unchanged; a leading `name =` is kept.
// `unit`: what a bare number is in. A value box passes the document's unit (audit X-002: it opens showing "4.95 in", so a typed 5 is 5 in).
export function dimensionText(text, unit = 'mm') {
  const size = sizeName(text), trimmed = sizeBody(text).trim(), bare = LENGTH_UNITS[unit] ? unit : 'mm';
  const named = /^(#?[A-Za-z_]\w*\s*=(?!=)\s*)(.+)$/s.exec(trimmed);
  return (size ? `${size} := ` : '') + (named ? named[1] + addUnits(named[2].trim(), bare) : addUnits(trimmed, bare));
}

// How a dimension reads on the canvas: `120 mm`, or the name of the parameter driving it. `display`: the document's units and decimals (format.js).
export function dimensionLabel(text, parameters = [], display) {
  const value = evalDimension(text, parameters);
  const shown = Number.isFinite(value) ? lengthShown(value, display) : '?';   // dual units and fractions on the label (PF-062)
  const named = sizeName(text) || /^#?([A-Za-z_]\w*)\s*=(?!=)/.exec(String(text).trim())?.[1] || /^inputs\.(\w+)$/.exec(String(text).trim())?.[1];
  return named ? `${named} = ${shown}` : shown;
}

// ---------------------------------------------------------------- reading a module's bindings
// A quote inside one is written \" in the file (the words of a sketch text): given back as MT reads it, so the solver and the next save get the words.
export function stringsIn(listText = '') { return [...String(listText).matchAll(/"((?:[^"\\]|\\.)*)"/g)].map(match => { if (!match[1].includes('\\')) return match[1]; try { return JSON.parse(match[0]); } catch { return match[1].replace(/\\(["\\])/g, '$1'); } }); }

export function listItems(listText = '') {
  const body = String(listText).trim().replace(/^\[/, '').replace(/\]$/, '');
  const out = []; let depth = 0, current = '';
  for (const char of body) {
    if (char === '(' || char === '[') depth += 1;
    if (char === ')' || char === ']') depth -= 1;
    if (char === ',' && depth === 0) { if (current.trim()) out.push(current.trim()); current = ''; } else current += char;
  }
  if (current.trim()) out.push(current.trim());
  return out;
}

// A ring of short segments that closes on itself and lies on one circle (a round hole's edge, faceted by the mesh) is one circle. Returns the circles
// [{ c: [u, v], r }] and the segments that are not part of one.
export function ringsToCircles(segments, tolerance = 2e-3) {
  const key = p => `${Math.round(p[0] * 1e7)},${Math.round(p[1] * 1e7)}`;
  const at = new Map();
  segments.forEach((segment, index) => segment.forEach(p => { if (!at.has(key(p))) at.set(key(p), []); at.get(key(p)).push(index); }));
  const seen = new Set(), circles = [], used = new Set();
  segments.forEach((_, start) => {
    if (seen.has(start)) return;
    const group = [], stack = [start];
    while (stack.length) {
      const index = stack.pop();
      if (seen.has(index)) continue;
      seen.add(index); group.push(index);
      segments[index].forEach(p => at.get(key(p)).forEach(other => { if (!seen.has(other)) stack.push(other); }));
    }
    const points = new Map();
    group.forEach(index => segments[index].forEach(p => points.set(key(p), p)));
    const closed = group.length >= 8 && points.size === group.length && [...points.keys()].every(k => at.get(k).filter(index => group.includes(index)).length === 2);
    if (!closed) return;
    const all = [...points.values()], c = [all.reduce((s, p) => s + p[0], 0) / all.length, all.reduce((s, p) => s + p[1], 0) / all.length];
    const radii = all.map(p => Math.hypot(p[0] - c[0], p[1] - c[1])), r = radii.reduce((s, x) => s + x, 0) / radii.length;
    if (r > 0 && radii.every(x => Math.abs(x - r) <= tolerance * r)) { circles.push({ c, r }); group.forEach(index => used.add(index)); }
  });
  return { circles, rest: segments.filter((_, index) => !used.has(index)) };
}

// What is seen through the plane, one list of segments per body, cleaned so the circles in it can be read back: the two rims of a cylinder lie on
// each other, and its fold and outline too, so each piece came two to four times, no ring was a ring, and a three-part stand came in as 5,059
// shapes, more than a sketch may hold (hand trial 2026-12-13).
export function cleanProjection(segments) {
  const key = p => `${Math.round(p[0] * 1e6)},${Math.round(p[1] * 1e6)}`, spot = new Map(), seen = new Set(), out = [];
  const settle = p => { const k = key(p); if (!spot.has(k)) spot.set(k, p); return [k, spot.get(k)]; };
  for (const [p, q] of segments) {
    const [a, from] = settle(p), [b, to] = settle(q), both = a < b ? `${a};${b}` : `${b};${a}`;
    if (a === b || seen.has(both)) continue;      // an edge seen end on, or one already there
    seen.add(both); out.push([from, to]);
  }
  return out;
}

// The most shapes Project brings in at once: past it the sketch could not be saved (it holds 4,096 statements) or worked in.
export const MOST_PROJECTED = 1000;

// The face's outline comes from the display mesh: an arc (a rounded corner, a slot's end) arrives as a run of short chords and a long
// straight edge can arrive in several pieces. The chords are chained in order and each run is read back as what it is: points on one
// circle become one arc, points on one line one line (sketch pass 7: a plate's four R8 corners came in as 52 tiny lines, 56 edges in all,
// where SolidWorks' Convert Entities gives four lines and four arcs).
// -> [{ t: 'line', a, b } | { t: 'arc', c, a, b, cw }] in the segments' u, v
export function chainsToCurves(segments) {
  const key = p => `${Math.round(p[0] * 1e7)},${Math.round(p[1] * 1e7)}`;
  const at = new Map(), point = new Map();
  segments.forEach((segment, index) => segment.forEach(p => { const k = key(p); point.set(k, p); if (!at.has(k)) at.set(k, []); at.get(k).push(index); }));
  const used = new Set(), chains = [];
  const walk = (startKey, first) => {      // from a point along unused segments, in order
    const keys = [startKey]; let index = first, here = startKey;
    while (index !== undefined && !used.has(index)) {
      used.add(index);
      const [p, q] = segments[index], next = key(p) === here ? key(q) : key(p);
      keys.push(next); here = next;
      index = (at.get(here) || []).find(other => !used.has(other) && at.get(here).length === 2);
    }
    return keys;
  };
  for (const [k, list] of at) if (list.length !== 2) for (const index of list) if (!used.has(index)) chains.push({ keys: walk(k, index), closed: false });
  segments.forEach((segment, index) => {      // what is left is closed loops: start each at its longest segment (a straight run, not mid-arc)
    if (used.has(index)) return;
    const loop = [], seen = new Set(); let i = index;
    for (;;) { // collect the loop's segments to find the longest
      seen.add(i); loop.push(i);
      const [p, q] = segments[i], nextIndex = [...(at.get(key(q)) || []), ...(at.get(key(p)) || [])].find(o => !seen.has(o) && !used.has(o));
      if (nextIndex === undefined) break; i = nextIndex;
    }
    const longest = loop.reduce((best, o) => (Math.hypot(...segments[o][1].map((x, d) => x - segments[o][0][d])) > Math.hypot(...segments[best][1].map((x, d) => x - segments[best][0][d])) ? o : best), loop[0]);
    chains.push({ keys: walk(key(segments[longest][0]), longest), closed: true });
  });
  const out = [];
  for (const chain of chains) {
    const P = chain.keys.map(k => point.get(k));
    if (P.length < 2) continue;
    const xs = P.map(p => p[0]), ys = P.map(p => p[1]), extent = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) || 1;
    const tol = extent * 2e-4;
    const offLine = (i, j) => { const [a, b] = [P[i], P[j]], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; for (let k = i + 1; k < j; k++) if (Math.abs((b[0] - a[0]) * (P[k][1] - a[1]) - (b[1] - a[1]) * (P[k][0] - a[0])) / L > tol) return true; return false; };
    const circleOf = (a, b, c) => {
      const d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1])); if (Math.abs(d) < 1e-18) return null;
      const s = q => q[0] * q[0] + q[1] * q[1], ux = (s(a) * (b[1] - c[1]) + s(b) * (c[1] - a[1]) + s(c) * (a[1] - b[1])) / d, uy = (s(a) * (c[0] - b[0]) + s(b) * (a[0] - c[0]) + s(c) * (b[0] - a[0])) / d;
      return { c: [ux, uy], r: Math.hypot(a[0] - ux, a[1] - uy) };
    };
    const bend = k => { const [a, b, c] = [P[k - 1], P[k], P[k + 1]]; return Math.abs(Math.atan2(turn(k), (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]))); };
    const turn = k => { const [a, b, c] = [P[k - 1], P[k], P[k + 1]]; return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]); };
    const onArc = (i, j) => {
      if (j - i < 3) return null;
      const fit = circleOf(P[i], P[Math.floor((i + j) / 2)], P[j]); if (!fit || fit.r > extent * 20) return null;
      for (let k = i; k <= j; k++) if (Math.abs(Math.hypot(P[k][0] - fit.c[0], P[k][1] - fit.c[1]) - fit.r) > tol) return null;
      const sign = Math.sign(turn(i + 1)); if (!sign) return null;
      for (let k = i + 1; k < j; k++) if (Math.sign(turn(k)) !== sign || bend(k) > 0.6) return null;      // a mesh arc turns a little at each chord; a square's corners lie on a circle too
      return { ...fit, cw: sign < 0 };
    };
    let i = 0;
    while (i < P.length - 1) {
      let line = i + 1; while (line + 1 < P.length && !offLine(i, line + 1)) line++;
      let arc = null, arcEnd = i;
      for (let j = i + 3; j < P.length; j++) { const fit = onArc(i, j); if (fit) { arc = fit; arcEnd = j; } else if (j > i + 4) break; }
      // the centre is fitted through mesh points stored in single precision: 41.999874 for 42 (pass 7). It is rounded to a step far
      // finer than any drawing needs (a hundred-thousandth of the outline's size), which gives back the round number
      const step = 10 ** Math.floor(Math.log10(extent * 1e-5)), round = x => Math.round(x / step) * step;
      if (arc && arcEnd > line) { out.push({ t: 'arc', c: arc.c.map(round), a: P[i], b: P[arcEnd], cw: arc.cw }); i = arcEnd; }
      else { out.push({ t: 'line', a: P[i], b: P[line] }); i = line; }
    }
  }
  return out;
}

// Converted geometry (SolidWorks' Convert Entities): straight segments taken from the model, in the plane's u, v, become lines between fixed points, so the
// new sketch can be dimensioned and constrained to them. Points at the same spot are shared, so a closed face outline is a closed profile. Rings that are
// really circles (a round hole) become circles.
// `bodies`: the segments come as one list per body, so the circles of one are not mixed with another's
export function addConverted(model, segments, reference = true, bodies = false) {
  let m = model;
  const at = [];
  const pointFor = (u, v) => {
    const found = at.find(row => Math.hypot(row.u - u, row.v - v) < 1e-7);
    if (found) return found.name;
    const [next, name] = addPoint(m, u, v);
    m = reference ? { ...next, items: next.items.map(item => (item.name === name ? { ...item, fixed: true } : item)) } : next;
    at.push({ u, v, name });
    return name;
  };
  const read = (bodies ? segments : [segments]).map(list => { const { circles: round, rest: other } = ringsToCircles(list); return { round, curves: chainsToCurves(other) }; }), made = [];
  const same = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 1e-6, distinct = (rows, equal) => rows.filter((row, index) => !rows.slice(0, index).some(other => equal(row, other)));
  const circles = distinct(read.flatMap(row => row.round), (x, y) => same(x.c, y.c) && Math.abs(x.r - y.r) < 1e-6);      // a shaft in its bore: one circle
  const curves = distinct(read.flatMap(row => row.curves), (x, y) => x.t === y.t && ((same(x.a, y.a) && same(x.b, y.b)) || (x.t === 'line' && same(x.a, y.b) && same(x.b, y.a))) && (x.t === 'line' || (same(x.c, y.c) && x.cw === y.cw)));
  const add = (t, fields) => { const [next, name] = addEdge(m, t, fields); m = next; made.push(name); };
  for (const curve of curves) {
    const a = pointFor(curve.a[0], curve.a[1]), b = pointFor(curve.b[0], curve.b[1]);
    if (a === b) continue;
    if (curve.t === 'arc') add('arc', { c: pointFor(curve.c[0], curve.c[1]), a, b, cw: curve.cw });
    else add('line', { a, b });
  }
  for (const { c, r } of circles) add('circle', { c: pointFor(c[0], c[1]), r: Number(r.toPrecision(5)) });      // the mesh's single precision: 9.00003 mm for 9
  if (reference) for (const name of made.slice(made.length - circles.length)) m = setCurveFixed(m, name, true);      // the size too: each circle kept a free radius
  // construction: the face's edges are references to dimension and constrain to, so a following Extrude uses only the user's own loops
  // (hand build item 14: as real shapes the face outline became a slab with the bosses as holes); untick Construction to use one
  return reference && made.length ? appended(m, { t: 'construction', refs: made }) : m;
}

// The copy machinery, for the transform and pattern tools of sketchTools.js (P3).
export { copyEdges, endsOf, shapeOfEdge };
export const appendItems = (model, items) => appended(model, ...items);

// Lines to spline (2026-11-24): a chain of connected lines and splines becomes one spline through their points, as a traced or imported outline
// (a STEP edge read as short segments) is truly one smooth curve. `tolerance` (metres): a through-point whose distance from the straight line
// between its kept neighbours is below it is dropped (Douglas-Peucker), so the spline keeps only the points that shape it; 0 keeps every point.
// Measured against the points, not the curve between them. Arcs, circles and branching chains are refused. -> { model, kept, dropped } | { error }
export function linesToSpline(model, names = [], tolerance = 0) {
  model = writtenOut(model, names);
  const edges = names.map(name => model.items.find(item => item.name === name && (item.t === 'line' || item.t === 'spline'))).filter(Boolean);
  if (edges.length < 1 || edges.length !== new Set(names).size) return { error: 'Select the lines and splines to join (only lines and splines: no arcs or circles).' };
  if (edges.length === 1 && edges[0].t === 'line') return { error: 'Select two or more connected lines, or a spline to simplify.' };
  const runs = edges.map(edge => (edge.t === 'line' ? [edge.a, edge.b] : [...edge.points]));
  const count = new Map();
  runs.forEach(run => [run[0], run.at(-1)].forEach(name => count.set(name, (count.get(name) || 0) + 1)));
  if ([...count.values()].some(n => n > 2)) return { error: 'The selection branches: select one chain, end to end.' };
  const ends = [...count].filter(([, n]) => n === 1).map(([name]) => name);
  if (ends.length !== 2) return { error: edges.length > 1 && !ends.length ? 'The selection closes a loop: leave one line out, so the spline has two ends.' : 'The selection is not one connected chain.' };
  const left = [...runs], chain = [ends[0]];
  while (left.length) {
    const tail = chain.at(-1), index = left.findIndex(run => run[0] === tail || run.at(-1) === tail);
    if (index < 0) return { error: 'The selection is not one connected chain.' };
    const run = left.splice(index, 1)[0], forward = run[0] === tail ? run : [...run].reverse();
    chain.push(...forward.slice(1));
  }
  const at = name => pointAt(model, name);
  if (chain.some(name => !at(name))) return { error: 'A point of the chain is missing.' };
  const keep = new Set([0, chain.length - 1]);
  const simplify = (first, last) => {
    if (last - first < 2) return;
    const a = at(chain[first]), b = at(chain[last]), dx = b.u - a.u, dy = b.v - a.v, length = Math.hypot(dx, dy) || 1;
    let far = -1, worst = 0;
    for (let i = first + 1; i < last; i++) { const p = at(chain[i]), d = Math.abs(dx * (p.v - a.v) - dy * (p.u - a.u)) / length; if (d > worst) { worst = d; far = i; } }
    if (far >= 0 && worst > tolerance) { keep.add(far); simplify(first, far); simplify(far, last); }
  };
  if (tolerance > 0) simplify(0, chain.length - 1); else chain.forEach((_, index) => keep.add(index));
  const points = chain.filter((_, index) => keep.has(index));
  if (points.length < 3) points.splice(1, 0, chain[Math.floor(chain.length / 2)]);   // a spline needs a point between its ends; a straight chain keeps its middle one
  const [added] = addEdge(model, 'spline', { points: [...new Set(points)] });
  const result = removeSelected(added, new Set(edges.map(edge => `e:${edge.name}`)));   // the old edges go; points nothing uses any more go with them
  return { model: result, kept: new Set(points).size, dropped: chain.length - new Set(points).size };
}
