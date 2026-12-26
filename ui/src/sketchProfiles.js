// Sketches drawn in the 3D view outside the sketch editor (CM052): each Sketch module's solved edges on its plane, the closed profiles
// it makes shaded, and (when asked) its dimension values; each Sketch3D module's path. Pure functions; sketchOverlay.js draws what they
// return and useSketchOverlay (ViewerPanels.jsx) feeds it. What is shown is a view choice per file (Show/Hide, Hide Profile, Show Dimensions
// in the Browser's sketch menu), never written to the MT source.
import { numberedBindings } from './sketch/sketchSizes.js';
import { dressed } from './toleranceText.js';
import { planeAxes } from './sketch/sketchUnderlay.js';
import { dimensionLabel, isCentreLine, readSketch, pointAt, arcGeometry, stringsIn, listItems } from './sketch/sketchModel.js';
import { edgePolylines3D, readSketch3D } from './sketch3d/sketch3dModel.js';
import { marks3D, withAnswer3D } from './sketch3d/sketch3dRules.js';

export const SKETCH_CLASS = 'Geometry.Sketches.Sketch', SKETCH3D_CLASS = 'Geometry.Sketches.Sketch3D';
const ORIGIN_PLANES = { XY: [0, 0, 1], XZ: [0, -1, 0], YZ: [1, 0, 0] };

// Every built plane of the open model: the planes that are model outputs (wireframe.planes) and, from the build's trace, the plane of every
// other top-level module (a PlaneThroughPointNormal, an offset plane, a sketch's plane). Only outputs used to be read, so a sketch on a plane
// that was not an output could not be opened or drawn ("the sketch's plane is not built yet", 2026-11-24) though the model built.
// A sketch's plane with its origin on a picked point and its horizontal along a picked line (audit SK-004), as the kernel's sketch.framed makes it.
export function framedPlane(plane, origin = [], horizontal = [], offset = 0) {
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], size = Math.hypot(...plane.normal) || 1, n = plane.normal.map(c => c / size);
  const lift = Number(offset) || 0;      // the sketch's own offset along its normal (metres), as the kernel's framed()
  const made = { origin: (plane.origin || [0, 0, 0]).map((c, i) => c + lift * n[i]), normal: plane.normal, ...(plane.xDirection ? { xDirection: plane.xDirection } : {}) };
  const p = origin?.[0]?.coordinates, line = horizontal?.[0];
  if (p) { const off = dot(p.map((c, i) => c - made.origin[i]), n); made.origin = p.map((c, i) => c - off * n[i]); }
  if (line) {
    const a = line.startPoint.coordinates, way = line.endPoint.coordinates.map((c, i) => c - a[i]), out = dot(way, n), flat = way.map((c, i) => c - out * n[i]), length = Math.hypot(...flat);
    if (length > 1e-9) {
      const { u, v } = planeAxes({ normal: n }), right = dot(flat, u) / length, turn = right < -1e-6 || (Math.abs(right) <= 1e-6 && dot(flat, v) < 0) ? -1 : 1;
      made.xDirection = flat.map(c => turn * c / length);
    }
  }
  return made;
}
// The plane a sketch is drawn on: the one it names, or its own when it has an origin or a horizontal of its own (null until that is built).
export function sketchPlane(module, modules = [], planes = []) {
  const own = ['origin', 'horizontal', 'offset'].some(port => !/^(\[\s*\])?$/.test(String(module?.bindings?.[port] ?? '').trim()));
  return own ? resolvePlane(`${module.name}.plane`, [], planes) : resolvePlane(module?.bindings?.plane, modules, planes);
}
export function builtPlanes(wireframe) {
  const rows = [...(wireframe?.planes || [])], known = new Set(rows.map(row => row.module));
  const vector = value => Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);
  for (const entry of wireframe?.program_trace || []) {
    const path = String(entry?.instance_path || '').split('.');
    if (path.length !== 2 || known.has(path[1])) continue;
    const plane = Object.entries(entry.outputs || {}).map(([port, value]) => ({ port, value })).find(({ port, value }) => port === 'plane' && vector(value?.origin) && vector(value?.normal))
      || Object.entries(entry.outputs || {}).map(([port, value]) => ({ port, value })).find(({ value }) => vector(value?.origin) && vector(value?.normal));
    if (plane) { rows.push({ module: path[1], port: plane.port, origin: plane.value.origin, normal: plane.value.normal, ...(plane.value.xDirection ? { xDirection: plane.value.xDirection } : {}) }); known.add(path[1]); }
    else if (entry.operation === 'createSketch' && vector(entry.inputs?.plane?.normal)) { rows.push({ module: path[1], port: 'plane', ...framedPlane(entry.inputs.plane, entry.inputs.origin, entry.inputs.horizontal, entry.inputs.offset) }); known.add(path[1]); }      // a sketch that does not solve can still be opened on its plane
  }
  return rows;
}

// The plane a sketch's `plane` binding names: Origin.XY / XZ / YZ, an evaluated plane of the build (wireframe.planes), or the plane of the
// module it reads (another sketch's plane), followed a few steps. null when it cannot be told without building.
export function resolvePlane(text, modules = [], planes = [], depth = 0) {
  const binding = String(text || '').trim(), origin = /^Origin\.(XY|XZ|YZ)$/i.exec(binding);
  if (origin) return { origin: [0, 0, 0], normal: ORIGIN_PLANES[origin[1].toUpperCase()] };
  const name = binding.split('.')[0];
  const row = planes.find(item => item.module === name);
  if (row) return { origin: row.origin, normal: row.normal, ...(row.xDirection ? { xDirection: row.xDirection } : {}) };
  const module = modules.find(item => item.name === name);
  const standard = module && /StandardPlane$/.test(module.class || '') && /"(XY|XZ|YZ)"/.exec(module.bindings?.orientation || '');
  if (standard) return { origin: [0, 0, 0], normal: ORIGIN_PLANES[standard[1]] };
  return module?.bindings?.plane && depth < 8 ? resolvePlane(module.bindings.plane, modules, planes, depth + 1) : null;
}

// The plane's own axes, as the sketch editor and the kernel use them: a sketch point (u, v) sits at origin + u*U + v*V.
export function frameOf(plane) {
  const length = Math.hypot(...plane.normal) || 1, n = plane.normal.map(c => c / length), { u, v } = planeAxes({ normal: n, xDirection: plane.xDirection });
  return { origin: plane.origin || [0, 0, 0], u, v, n };
}
export const toModel = (frame, [a, b]) => [0, 1, 2].map(i => frame.origin[i] + a * frame.u[i] + b * frame.v[i]);

// A sketch nothing else reads (not yet extruded, revolved...) is shown by default; one a feature uses is hidden, as a CAD browser does.
// Reading only its plane or its centre line (an offset plane from it, the next sketch on it, a revolve's axis) does not use its drawing:
// the rectangle vanished when an offset plane was made from its plane (sketch pass 5).
// A feature can also read it through a list, a loop or a named value (`let List<ClosedProfile> outlines = [outline1.profile, ...]`, then
// `housing.profile = outlines[i]`): those are only in the source text (YuMi's arm outlines floated under the robot, 2026-12-26).
let lastFlow = { source: null, flow: null };
function sourceFlow(source) {
  if (lastFlow.source === source) return lastFlow.flow;
  const text = String(source || '').replace(/"(?:[^"\\\n]|\\.)*"|\/\/[^\n]*|\/\*[\s\S]*?\*\//g, part => (part[0] === '"' ? '""' : ' '));
  const made = new Set([...text.matchAll(/\bmodule\s+[\w.]+(?:<[^;{]*>)?\s+([A-Za-z_]\w*)/g)].map(match => match[1])), values = [], reads = [];
  for (const [, to, from] of text.matchAll(/\blet\s+[^=;{}]*?([A-Za-z_]\w*)\s*=\s*([^;]+);/g)) values.push({ to, from });
  for (const [, from, to] of text.matchAll(/\bappend\s+([^;]+?)\s+to\s+([A-Za-z_]\w*)\s*;/g)) values.push({ to, from });
  for (const [, to, from] of text.matchAll(/\bfor\s+each\s+([A-Za-z_]\w*)\s+in\s+([^{]+)\{/g)) values.push({ to, from });
  for (const [, to, from] of text.matchAll(/(?<![\w.])([A-Za-z_]\w*)\.\w+\s*=(?!=)\s*([^;]+);/g)) if (made.has(to)) reads.push({ to, from });
  lastFlow = { source, flow: { values, reads } };
  return lastFlow.flow;
}
function usedThroughValues(name, source) {
  const { values, reads } = sourceFlow(source), direct = new RegExp(`(?<![\\w.])${name}\\.(?!(?:plane|axis)\\b)\\w+`), carriers = new Set();
  const holds = text => direct.test(text) || [...text.matchAll(/(?<![\w.])[A-Za-z_]\w*/g)].some(([word]) => carriers.has(word));
  for (let grown = true; grown;) {
    grown = false;
    for (const { to, from } of values) if (!carriers.has(to) && holds(from)) { carriers.add(to); grown = true; }
  }
  return reads.some(({ to, from }) => to !== name && holds(from));
}
export function sketchUsed(name, modules = [], source = '') {
  const reads = new RegExp(`(?<![\\w.])${name}\\.(?!(?:plane|axis)\\b)\\w+`);
  return modules.some(module => module.name !== name && Object.values(module.bindings || {}).some(text => reads.test(String(text)))) || Boolean(source && usedThroughValues(name, source));
}
export function displayOf(name, modules, chosen = {}, source = '') {
  return { shown: chosen.shown ?? !sketchUsed(name, modules, source), profile: chosen.profile ?? true, dims: chosen.dims ?? false };
}

// Closed loops from the solved edge polylines (u, v): edges joined end to end; a polyline that closes on itself is a loop of its own.
export function chainLoops(polylines = [], tolerance = 1e-7) {
  const same = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= tolerance;
  const loops = [], open = [];
  for (const line of polylines) {
    if (!line || line.length < 2) continue;
    if (line.length > 2 && same(line[0], line.at(-1))) loops.push(line.slice(0, -1)); else open.push(line);
  }
  const used = new Array(open.length).fill(false);
  for (let start = 0; start < open.length; start++) {
    if (used[start]) continue;
    used[start] = true;
    let chain = [...open[start]], closed = false;
    for (let guard = 0; guard < open.length && !closed; guard++) {
      const end = chain.at(-1);
      const next = open.findIndex((line, index) => !used[index] && (same(line[0], end) || same(line.at(-1), end)));
      if (next < 0) break;
      used[next] = true;
      const line = same(open[next][0], end) ? open[next] : [...open[next]].reverse();
      chain = [...chain, ...line.slice(1)];
      if (same(chain[0], chain.at(-1))) closed = true;
    }
    if (closed && chain.length > 3) loops.push(chain.slice(0, -1));
  }
  return loops;
}
export const loopArea = loop => loop.reduce((sum, p, i) => { const q = loop[(i + 1) % loop.length]; return sum + p[0] * q[1] - q[0] * p[1]; }, 0) / 2;
const inside = (point, loop) => {
  let hit = false;
  for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
    const [xi, yi] = loop[i], [xj, yj] = loop[j];
    if ((yi > point[1]) !== (yj > point[1]) && point[0] < (xj - xi) * (point[1] - yi) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
};
// Regions to shade: each loop with the loops directly inside it as holes; a loop inside a hole is a region again (a boss in a pocket).
export function nestLoops(loops = []) {
  const sorted = [...loops].sort((a, b) => Math.abs(loopArea(b)) - Math.abs(loopArea(a)));
  const parent = sorted.map((loop, index) => { for (let k = index - 1; k >= 0; k--) if (inside(loop[0], sorted[k])) return k; return -1; });
  const depth = index => (parent[index] < 0 ? 0 : 1 + depth(parent[index]));
  return sorted.map((outer, index) => ({ outer, index })).filter(row => depth(row.index) % 2 === 0)
    .map(row => ({ outer: row.outer, holes: sorted.filter((_, k) => parent[k] === row.index) }));
}

// The dimension values of a sketch and where to write them (u, v): between the points measured, on the circle or arc, at the corner.
export function dimensionMarks(entities = [], dimensions = [], points = {}, parameters = [], display = undefined, angles = []) {
  const model = readSketch(entities, dimensions, angles);
  const at = name => (points[name] ? points[name] : (() => { const p = pointAt(model, name); return p ? [p.u, p.v] : null; })());
  const edgeMid = name => {
    const edge = model.items.find(item => item.name === name);
    if (!edge) return at(name);
    if (edge.t === 'line' || edge.t === 'axis') { const a = at(edge.a), b = at(edge.b); return a && b ? [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] : null; }
    if (edge.t === 'circle') { const c = at(edge.c); return c ? [c[0] + edge.r * Math.SQRT1_2, c[1] + edge.r * Math.SQRT1_2] : null; }
    if (edge.t === 'arc') { const arc = arcGeometry(model, edge); return arc ? arc.mid : null; }
    return null;
  };
  // where a place stands square on a line
  const footOn = (name, p) => {
    const line = model.items.find(row => row.name === name), a = line && at(line.a), b = line && at(line.b), d = a && b && [b[0] - a[0], b[1] - a[1]], size = d ? d[0] * d[0] + d[1] * d[1] : 0;
    if (!size) return at(name) || p;
    const t = ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / size;
    return [a[0] + t * d[0], a[1] + t * d[1]];
  };
  // across a centre line (DM-013): from the shape to the same place on the other side
  const wholeWidth = (item, [one, two]) => {
    const middle = new Set(model.items.filter(row => isCentreLine(model, row)).flatMap(row => [row.name, row.a, row.b]));
    const [shape, centre] = (item.kind === 'between' ? middle.has(item.b) : middle.has(item.a) && !middle.has(item.b)) ? [two, one] : [one, two];
    return [shape, [2 * centre[0] - shape[0], 2 * centre[1] - shape[1]]];
  };
  const text = item => {
    const value = String(item.value ?? ''), index = /^([#@])(\d+)$/.exec(value);
    if (item.driven) return '(ref)';
    const shown = index ? (index[1] === '#' ? model.dims : model.angles)[Number(index[2])] ?? value : value;
    if (item.kind === 'angle' || item.kind === 'corner' || item.kind === 'anglepts' || item.kind === 'arcangle') return `${String(shown).replace(/\s*deg$/, '')}°`;
    return dimensionLabel(shown ?? '', parameters, display);
  };
  const marks = [];
  for (const item of model.items) {
    if (item.t !== 'dim' || item.hidden) continue;      // hidden in the sketch (`... at DU DV hidden`, audit SK-060): not written in the 3D view either
    let place = null, ends = null;      // ends: the two places a length is measured between, for a dimension line (DM-102)
    if (['radius', 'diameter', 'arclength', 'arcangle'].includes(item.kind)) place = edgeMid(item.edge);
    else if (item.kind === 'anglepts') place = at(item.b);
    else if (item.kind === 'angle' || item.kind === 'corner') place = edgeMid(item.a);
    else { const a = edgeMid(item.a) || at(item.a), b = edgeMid(item.b) || at(item.b); place = a && b ? [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] : a || b; if (a && b) ends = item.kind === 'dx' ? [a, [b[0], a[1]]] : item.kind === 'dy' ? [a, [a[0], b[1]]] : item.kind === 'gap' ? [a, footOn(item.b, a)] : item.kind === 'between' ? [b, footOn(item.a, b)] : [a, b]; if (ends && item.across) { ends = wholeWidth(item, ends); place = [(ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2]; } }
    if (place) marks.push({ at: place, text: `${item.kind === 'diameter' || (item.across && item.kind !== 'major' && item.kind !== 'minor') ? '⌀' : item.kind === 'radius' ? 'R ' : ''}${text(item)}`, note: item.note, ends, item: model.items.indexOf(item) });
  }
  return marks;
}

// Everything the overlay draws for one sketch, in model metres: { name, kind, lines: [[p...]], construction: [[p...]], regions: [{ outer, holes }]
// in the plane's (u, v), frame, dims: [{ at: [x, y, z], text }] }. `solved` is the sketch solver's answer (POST /api/sketch/solve) or null.
export function sketchDrawing(module, plane, solved, parameters = [], display = undefined) {
  module = { ...module, bindings: numberedBindings(module.bindings, parameters) };
  const frame = frameOf(plane), entities = stringsIn(module.bindings?.entities), samples = solved?.samples || {};
  const construction = new Set(solved?.construction || []);
  const lines = [], dashed = [];
  for (const [name, points] of Object.entries(samples)) (construction.has(name) ? dashed : lines).push(points.map(p => toModel(frame, p)));
  const flat = Object.entries(samples).filter(([name]) => !construction.has(name)).map(([, points]) => points);
  const regions = solved?.closed ? nestLoops(chainLoops(flat)) : [];
  const dims = dimensionMarks(entities, listItems(module.bindings?.dimensions), solved?.points || {}, parameters, display, listItems(module.bindings?.angles)).map(mark => ({ at: toModel(frame, mark.at), text: dressed(mark.text, mark.note), ends: mark.ends?.map(p => toModel(frame, p)) }));
  const lengths = dims.map(mark => ({ from: mark.ends?.[0] || mark.at, to: mark.ends?.[1] || mark.at, label: mark.text }));
  return { name: module.name, kind: 'sketch', lines, construction: dashed, regions, frame, dims: dims.map(({ at, text }) => ({ at, text })), lengths };
}
// A sketch with sizes or relations is drawn as the solver leaves it (`answer`), with its sizes as labels when `dims` is on.
export function sketch3dModel(module, parameters = []) {
  const read = list => listItems(module.bindings?.[list]);
  return readSketch3D(stringsIn(module.bindings?.entities), { parameters, dims: read('dimensions'), angles: read('angles'), references: read('references'), picks: read('picks'), planes: read('planes'), axes: read('axes'), marks: read('marks') });
}
export function sketch3dDrawing(module, { parameters = [], dims = false, answer = null } = {}) {
  const drawn = answer?.solved ? answer : null, read = sketch3dModel(module, parameters), model = drawn ? withAnswer3D(read, drawn) : read;
  return { name: module.name, kind: 'sketch3d', lines: [...edgePolylines3D(model).map(row => drawn?.samples[row.name]?.length > 1 ? drawn.samples[row.name] : row.points), ...(drawn?.corners || []).map(corner => corner.run)],
    construction: [], regions: [], frame: null, points: model.items.filter(item => item.t === 'point').map(item => item.at),
    dims: dims ? marks3D(model, parameters, drawn?.samples, drawn?.corners).filter(mark => mark.kind === 'size').map(({ text, at }) => ({ text, at })) : [] };
}

// What a sketch's plane is, in words, for the sketch editor's header and the Inspector (2026-11-24: "the sketch sits on webPlane, how would I
// know?"). -> { name, text }: `webPlane` and "through webAt, square to +X"; `Origin.XY` and "the top plane (XY) through the origin".
export function describePlane(binding, modules = [], planes = []) {
  const text = String(binding || '').trim(), origin = /^Origin\.(XY|XZ|YZ)$/i.exec(text);
  const facing = normal => {
    if (!Array.isArray(normal)) return '';
    const length = Math.hypot(...normal) || 1, n = normal.map(value => value / length), axis = n.findIndex(value => Math.abs(Math.abs(value) - 1) < 1e-6);
    return axis >= 0 ? `square to ${n[axis] > 0 ? '+' : '-'}${'XYZ'[axis]}` : `normal (${n.map(value => Number(value.toFixed(3))).join(', ')})`;
  };
  if (origin) return { name: `${origin[1].toUpperCase()} plane`, text: `the ${{ XY: 'top', XZ: 'front', YZ: 'side' }[origin[1].toUpperCase()]} plane (${origin[1].toUpperCase()}) through the origin` };
  const name = text.split('.')[0], module = modules.find(row => row.name === name);
  if (!name) return { name: '', text: '' };
  if (!module) return { name, text: '' };
  const bindings = module.bindings || {}, names = new Set(modules.map(row => row.name));
  const refs = port => [...String(bindings[port] || '').matchAll(/(?<![\w.])([A-Za-z_]\w*)\.\w+/g)].map(match => match[1]).filter(ref => names.has(ref));
  const all = [...new Set(Object.keys(bindings).flatMap(refs))];
  const resolved = resolvePlane(text, modules, planes), way = facing(resolved?.normal), cls = String(module.class || '').split('.').pop();
  const standard = /"(XY|XZ|YZ)"/.exec(bindings.orientation || '');
  let said;
  if (/StandardPlane$/.test(cls)) said = `the ${standard ? standard[1] : 'XY'} plane through the origin`;
  else if (/^PlaneThroughPoint/.test(cls)) said = [refs('point').length ? `through ${refs('point').join(', ')}` : '', way].filter(Boolean).join(', ');
  else if (cls === 'OffsetPlane') said = `${String(bindings.distance || '').trim() || 'offset'} from ${refs('plane')[0] || 'a plane'}${way ? `, ${way}` : ''}`;
  else if (cls === 'AnglePlane') said = `${String(bindings.angle || '').trim() || 'at an angle'} from ${refs('plane')[0] || 'a plane'}${way ? `, ${way}` : ''}`;
  else if (/Face/.test(cls)) said = `on a face of ${refs('solid')[0] || 'a body'}${way ? `, ${way}` : ''}`;
  else if (/Sketch/.test(cls)) return describePlane(bindings.plane, modules, planes);   // a sketch on another sketch's plane: that plane
  else said = [cls.replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase(), all.length ? `from ${all.join(', ')}` : '', way].filter(Boolean).join(', ');
  return { name, text: said };
}
