// What a 3D sketch is held to in the model: which points are held, why a part cannot hold one, and the work planes, axes and points of the model that
// a sketch can be held to as well (gap audit SK-110).
//   { t: 'link', kind: 'plane' | 'datum', name, entry }    work plane I of planes, axis or line I of axes
//   { t: 'point', name, at, spot }                         point I of marks
import { linkable, solidBefore, solidOfMesh } from '../sketch/sketchLinkTool.js';
import { planeSquare } from '../constructionGeometry.js';

export const DATUM_LISTS = { plane: 'planes', datum: 'axes', spot: 'marks' };
const WHAT = { plane: 'Planes', datum: 'Axes', spot: 'Points' };
const bare = source => String(source || '').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');

// The part a click landed on, as the MT names it (`base.solid`), before anything this sketch makes: { solid } or { why: in a few words }.
export function partUnder(wireframe, source, sketch, snap) {
  const mesh = snap?.objectId && (wireframe?.meshes || []).find(row => row.id === snap.objectId), drawn = mesh && solidOfMesh(mesh, source);
  if (!drawn) return { why: 'that part has no output in this file' };
  const solid = solidBefore(source, drawn, sketch);
  return solid ? { solid } : { why: 'that part is made from this sketch' };
}
// What the model has for the list: [{ label, rows: [{ kind, output }] }], without what is made from this sketch. `wireframe`: the build, for the joint
// origins its parts carry: { kind: 'origin', output: 'base.solid mount' }.
export function datums3D(source, sketch, wireframe = null) {
  const usable = new Set(linkable(source.replace(/\bmodule\s+[\w.]+/g, 'module Geometry.Points.Any'), 'spot', sketch).map(text => text.split('.')[0]));      // each module that does not read the sketch
  const planes = [...bare(source).matchAll(/\bmodule\s+Geometry\.Planes\.\w+\s+(\w+)\s*;/g)].map(([, name]) => name).filter(name => usable.has(name)).map(name => `${name}.plane`);
  const origins = (wireframe?.meshes || []).flatMap(mesh => (mesh.ports || []).filter(port => port?.kind === 'joint' && port.name).map(port => {
    const { solid } = partUnder(wireframe, source, sketch, { objectId: mesh.id });
    return solid ? { kind: 'origin', output: `${solid} ${port.name}`, label: `${solid.split('.')[0]}: ${port.name}` } : null;
  }).filter(Boolean));
  return Object.entries({ plane: planes, datum: linkable(source, 'datum', sketch), spot: linkable(source, 'spot', sketch) })
    .filter(([, rows]) => rows.length).map(([kind, rows]) => ({ label: WHAT[kind], rows: rows.map(output => ({ kind, output })) }))
    .concat(origins.length ? [{ label: 'Joint origins', rows: origins }] : []);
}
// The work planes of the model as the view draws them to be clicked: [{ output, name, points }]. `built`: the planes of the build
// (sketchProfiles.builtPlanes). More than `most` would cover the view: they are chosen in the list.
export function planes3D(source, sketch, built, most = 12) {
  const usable = new Set((datums3D(source, sketch).find(group => group.rows[0].kind === 'plane')?.rows || []).map(row => row.output));
  const rows = (built || []).filter(row => usable.has(`${row.module}.plane`));
  return rows.length > most ? [] : rows.map(row => ({ output: `${row.module}.plane`, name: row.module, points: planeSquare(row) }));
}
// A joint origin of a part put in the sketch by its name: kind 'corner' (its point), 'edge' (its axis) or 'face' (the plane across it). [model, name].
// `point`: the sketch point that becomes it.
export function addOrigin3D(model, kind, solid, origin, fresh, point = null) {
  const references = [...(model.references || [])], picks = [...(model.picks || [])], text = `Face(${JSON.stringify(origin)})`;
  const place = (list, value) => { const at = list.indexOf(value); return at >= 0 ? at : list.push(value) - 1; };
  const link = { reference: place(references, solid), pick: place(picks, text), faces: [] }, same = row => row && row.reference === link.reference && row.pick === link.pick;
  const there = model.items.find(item => kind === 'corner' ? same(item.corner) : item.t === 'link' && item.kind === kind && same(item));
  if (there && !point) return [model, there.name];
  const next = { ...model, references, picks };
  if (point) return [{ ...next, items: model.items.map(item => item.name === point ? { t: 'point', name: point, at: item.at, corner: link } : item) }, point];
  const wish = `${origin.replace(/\W+/g, '_').replace(/^(?=\d)/, 'o')}${{ corner: '', edge: '_axis', face: '_plane' }[kind]}`;
  const name = model.items.some(item => item.name === wish) || ['O', 'X', 'Y', 'Z', 'XY', 'XZ', 'YZ', 'all'].includes(wish) ? fresh(model, `${wish}_`) : wish;
  return [{ ...next, items: [...model.items, kind === 'corner' ? { t: 'point', name, at: [0, 0, 0], corner: link } : { t: 'link', kind, name, ...link }] }, name];
}
// The joint origin a point of the sketch is: { solid, origin } or null.
export function originOf(model, name) {
  const corner = model.items.find(item => item.name === name)?.corner, origin = corner && /^Face\("([^"]*)"\)$/.exec(model.picks?.[corner.pick] || '')?.[1];
  return origin ? { solid: model.references?.[corner.reference], origin } : null;
}
// One of them put in the sketch, or the one that is there: [model, its name]. It takes the module's name when that is free.
export function addDatum3D(model, kind, output, fresh) {
  const list = DATUM_LISTS[kind], rows = [...(model[list] || [])], at = rows.indexOf(output), entry = at >= 0 ? at : rows.push(output) - 1;
  const there = at >= 0 && model.items.find(item => kind === 'spot' ? item.spot === entry : item.t === 'link' && item.kind === kind && item.entry === entry);
  if (there) return [model, there.name];
  const wish = output.split('.')[0], free = fresh(model, `${wish}_`), name = model.items.some(item => item.name === wish) || ['O', 'X', 'Y', 'Z', 'XY', 'XZ', 'YZ'].includes(wish) ? free : wish;
  return [{ ...model, [list]: rows, items: [...model.items, kind === 'spot' ? { t: 'point', name, at: [0, 0, 0], spot: entry } : { t: 'link', kind, name, entry }] }, name];
}

// What each point is held to in the model: name -> 'base.solid', 'roof.plane'. A point made one with a held point is held as well.
export function heldTo3D(model) {
  const held = new Map(), links = new Map(model.items.filter(item => item.t === 'link').map(item => [item.name, item.entry !== undefined ? model[DATUM_LISTS[item.kind]]?.[item.entry] : model.references?.[item.reference]]));
  for (const item of model.items) {
    if (item.corner) held.set(item.name, model.references?.[item.corner.reference] || 'the part');
    else if (item.spot !== undefined) held.set(item.name, model.marks?.[item.spot] || 'the model');
    else if (item.t === 'rule' && ['online', 'midpoint'].includes(item.word) && links.has(item.refs[1])) held.set(item.refs[0], links.get(item.refs[1]) || 'the part');
  }
  for (let step = 0; step < 3; step++) for (const { t, word, refs } of model.items) if (t === 'rule' && word === 'coincident') {
    const [a, b] = refs;
    if (held.has(a) !== held.has(b)) held.set(held.has(a) ? b : a, held.get(a) || held.get(b));
  }
  return held;
}
