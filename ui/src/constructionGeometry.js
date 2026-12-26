// Construction geometry drawn while you design (2026-11-24): sketches, profiles, curves, lines, planes and points that no feature uses yet,
// as CATIA and SolidWorks show a sketch until a feature absorbs it. Only declared model outputs used to be drawn, so two rounded rectangles
// drew nothing. Making each one an `output` would have changed the model's interface (its outputs) for every caller, so nothing is
// written to the code: the evaluator's trace already holds every module's result, and this reads it.
//
// What shows is kept in the file's descriptor, beside the named views (studio_document.py): `hide_construction [kinds]` hides whole kinds
// (the view toolbar's construction button), `hidden [modules]` hides single features, `shown [modules]` shows one even after a feature used
// it (the Browser's eye). A model that has chosen nothing hides all of it and shows only the origin (2026-11-25): a model opens as its
// bodies, and what you want to see of its sketches and lines you switch on. A used feature is not drawn by default either: the body made
// from it stands for it.

import { isDatum } from './previewOutputs.js';

export const CONSTRUCTION_KINDS = [
  ['sketches', 'Sketches'], ['profiles', 'Profiles'], ['curves', 'Curves'], ['lines', 'Lines and axes'], ['planes', 'Planes'], ['points', 'Points'],
];
export const KIND_IDS = CONSTRUCTION_KINDS.map(([id]) => id);
const PLANE_HALF = 0.03;   // a plane is drawn as a square 60 mm across, in metres like everything here

const xyz = value => (Array.isArray(value) && value.length === 3 && value.every(Number.isFinite) ? value
  : Array.isArray(value?.coordinates) ? xyz(value.coordinates) : null);

// The drawable pieces of one result: {curves: [[xyz, ...]], points: [xyz], planes: [{origin, normal}], kinds: Set}. Solids and surfaces
// are left out: they are drawn already as bodies, or not at all.
function pieces(value, into, depth = 0) {
  if (value == null || depth > 4) return into;
  if (Array.isArray(value)) { value.forEach(item => pieces(item, into, depth + 1)); return into; }
  if (typeof value !== 'object') return into;
  if (Number.isFinite(value.volume) || Number.isFinite(value.area) && !Array.isArray(value.points)) return into;   // a solid or a surface
  if (Array.isArray(value.samples) && value.samples.length) {   // a profile: its loops sampled along arcs and splines
    for (const loop of value.samples) {
      const line = (loop || []).map(xyz).filter(Boolean);
      if (line.length > 1) into.curves.push(value.closed !== false && line.length > 2 ? [...line, line[0]] : line);
    }
    into.kinds.add('profiles');
    return into;
  }
  if (Array.isArray(value.points) && value.points.length > 1) {
    const line = value.points.map(xyz).filter(Boolean);
    if (line.length > 1) { into.curves.push(value.closed && line.length > 2 ? [...line, line[0]] : line); into.kinds.add(value.closed ? 'profiles' : 'curves'); }
    return into;
  }
  if (value.startPoint && value.endPoint) {
    const from = xyz(value.startPoint), to = xyz(value.endPoint);
    if (from && to) { into.curves.push([from, to]); into.kinds.add('lines'); }
    return into;
  }
  if (value.picture?.source) { into.pictures.push(value.picture); into.kinds.add('pictures'); return into; }   // a picture standing in the view (Geometry.Decals.PicturePlane)
  if (xyz(value.origin) && xyz(value.normal)) { into.planes.push({ origin: xyz(value.origin), normal: xyz(value.normal) }); into.kinds.add('planes'); return into; }
  if (xyz(value.coordinates)) { into.points.push(xyz(value.coordinates)); into.kinds.add('points'); return into; }
  return into;
}

const isSketch = cls => /\.Sketch(?:3D)?$/.test(String(cls || ''));

// Whether a module's results hold a solid or a surface: a volume, or an area without a point list
const makesBody = outputs => Object.values(outputs || {}).some(function body(value) {
  if (Array.isArray(value)) return value.some(body);
  return Boolean(value && typeof value === 'object' && (Number.isFinite(value.volume) || Number.isFinite(value.area) && !Array.isArray(value.points)));
});

// What a sketch draws: its profile (or its path when it is open) and its loose curves; not its plane, axis or included edges.
const sketchOutputs = outputs => {
  const profile = outputs?.profile, path = outputs?.path;
  const main = Array.isArray(profile?.samples) && profile.samples.length || Array.isArray(profile?.points) && profile.points.length > 1 ? profile : path;
  return [main, outputs?.paths].filter(Boolean);
};

// Every top-level module of the open model that has something to draw: {module, cls, kind, used, curves, points, planes}.
// `modules`: moduleTools.modules (name, class, bindings, suppressed); `exposed`: names drawn already as model outputs.
// `datums`: names the server draws already as an unused plane or sketch (previewOutputs.datumModules); their row's eye hides that drawing.
// `fresh`: the text is edited and not saved yet, so its last step is one being worked on.
export function constructionItems(trace = [], modules = [], exposed = new Set(), datums = new Set(), { fresh = true } = {}) {
  const live = new Map(modules.filter(row => !row.suppressed && row.class).map(row => [row.name, row]));
  // Used: read by a feature that makes a solid or a surface (Extrude, Loft, Sweep): that body stands for it. A line drawn to a profile's
  // corner, or a sketch placed on a plane, does not absorb it, as in CATIA.
  const bodyMakers = new Set((trace || []).filter(entry => String(entry?.instance_path || '').split('.').length === 2 && makesBody(entry.outputs))
    .map(entry => String(entry.instance_path).split('.')[1]));
  const readers = name => { const used = new RegExp(`(^|[^\\w.])${name}\\.`); return modules.some(row => row.name !== name && bodyMakers.has(row.name) && Object.values(row.bindings || {}).some(text => used.test(String(text)))); };
  // A plane that nothing uses (an agent's offset plane left behind) is drawn until there is a body; then only while it is the step just made.
  // Its eye in the Browser, or Planes in the view toolbar, shows it again (2026-12-13).
  const last = [...live.keys()].at(-1), passed = name => bodyMakers.size > 0 && !(fresh && name === last);
  const items = [];
  for (const entry of trace || []) {
    const path = String(entry?.instance_path || '').split('.');
    if (path.length !== 2) continue;                       // make_output.<module>: the open model's own modules, not their insides
    const name = path[1], row = live.get(name);
    if (!row || exposed.has(name) && !datums.has(name)) continue;
    const sketch = isSketch(row.class);
    const found = pieces(sketch ? sketchOutputs(entry.outputs) : Object.values(entry.outputs || {}), { curves: [], points: [], planes: [], pictures: [], kinds: new Set() });
    if (found.pictures.length) { items.push({ module: name, cls: row.class, kind: 'pictures', used: false, curves: [], points: [], planes: [], pictures: found.pictures }); continue; }
    if (found.curves.length || found.planes.length) found.points = [];   // a profile's corner points are part of it, not points of their own
    if (!found.curves.length && !found.points.length && !found.planes.length) continue;
    const kind = sketch ? 'sketches' : /\.Profiles\./.test(row.class) ? 'profiles' : ['profiles', 'curves', 'lines', 'planes', 'points'].find(id => found.kinds.has(id));
    items.push({ module: name, cls: row.class, kind, used: readers(name), curves: found.curves, points: found.points, planes: found.planes, ...(datums.has(name) ? { datum: true, ...(kind === 'planes' && passed(name) ? { passed: true } : {}) } : {}) });
  }
  return items;
}

// Whether one item is drawn, from the file's display settings: shown wins, then hidden, then its kind, then whether a feature used it.
export function isShown(item, display = {}) {
  if ((display.shown || []).includes(item.module)) return true;
  if ((display.hidden || []).includes(item.module)) return false;
  if (item.datum && !item.passed && !display.explicit) return true;   // drawn until it is used or hidden, also in a model that chose nothing
  if ((display.hide_construction || []).includes(item.kind)) return false;
  return !item.used;
}

export const planeSquare = ({ origin, normal }) => {
  const length = Math.hypot(...normal) || 1, n = normal.map(value => value / length);
  const seed = Math.abs(n[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const unit = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); };
  const u = unit(cross(seed, n)), v = cross(n, u);
  const at = (a, b) => origin.map((value, index) => value + PLANE_HALF * (a * u[index] + b * v[index]));
  return [at(-1, -1), at(1, -1), at(1, 1), at(-1, 1), at(-1, -1)];
};

// The pictures to model over that are shown: [{id, module, ...record}]. Its eye in the Browser hides one; the construction kinds do not, since a picture is put there to be seen.
export const shownPictures = (items = [], display = {}) => items.filter(item => item.pictures && isShown(item, display))
  .flatMap(item => item.pictures.map((picture, index) => ({ ...picture, id: `picture:${item.module}:${index}`, module: item.module })));

// The wireframe with the shown construction geometry added as curves and points (ids `construction:<module>:<n>`), so the 3D view draws,
// picks and lights them as it does any curve. Declared plane and point outputs of a hidden kind are taken out too. `also`: features drawn
// whatever the settings say, while they are picked in the Browser.
export function withConstruction(wireframe, items = [], display = {}, also = []) {
  if (!wireframe) return wireframe;
  // the declared point outputs go with the Points kind only once the file has chosen what to show: a model that chose nothing keeps its own nodes
  const kindsOff = new Set(display.explicit ? display.hide_construction || [] : []);
  const curves = [], points = [], datumsOff = new Set();
  for (const item of items) {
    if (!isShown(item, display) && !also.includes(item.module)) { if (item.datum) datumsOff.add(item.module); continue; }
    if (item.datum) continue;   // the server's own drawing of it stays
    const label = item.module;
    item.curves.forEach((line, index) => curves.push({ id: `construction:${item.module}:${index}`, label, module: item.module, construction: item.kind, points: line }));
    item.planes.forEach((plane, index) => curves.push({ id: `construction:${item.module}:plane${index}`, label, module: item.module, construction: 'planes', points: planeSquare(plane) }));
    item.points.forEach((coordinates, index) => points.push({ id: `construction:${item.module}:point${index}`, label, module: item.module, construction: 'points', coordinates }));
  }
  const keptPoints = kindsOff.has('points') ? [] : wireframe.points || [];
  const keptCurves = datumsOff.size ? (wireframe.curves || []).filter(row => !(isDatum(row) && datumsOff.has(String(row.provenance.instance_path).split('.')[1]))) : wireframe.curves || [];
  if (!curves.length && !points.length && !datumsOff.size && keptPoints === (wireframe.points || [])) return wireframe;
  return { ...wireframe, curves: [...keptCurves, ...curves], points: [...keptPoints, ...points] };
}

// The lines of named modules, used or not (the Browser lights a picked profile even after a loft took it): [[xyz, ...]].
export function linesOf(items = [], names = []) {
  return items.filter(item => names.includes(item.module)).flatMap(item => [...item.curves, ...item.planes.map(planeSquare)]);
}

// The file's display settings as the window reads them (document.display from studio_document.py), with safe defaults.
export const displayOf = document => document?.display ? {
  hide_construction: (document.display.hide_construction || []).filter(kind => KIND_IDS.includes(kind)),
  hidden: document.display.hidden || [], shown: document.display.shown || [], explicit: Boolean(document.display.explicit),
  hidden_bodies: document.display.hidden_bodies || [],   // bodies hidden in 3D, kept in the file (ThreeWireframe seeds and saves them)
} : { hide_construction: [...KIND_IDS], hidden: [], shown: [], explicit: false, hidden_bodies: [] };   // nothing known yet: every kind hidden, as a model that chose nothing
