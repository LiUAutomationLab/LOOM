// Sizes, relations, rounded corners and places on a part in the 3D sketch (gap audit SK-108 to SK-111): the model's side of it, pure, so the node
// tests read it. The statements are the kernel's (mtstudio/kernel/sketch_grammar.py FORMS_3D), with the words of the 2D sketch.
//
// Items beside the points and edges of sketch3dModel.js:
//   { t: 'point', corner: { reference, pick, faces } }                    corner NAME I J faces ...: a point on a corner of a part
//   { t: 'link', kind: 'edge' | 'face', name, reference, pick, faces }    an edge or a face of a part that points are held to
//   { t: 'rule', word, refs }    { t: 'dim', kind, refs, value }    { t: 'fillet', name, refs, value }
//   { t: 'dim', kind, refs, driven, called, reads }    ref KIND ... name:CALLED: a size that is only measured; `reads` is what the solver measured
//   work planes, axes and points of the model: sketch3dDatums.js
// A model carries the lists beside the statements, as the MT has them: dims (#0), angles (@0), references and picks.
import { withPrefix } from '../expressionHints.js';
import { DATUM_LISTS, addOrigin3D, originOf } from './sketch3dDatums.js';
import { angleLabel, dimensionLabel, dimensionText, evalAngle, evalDimension } from '../sketch/sketchModel.js';

export const RULE_WORDS = ['fix', 'coincident', 'online', 'parallel', 'perpendicular', 'equal', 'midpoint', 'tangent', 'collinear', 'symmetric'];
export const DIM_KINDS = ['distance', 'dx', 'dy', 'dz', 'gap', 'radius', 'angle', 'corner', 'anglepts', 'arclength', 'pathlength'];
export const ANGLE_KINDS = ['angle', 'corner', 'anglepts'];
export const AXIS_NAMES = ['X', 'Y', 'Z'], PLANE_NAMES = ['XY', 'XZ', 'YZ'], DATUMS = ['O', ...AXIS_NAMES, ...PLANE_NAMES];
const EDGES = ['line', 'arc', 'spline'];

// ---------------------------------------------------------------- reading and writing
// One statement (its words) as an item, or null when it is not one of these.
export function readRule(t) {
  if (t[0] === 'dim') return DIM_KINDS.includes(t[1]) && t.length >= 4 ? { t: 'dim', kind: t[1], refs: t.slice(2, -1), value: t.at(-1) } : null;
  if (t[0] === 'ref') {
    const called = /^name:([A-Za-z]\w*)$/.exec(t.at(-1))?.[1], words = called ? t.slice(0, -1) : t;
    return DIM_KINDS.includes(t[1]) && words.length >= 3 && !words.some(word => word.includes(':')) ? { t: 'dim', kind: t[1], refs: words.slice(2), driven: true, ...(called ? { called } : {}) } : null;
  }
  if (t[0] === 'fillet') return t.length === 4 || t.length === 5 ? { t: 'fillet', name: t[1], refs: t.slice(2, -1), value: t.at(-1) } : null;
  if (RULE_WORDS.includes(t[0])) return t.length >= 2 ? { t: 'rule', word: t[0], refs: t.slice(1) } : null;
  if (DATUM_LISTS[t[0]]) {
    if (t.length !== 3 || !/^\d+$/.test(t[2])) return null;
    return t[0] === 'spot' ? { t: 'point', name: t[1], at: [0, 0, 0], spot: Number(t[2]) } : { t: 'link', kind: t[0], name: t[1], entry: Number(t[2]) };
  }
  if (!['corner', 'edge', 'face'].includes(t[0])) return null;
  const faces = t.indexOf('faces'), own = t.slice(2, faces < 0 ? t.length : faces), more = faces < 0 ? [] : t.slice(faces + 1);
  if (own.length !== 2 || ![...own, ...more].every(word => /^\d+$/.test(word))) return null;
  const link = { reference: Number(own[0]), pick: Number(own[1]), faces: more.map(Number) };
  return t[0] === 'corner' ? { t: 'point', name: t[1], at: [0, 0, 0], corner: link } : { t: 'link', kind: t[0], name: t[1], ...link };
}
export function writeRule(item) {
  if (item.driven) return ['ref', item.kind, ...item.refs, ...(item.called ? [`name:${item.called}`] : [])].join(' ');
  if (item.t === 'dim') return ['dim', item.kind, ...item.refs, item.value].join(' ');
  if (item.t === 'fillet') return ['fillet', item.name, ...item.refs, item.value].join(' ');
  if (item.t === 'rule') return [item.word, ...item.refs].join(' ');
  if (item.spot !== undefined) return `spot ${item.name} ${item.spot}`;
  if (item.entry !== undefined) return `${item.kind} ${item.name} ${item.entry}`;
  const link = item.corner || item;
  return [item.corner ? 'corner' : item.kind, item.name, link.reference, link.pick, ...(link.faces.length ? ['faces', ...link.faces] : [])].join(' ');
}
// A point that is a corner of a part or a point of the model: it is where that is.
export const placed = item => Boolean(item.corner) || item.spot !== undefined;
export const isRule = item => ['dim', 'fillet', 'rule'].includes(item.t);
// Whether the sketch needs the solver: a plain path is drawn as it is written.
export const ruled3D = model => model.items.some(item => isRule(item) || item.t === 'link' || placed(item) || item.fixed || item.words);
export const rulesOf = model => model.items.filter(isRule);
// The place a pick names, in metres, from its MT words, or null.
export function placeOfPick(text) {
  const found = /^\s*Pick\(\s*([^,]+),\s*([^,]+),\s*([^,)]+)/.exec(String(text || ''));
  const at = found ? found.slice(1, 4).map(word => evalDimension(/[a-z]/i.test(word) ? word : `${word} m`)) : [];
  return at.length === 3 && at.every(Number.isFinite) ? at : null;
}

// What to save: the statements and the lists. A link nothing uses is left out, and the numbers of the lists close up. `write`: writeItem3D.
export function compact3D(model, write) {
  const used = new Set(model.items.filter(isRule).flatMap(item => item.refs)), lists = { '#': [], '@': [], reference: [], pick: [], plane: [], datum: [], spot: [] };
  const number = (list, old) => { const at = lists[list].indexOf(old); return at >= 0 ? at : lists[list].push(old) - 1; };
  const renumber = word => word && String(word).replace(/([#@])(\d+)/g, (_, mark, old) => `${mark}${number(mark, Number(old))}`);
  const link = row => ({ reference: number('reference', row.reference), pick: number('pick', row.pick), faces: row.faces.map(old => number('pick', old)) });
  const entities = model.items.filter(item => item.t !== 'link' || used.has(item.name)).map(item => {
    if (item.t === 'raw') return renumber(item.text);
    if (item.spot !== undefined) return write({ ...item, spot: number('spot', item.spot) });
    if (item.entry !== undefined) return write({ ...item, entry: number(item.kind, item.entry) });
    if (item.t === 'link') return write({ ...item, ...link(item) });
    if (item.corner) return write({ ...item, corner: link(item.corner) });
    if (item.words) return write({ ...item, words: item.words.map(renumber) });
    return write(item.value !== undefined ? { ...item, value: renumber(item.value) } : item);
  });
  const take = (from, list) => lists[list].map(old => (from || [])[old] ?? '');
  return { entities, dimensions: take(model.dims, '#'), angles: take(model.angles, '@'), references: take(model.references, 'reference'), picks: take(model.picks, 'pick'),
    ...Object.fromEntries(Object.entries(DATUM_LISTS).map(([kind, list]) => [list, take(model[list], kind)])) };
}
// What is left when the names in `gone` are removed: no rule reads one of them, and no corner is rounded that is not a corner any more.
export function withoutRules(items, gone) {
  const kept = items.filter(item => !(isRule(item) && item.refs.some(ref => gone.has(ref)))), model = { items: kept };
  return kept.filter(item => item.t !== 'fillet' || item.refs[0] === 'all' || item.refs.length !== 1 || linesAt(model, item.refs[0]).length === 2);
}
export const removeRule3D = (model, item) => ({ ...model, items: model.items.filter(row => row !== item) });

// The numbers of the lists for the solver: { dimensions, angles, unread: the first text that cannot be read, or '' }.
export function values3D(model, parameters = []) {
  const dimensions = (model.dims || []).map(text => evalDimension(text, parameters)), angles = (model.angles || []).map(text => evalAngle(text, parameters));
  const at = dimensions.findIndex(value => !Number.isFinite(value)), turn = angles.findIndex(value => !Number.isFinite(value));
  return { dimensions, angles, unread: at >= 0 ? model.dims[at] : turn >= 0 ? model.angles[turn] : '' };
}

// ---------------------------------------------------------------- what a name is, and what fits a selection
const itemOf = (model, name) => model.items.find(item => item.name === name && item.t !== 'fillet') || null;
const datumWay = name => AXIS_NAMES.includes(name) ? AXIS_NAMES.map(axis => axis === name ? 1 : 0) : ['YZ', 'XZ', 'XY'].map(plane => plane === name ? 1 : 0);
const placeOf = (model, name) => { const item = itemOf(model, name); return item ? (item.t === 'point' ? item.at : null) : name === 'O' ? [0, 0, 0] : null; };
export function kindOf3D(model, name) {
  const item = itemOf(model, name);
  if (item) return item.t !== 'link' ? item.t : item.is || (['face', 'plane'].includes(item.kind) ? 'plane' : 'axis');
  return name === 'O' ? 'point' : AXIS_NAMES.includes(name) ? 'axis' : PLANE_NAMES.includes(name) ? 'plane' : null;
}
// Points that `coincident` makes one: a function from a name to the first name of its group.
export function joined3D(model) {
  const first = new Map(), top = name => { let at = name; while (first.has(at)) at = first.get(at); return at; };
  for (const item of model.items) if (item.t === 'rule' && item.word === 'coincident' && top(item.refs[0]) !== top(item.refs[1])) first.set(top(item.refs[1]), top(item.refs[0]));
  return top;
}
const endsOf = item => [item.refs[0], item.refs.at(-1)];
export function sharedEnd(model, a, b) {
  const one = itemOf(model, a), two = itemOf(model, b), top = joined3D(model);
  if (!EDGES.includes(one?.t) || !EDGES.includes(two?.t)) return null;
  return endsOf(one).find(name => endsOf(two).some(other => top(other) === top(name))) || null;
}
function linesAt(model, name) {
  const top = joined3D(model);
  return model.items.filter(item => EDGES.includes(item.t) && endsOf(item).some(end => top(end) === top(name)));
}
export const roundable = (model, name) => { const meet = linesAt(model, name); return meet.length === 2 && meet.every(item => item.t === 'line'); };
export const cornerOf = (model, name) => { const top = joined3D(model); return model.items.find(item => item.t === 'fillet' && item.refs.length === 1 && item.refs[0] !== 'all' && top(item.refs[0]) === top(name)) || null; };
export const everyCorner = model => model.items.find(item => item.t === 'fillet' && item.refs[0] === 'all') || null;

// What can be done with the selected names: sizes [{ label, kind, refs }] and relations [{ label, icon, word, refs }]. The labels are what the buttons say.
export function offers3D(model, selected = []) {
  const names = selected.filter(name => kindOf3D(model, name)), of = (...kinds) => names.filter(name => kinds.includes(kindOf3D(model, name))), n = names.length;
  const points = of('point'), lines = of('line'), arcs = of('arc'), splines = of('spline'), ways = of('axis', 'plane'), places = of('axis', 'plane', 'curve', 'surface');
  const sizes = [], relations = [], size = (label, kind, refs) => sizes.push({ label, kind, refs }), relation = (label, word, refs) => relations.push({ label, icon: word, word, refs });
  if (n === 0 && !everyCorner(model) && model.items.filter(item => item.t === 'point').filter(item => roundable(model, item.name)).length > 1) size('Round all corners', 'fillet', ['all']);
  const edges = of(...EDGES), all = n ? names : model.items.filter(item => EDGES.includes(item.t)).map(item => item.name);      // nothing selected: the whole path
  if (n === 1 && lines.length) {
    size('Length', 'distance', itemOf(model, lines[0]).refs);
    for (const axis of AXIS_NAMES) relation(`Along ${axis}`, 'parallel', [lines[0], axis]);
    const end = endsOf(itemOf(model, lines[0])).find(name => originOf(model, name)), from = end && originOf(model, end);      // it leaves the joint origin along its axis
    if (from && !model.items.some(item => item.t === 'rule' && item.word === 'parallel' && item.refs.includes(lines[0]) && item.refs.some(ref => ref === addOrigin3D(model, 'edge', from.solid, from.origin, (_, prefix) => `${prefix}?`)[1]))) relations.push({ label: `Along ${from.origin} axis`, icon: 'parallel', word: 'parallel', refs: [lines[0]], from });
  }
  if (n === 1 && arcs.length) { size('Radius', 'radius', arcs); size('Arc length', 'arclength', arcs); }
  if (n === 1 && splines.length) size('Length', 'pathlength', splines);
  if (n === 1 && points.length && points[0] !== 'O') {
    if (roundable(model, points[0]) && !cornerOf(model, points[0])) size('Corner radius', 'fillet', points);
    if (!placed(itemOf(model, points[0]))) relation('Fixed', 'fix', points);
  }
  if (n === 2 && points.length === 2) {
    size('Distance', 'distance', points);
    for (const axis of AXIS_NAMES) size(`Along ${axis}`, `d${axis.toLowerCase()}`, points);
    relation('Coincident', 'coincident', points);
  }
  if (n === 3 && points.length === 3) { size(`Angle at ${points[1]}`, 'anglepts', points); relation(`${points[0]} halfway`, 'midpoint', points); }
  if (n === 2 && points.length === 1) {
    const other = names.find(name => name !== points[0]), kind = kindOf3D(model, other);
    const apart = !(EDGES.includes(kind) && itemOf(model, other).refs.includes(points[0]));      // a point of the edge itself is on it
    if (apart && kind !== 'arc') size('Distance', 'gap', [points[0], other]);
    if (apart) relation(`On ${other}`, 'online', [points[0], other]);
    if (kind === 'line' || (itemOf(model, other)?.t === 'link' && itemOf(model, other).kind === 'edge' && !itemOf(model, other).endless)) if (apart) relation('Midpoint', 'midpoint', [points[0], other]);
  }
  if (n === 2 && lines.length && lines.length + ways.length === 2) {
    const pair = lines.length === 2 ? lines : [lines[0], ways[0]];
    size('Angle', lines.length === 2 && sharedEnd(model, ...lines) ? 'corner' : 'angle', pair);
    relation('Parallel', 'parallel', pair); relation('Perpendicular', 'perpendicular', pair);
    if (kindOf3D(model, pair[1]) !== 'plane') relation('Collinear', 'collinear', pair);
  }
  if (n >= 2 && (lines.length === n || arcs.length === n)) relation('Equal', 'equal', names);
  const alike = n === 3 && !(points.length === 3) && kindOf3D(model, names[0]), mirror = alike && (lines.length === 3 ? names[2] : names.find(name => of('axis', 'plane').includes(name)) || (lines.length === 1 ? lines[0] : null));
  const sides = mirror ? names.filter(name => name !== mirror) : [];      // two alike and what is between them: a plane, an axis or a line
  if (sides.length === 2 && ['point', ...EDGES].includes(kindOf3D(model, sides[0])) && kindOf3D(model, sides[0]) === kindOf3D(model, sides[1])) relation('Symmetric', 'symmetric', [...sides, mirror]);
  const rim = n === 2 && edges.length === 1 && names.find(name => ['axis', 'curve'].includes(kindOf3D(model, name)));
  if (rim && (kindOf3D(model, rim) === 'curve' || !lines.length)) relation('Tangent', 'tangent', [edges[0], rim]);
  const face = n === 2 && edges.length === 1 && names.find(name => ['plane', 'surface'].includes(kindOf3D(model, name)));      // a line touches a curved face; on a flat one it lies with both ends
  if (face && (kindOf3D(model, face) === 'surface' || !lines.length)) relation('Tangent', 'tangent', [edges[0], face]);
  if (n === 2 && !places.length && !points.length && lines.length < 2 && splines.length < 2 && sharedEnd(model, ...names)) relation('Tangent', 'tangent', names);
  if (all.length > 1 && (!n || edges.length === n)) size('Path length', 'pathlength', all);      // last: D takes the first
  return { sizes, relations: relations.filter(row => !hasRule(model, row)) };
}
const hasRule = (model, row) => model.items.some(item => item.t === 'rule' && item.word === row.word && item.refs.length === row.refs.length && row.refs.every(ref => item.refs.includes(ref)));

// ---------------------------------------------------------------- changing the model
export function addRelation3D(model, row, fresh) {
  const [next, axis] = row.from ? addOrigin3D(model, 'edge', row.from.solid, row.from.origin, fresh) : [model, null];      // the axis of a joint origin comes in with it
  return { ...next, items: [...next.items, { t: 'rule', word: row.word, refs: [...row.refs, ...(axis ? [axis] : [])] }] };
}
// A name for a driven size, which later steps read (route.sizes.gap): { called } (undefined: none) or { problem }.
export function sizeName(model, text, item = null) {
  const called = String(text || '').trim();
  if (!called) return {};
  if (!/^[A-Za-z]\w*$/.test(called)) return { problem: 'A name is a letter, then letters, digits or _.' };
  return model.items.some(row => row !== item && row.called === called) ? { problem: `Another size is called ${called}.` } : { called };
}

// What is typed for a size: { text } as it is kept, or { problem }. A plain number is millimetres or degrees.
export function sizeText(kind, typed, parameters = []) {
  const text = withPrefix(String(typed ?? '').trim(), parameters);
  if (ANGLE_KINDS.includes(kind)) {
    const kept = /^-?\d*\.?\d+\s*°?$/.test(text) ? `${text.replace(/\s*°$/, '')} deg` : text, value = evalAngle(kept, parameters);
    if (!Number.isFinite(value)) return { problem: 'An angle is like 65, 65 deg, tilt = 65 deg (makes a parameter) or inputs.tilt.' };
    return value < -1e-9 || value > Math.PI + 1e-9 ? { problem: 'This angle goes from 0 to 180 degrees.' } : { text: kept };
  }
  const kept = dimensionText(text), value = evalDimension(kept, parameters);
  if (!Number.isFinite(value)) return { problem: 'A size is like 45, 45 mm, reach = 45 mm (makes a parameter) or inputs.reach.' };
  return ['distance', 'radius', 'fillet', 'arclength', 'pathlength'].includes(kind) && !(value > 0) ? { problem: 'This size must be more than zero.' } : { text: kept };
}
const listOf = kind => ANGLE_KINDS.includes(kind) ? ['angles', '@'] : ['dims', '#'];
// A new size: { model } or { problem }. `row`: an offer; kind 'fillet' rounds a corner, refs ['all'] every corner. `fresh(model, prefix)`: a free name.
// `row.driven`: it is only measured, so nothing typed is read.
export function addSize3D(model, row, typed, parameters, fresh) {
  if (row.driven) {
    const { called, problem } = sizeName(model, row.called);
    return problem ? { problem } : { model: { ...model, items: [...model.items, { t: 'dim', kind: row.kind, refs: [...row.refs], driven: true, ...(called ? { called } : {}) }] } };
  }
  const read = sizeText(row.kind, typed, parameters);
  if (read.problem) return read;
  const [list, mark] = listOf(row.kind), values = [...(model[list] || []), read.text], value = `${mark}${values.length - 1}`;
  const item = row.kind === 'fillet' ? { t: 'fillet', name: fresh(model, 'f'), refs: [...row.refs], value } : { t: 'dim', kind: row.kind, refs: [...row.refs], value };
  return { model: { ...model, [list]: values, items: [...model.items, item] } };
}
// The value of a size changed. A value another statement reads as well, or one written in the statement itself, gets an entry of its own.
// `driven`: whether it is only measured from now on.
export function editSize3D(model, item, typed, parameters, driven = false, name = item.called) {
  const { called, problem } = driven ? sizeName(model, name, item) : {};
  if (problem) return { problem };
  if (driven) return { model: { ...model, items: model.items.map(row => row === item ? { t: 'dim', kind: item.kind, refs: item.refs, driven: true, ...(called ? { called } : {}) } : row) } };
  const kind = item.t === 'fillet' ? 'fillet' : item.kind, read = sizeText(kind, typed, parameters);
  if (read.problem) return read;
  const [list, mark] = listOf(kind), own = new RegExp(`^${mark}(\\d+)$`).exec(item.value || ''), values = [...(model[list] || [])];
  const shared = own && model.items.some(other => other !== item && new RegExp(`${item.value}(?!\\d)`).test([other.value, ...(other.words || []), other.t === 'raw' ? other.text : ''].join(' ')));
  const at = own && !shared ? Number(own[1]) : values.length;
  values[at] = read.text;
  return { model: { ...model, [list]: values, items: model.items.map(row => row === item ? { ...row, driven: undefined, called: undefined, reads: undefined, value: `${mark}${at}` } : row) } };
}
// A coordinate typed in the panel: a plain number is where the point is now; an expression or `name = value` is a size that holds it.
export function typeCoordinate(model, name, axis, typed, parameters = []) {
  const text = String(typed ?? '').trim(), plain = /^-?\d*\.?\d+\s*(mm)?$/.test(text) ? parseFloat(text) / 1000 : NaN;
  const point = itemOf(model, name), words = [...(point.words || [null, null, null])], at = [...point.at];
  let dims = model.dims || [];
  if (Number.isFinite(plain)) { words[axis] = null; at[axis] = plain; }
  else {
    const read = sizeText('dx', text, parameters);
    if (read.problem) return read;
    dims = [...dims, read.text]; words[axis] = `#${dims.length - 1}`; at[axis] = evalDimension(read.text, parameters);
  }
  return { model: { ...model, dims, items: model.items.map(item => item === point ? { ...item, at, words: words.some(Boolean) ? words : undefined } : item) } };
}
export function coordinateText(model, point, axis) {
  const own = /^#(\d+)$/.exec(point.words?.[axis] || '');
  return own ? String(model.dims?.[Number(own[1])] ?? '') : point.words?.[axis] || null;
}
export function textOfSize(model, item) {
  if (item.driven) return !Number.isFinite(item.reads) ? '' : ANGLE_KINDS.includes(item.kind) ? `${tidy(item.reads * 180 / Math.PI, 3)} deg` : `${tidy(item.reads * 1000, 3)} mm`;
  const own = /^([#@])(\d+)$/.exec(item.value);
  return own ? String((own[1] === '#' ? model.dims : model.angles)?.[Number(own[2])] ?? '') : item.value;
}
export function labelOfSize(model, item, parameters = []) {
  if (item.driven) return `${item.kind === 'radius' ? 'R ' : ''}(${textOfSize(model, item).replace(' deg', '°') || '?'})`;      // only measured: in brackets, as in the 2D sketch
  if (item.t === 'dim' && ANGLE_KINDS.includes(item.kind)) return angleLabel(model, item, parameters);
  return `${item.t === 'fillet' || item.kind === 'radius' ? 'R ' : ''}${dimensionLabel(textOfSize(model, item), parameters)}`;
}

// ---------------------------------------------------------------- places on a part
const tidy = (value, digits) => Number(Number(value).toFixed(digits));
const pickText = row => `Pick(${[...row.at.map(value => `${tidy(value * 1000, 5)} mm`), ...(row.way ? row.way.map(value => tidy(value, 6)) : []), ...(row.way && row.face ? [JSON.stringify(row.face)] : [])].join(', ')})`;
function withPicks(model, solid, answer) {
  const references = [...(model.references || [])], picks = [...(model.picks || [])], first = picks.length;
  if (!references.includes(solid)) references.push(solid);
  picks.push(...answer.picks.map(pickText));
  return { references, picks, link: { reference: references.indexOf(solid), pick: first, faces: answer.picks.slice(1).map((_, index) => first + 1 + index) } };
}
// An edge or a face of a part put in the sketch, or the one that is there: [model, its name]. `answer`: the server's { at, picks: [{ at, way, face }] }.
export function addLink3D(model, kind, solid, answer, fresh) {
  const flat = ({ at, way, face }) => way ? [face, ...way.map(value => tidy(value, 5)), tidy(at.reduce((sum, value, axis) => sum + value * way[axis], 0), 7)].join() : pickText({ at });
  const key = [kind, solid, ...(kind === 'edge' && answer.picks.length > 1 ? answer.picks.slice(1).map(flat).sort() : [kind === 'face' ? flat(answer.picks[0]) : pickText(answer.picks[0])])].join('|');
  const there = model.items.find(item => item.key === key);
  if (there) return [model, there.name];
  const { references, picks, link } = withPicks(model, solid, answer), name = fresh(model, { edge: 'e', face: 'g' }[kind]);
  return [{ ...model, references, picks, items: [...model.items, { t: 'link', kind, name, ...link, key }] }, name];
}
// A drawn point held to what it was clicked on. `snap`: 'vertex' (the point is that corner), 'midpoint', 'edge' or 'face'.
export function holdPoint3D(model, point, snap, solid, answer, fresh) {
  const item = model.items.find(row => row.t === 'point' && row.name === point);
  if (!item) return model;
  if (snap === 'vertex') {
    const { references, picks, link } = withPicks(model, solid, answer);
    return { ...model, references, picks, items: model.items.map(row => row === item ? { t: 'point', name: point, at: [...answer.at], corner: link } : row) };
  }
  const [next, name] = addLink3D(model, snap === 'face' ? 'face' : 'edge', solid, answer, fresh);
  const halfway = snap === 'midpoint' && answer.middle && size(minus(answer.middle, item.at)) < 1e-6, row = { word: halfway ? 'midpoint' : 'online', refs: [point, name] };
  return hasRule(next, row) ? next : addRelation3D(next, row);
}

// ---------------------------------------------------------------- the solver's answer
// The model with the solved places and what its links are (an edge straight or curved, a face flat or not); the same model when nothing changed.
export function withAnswer3D(model, answer) {
  let changed = false;
  const items = model.items.map(item => {
    const at = item.t === 'point' && answer.points?.[item.name], link = item.t === 'link' && answer.links?.[item.name];
    if (at && at.some((value, axis) => Math.abs(value - item.at[axis]) > 1e-12)) { changed = true; return { ...item, at: [...at] }; }
    if (link && JSON.stringify([link.is, link.origin, link.way]) !== JSON.stringify([item.is, item.origin, item.way])) { changed = true; return { ...item, is: link.is, origin: link.origin, way: link.way, run: link.run, ...(link.endless ? { endless: true } : {}) }; }
    const reads = item.driven && (answer.measured || []).find(row => row.text === writeRule(item))?.value;
    if (reads !== undefined && reads !== false && reads !== item.reads) { changed = true; return { ...item, reads }; }
    return item;
  });
  return changed ? { ...model, items } : model;
}
export function freedomText(model, answer) {
  if (answer && !answer.solved) return { text: 'No solution', tone: 'bad' };
  if (answer?.redundant?.length) return { text: 'Over defined', tone: 'bad' };
  const dof = answer ? answer.dof : model.items.filter(item => item.t === 'point').reduce((sum, item) => sum + (item.direction ? item.direction.length : 3), 0);
  if (!model.items.length) return { text: 'Empty', tone: 'empty' };
  return dof === 0 ? { text: 'Fully defined', tone: 'good' } : { text: `${dof} degree${dof === 1 ? '' : 's'} free`, tone: 'open' };
}

// ---------------------------------------------------------------- the marks in the 3D view
const add = (a, b, k = 1) => a.map((value, axis) => value + b[axis] * k), mid = (a, b) => a.map((value, axis) => (value + b[axis]) / 2);
const minus = (a, b) => add(a, b, -1), dot = (a, b) => a.reduce((sum, value, axis) => sum + value * b[axis], 0), size = a => Math.hypot(...a);
// Where a name is drawn: a point's place, the middle of an edge.
export function spotOf(model, name, runs = {}) {
  const item = itemOf(model, name), run = item?.t === 'link' ? item.run : runs[name];
  if (!item || item.t === 'point') return placeOf(model, name);
  if (run?.length) return run.length === 2 ? mid(run[0], run[1]) : run[Math.floor(run.length / 2)];
  const ends = item.refs ? endsOf(item).map(ref => placeOf(model, ref)) : [];
  return ends.length === 2 && ends.every(Boolean) ? mid(...ends) : item.origin || null;
}
// The nearest place to `at` on a line, an axis or a plane, or null when only the kernel knows it (a curved edge or face).
function footOn(model, name, at) {
  const item = itemOf(model, name), kind = kindOf3D(model, name);
  const ends = kind === 'line' ? item.refs.map(ref => placeOf(model, ref)) : null;
  if (ends && !ends.every(Boolean)) return null;
  const origin = ends ? ends[0] : item ? item.origin : [0, 0, 0], way = ends ? minus(ends[1], ends[0]) : item ? item.way : datumWay(name);
  if (!['line', 'axis', 'plane'].includes(kind) || !origin || !way || size(way) < 1e-12) return null;
  const along = dot(minus(at, origin), way) / dot(way, way);
  return kind === 'plane' ? add(at, way, -along) : add(origin, way, along);
}
// The directions an angle is between, or null: { ways, plane: one of them is a plane's normal }.
function raysOf(model, row) {
  const at = name => placeOf(model, name);
  if (row.kind === 'anglepts') { const [a, v, b] = row.refs.map(at); return a && v && b && size(minus(a, v)) > 1e-12 && size(minus(b, v)) > 1e-12 ? { ways: [minus(a, v), minus(b, v)] } : null; }
  if (!['angle', 'corner'].includes(row.kind)) return null;
  const top = joined3D(model), joint = row.kind === 'corner' ? sharedEnd(model, ...row.refs) : null;
  const ways = row.refs.map(name => {
    const item = itemOf(model, name), ends = item?.t === 'line' ? item.refs.map(at) : null;
    if (ends) return !ends.every(Boolean) ? null : joint && top(item.refs[1]) === top(joint) ? minus(ends[0], ends[1]) : minus(ends[1], ends[0]);
    return item ? item.way : datumWay(name);
  });
  return ways.every(way => way && size(way) > 1e-12) ? { ways, plane: row.refs.some(name => kindOf3D(model, name) === 'plane') } : null;
}
// The value a size has in the drawing now (metres, or radians for an angle), or NaN: what the box starts with.
export function measure3D(model, row, answer = null) {
  const at = row.refs.map(name => placeOf(model, name)), axis = 'xyz'.indexOf(row.kind[1]);
  if (row.kind === 'distance' && at.every(Boolean)) return size(minus(at[1], at[0]));
  if (/^d[xyz]$/.test(row.kind) && at.every(Boolean)) return at[1][axis] - at[0][axis];
  if (row.kind === 'gap' && at[0]) {
    const foot = footOn(model, row.refs[1], at[0]);
    if (!foot) return NaN;
    return kindOf3D(model, row.refs[1]) === 'plane' ? dot(minus(at[0], foot), itemOf(model, row.refs[1])?.way || datumWay(row.refs[1])) : size(minus(at[0], foot));
  }
  if (row.kind === 'radius') return answer ?? NaN;
  const rays = raysOf(model, row);
  if (!rays) return NaN;
  const angle = Math.acos(Math.max(-1, Math.min(1, dot(...rays.ways) / (size(rays.ways[0]) * size(rays.ways[1])))));
  return rays.plane ? Math.abs(Math.PI / 2 - angle) : angle;
}

// Every mark for the view, in model metres: { item, kind: 'size' | 'relation', text, icon, at, lines: [[p, q]], rays }. A size has thin lines to what
// it measures; an angle has the two directions at its corner (`rays`); a relation sits at what it holds. The view keeps marks at one place apart.
export function marks3D(model, parameters = [], runs = {}, corners = []) {
  const out = [], top = joined3D(model);
  for (const item of model.items) {
    if (item.t === 'rule') {
      const held = item.refs.filter(ref => itemOf(model, ref) && itemOf(model, ref).t !== 'link');
      for (const name of ['online', 'midpoint', 'coincident', 'fix'].includes(item.word) ? held.slice(0, 1) : item.word === 'symmetric' ? held.slice(0, 2) : held) {
        const at = spotOf(model, name, runs);
        if (at) out.push({ item, kind: 'relation', icon: item.word, at, lines: [] });
      }
      continue;
    }
    if (item.t !== 'dim' && item.t !== 'fillet') continue;
    const text = labelOfSize(model, item, parameters), faint = item.driven ? { driven: true } : {}, spots = item.refs.map(name => spotOf(model, name, runs)), put = (at, lines = [], more = {}) => at && out.push({ item, kind: 'size', text, at, lines, ...faint, ...more });
    if (item.t === 'fillet') {
      const arc = corners.find(corner => item.refs[0] === 'all' || top(corner.at) === top(item.refs[0]));
      put(arc?.run?.[Math.floor(arc.run.length / 2)] || (item.refs[0] !== 'all' && spots[0]), [], item.refs[0] === 'all' ? { text: `All ${text}` } : {});
    } else if (item.kind === 'pathlength') put(spots[Math.floor((spots.length - 1) / 2)], [], { text: `${item.refs.length > 1 ? 'Path ' : ''}${text}` });
    else if (item.kind === 'distance' && spots.every(Boolean)) put(mid(...spots), [spots]);
    else if (/^d[xyz]$/.test(item.kind) && spots.every(Boolean)) {
      const axis = 'xyz'.indexOf(item.kind[1]), turn = spots[0].map((value, k) => k === axis ? spots[1][k] : value);
      put(mid(spots[0], turn), [[spots[0], turn], [turn, spots[1]]], { text: `${item.kind[1].toUpperCase()} ${text}` });
    } else if (item.kind === 'gap' && spots[0]) {
      const foot = footOn(model, item.refs[1], spots[0]);
      put(foot ? mid(spots[0], foot) : spots[0], foot ? [[spots[0], foot]] : []);
    } else if (ANGLE_KINDS.includes(item.kind)) {
      const corner = item.kind === 'anglepts' ? spots[1] : item.kind === 'corner' ? placeOf(model, sharedEnd(model, ...item.refs)) : null, rays = raysOf(model, item);
      put(corner || spots.find(Boolean), [], corner && rays ? { rays: rays.ways.map(way => way.map(value => value / size(way))) } : {});
    } else put(spots[0]);
  }
  return out;
}

// A size or relation in words, for the panel's list.
const SAID = { fix: r => `${r[0]} fixed`, coincident: r => `${r[0]} and ${r[1]} coincident`, online: r => `${r[0]} on ${r[1]}`, parallel: r => AXIS_NAMES.includes(r[1]) ? `${r[0]} along ${r[1]}` : `${r[0]} parallel to ${r[1]}`,
  perpendicular: r => `${r[0]} perpendicular to ${r[1]}`, equal: r => `${r.join(', ')} equal`, midpoint: r => r.length === 3 ? `${r[0]} halfway between ${r[1]} and ${r[2]}` : `${r[0]} at the middle of ${r[1]}`, tangent: r => `${r[0]} tangent to ${r[1]}`, collinear: r => `${r[0]} in line with ${r[1]}`, symmetric: r => `${r[0]} and ${r[1]} symmetric about ${r[2]}` };
export function said3D(model, item, parameters = []) {
  if (item.t === 'rule') return SAID[item.word](item.refs);
  const value = labelOfSize(model, item, parameters);
  if (item.t === 'fillet') return `${item.refs[0] === 'all' ? 'All corners' : `Corner ${item.refs.join(', ')}`} ${value}`;
  return `${item.called ? `${item.called}: ` : ''}${item.refs.join(', ')} ${/^d[xyz]$/.test(item.kind) ? `along ${item.kind[1].toUpperCase()} ` : ANGLE_KINDS.includes(item.kind) ? 'angle ' : { arclength: 'arc length ', pathlength: item.refs.length > 1 ? 'path length ' : 'length ' }[item.kind] || ''}${value}`;
}
// The rule a conflict names (the solver answers with its statement), so it can be selected: the item, or null.
export const ruleSaying = (model, text) => rulesOf(model).find(item => writeRule(item) === String(text || '').trim()) || null;
