// Pipe and cable routing by clicks (tool guide audit, batch D, 2026-12-09). The rows of the Pipes and Cables tools took typed references
// (pumpOut.port, route1.curve, ["ECU>CLIP1"]); now:
//   - every port a part carries (Port on part) is a marker in the 3D view while a Port row is open: a click fills the row with
//     PortOn(part.solid, "outlet"), which the server writes as a Port in module (mtstudio/studio/port_refs.py);
//   - Port in's name is a choice of the ports of the chosen part, and a marker click fills the part and the name at once;
//   - Station, Branch and Stations take the distance from a click on their route, and Piece the straight or bend clicked;
//   - a route row with no route in the model offers "Make a pipe route first", a port row with no port "Add a port first"
//     (the panel closes, that tool opens, and the panel comes back with what it made);
//   - Harness and Segment: click the node points, name them in the panel, and click two nodes to add a segment (the lists stay as text too).
// The 3D side is pickOverlay.js (markers and the clickable route line, plain DOM over the canvas). Pure functions here; no imports, so node tests
// read them as they are.

export const PICK_MARKERS = 'mt-pick-markers';     // the panel -> the view: { markers: [{ key, at, label, kind }], along: [{ key, points }] } or null
export const MARKER_PICKED = 'mt-marker-picked';   // the view -> the panel: { key }
export const ALONG_PICKED = 'mt-along-picked';     // the view -> the panel: { key, segment, t }
export const PICKABLES = 'mt-pickables';           // the view says its ports and curves changed (window.mtPickables)
export const LEAD_FOR_FEATURE = 'mt-lead-for-feature';   // the panel asks the ribbon to make what it needs first: { class, values, row, opens }

const short = cls => String(cls || '').split('.').pop();
const PORT_KINDS = new Set(['pipe', 'tube', 'hose', 'flange', 'thread', 'cable', 'connector']);   // a csys or joint frame is a port record too, but nothing to route to
const coords = point => (Array.isArray(point) ? point : Array.isArray(point?.coordinates) ? point.coordinates : null);

// What can be clicked for routing in a build: the ports on the shown bodies, and every curve with its corner points (the route's own points,
// the ones a station is measured along; its drawn samples when it has no others).
export function pickablesOf(wireframe) {
  const ports = [], curves = [];
  for (const mesh of wireframe?.meshes || []) {
    for (const port of mesh?.ports || []) {
      if (!PORT_KINDS.has(port?.kind) || !Array.isArray(port.position) || !port.name) continue;
      ports.push({ objectId: mesh.id, name: port.name, kind: port.kind, size: port.size || 0, at: port.position, direction: port.direction || null, pins: port.pins || null });
    }
  }
  for (const curve of wireframe?.curves || []) {
    const corners = (curve?.provenance?.source_points || curve?.points || []).map(coords).filter(Boolean);
    if (corners.length > 1) curves.push({ id: curve.id, corners });
  }
  return { ports, curves };
}

// ---- Ports ------------------------------------------------------------------------------------------------------------------------------------
export const portOnText = (solid, name) => `PortOn(${solid}, ${JSON.stringify(String(name))})`;
const PORT_ON = /^\s*PortOn\(\s*([A-Za-z_][\w.]*)\s*,\s*"([^"\\]*)"\s*\)\s*$/;
export function parsePortOn(text) {
  const found = PORT_ON.exec(String(text ?? ''));
  return found ? { solid: found[1], name: found[2] } : null;
}
// A clicked port in the row reads "pump: outlet", not the placeholder.
export const portOnWords = text => { const port = parsePortOn(text); return port ? `${port.solid.split('.')[0]}: ${port.name}` : null; };

// The markers for a Port row: one per port on a body this file made. `moduleOf(objectId)` is the module that made the body (null: not this file's).
export function portMarkers(ports = [], moduleOf = () => null, chosen = []) {
  const taken = new Set(chosen.map(parsePortOn).filter(Boolean).map(port => `${port.solid.split('.')[0]}|${port.name}`));
  const out = [], seen = new Set();
  for (const port of ports) {
    const module = moduleOf(port.objectId);
    if (!module) continue;
    const key = `${module}|${port.name}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({ key, at: port.at, direction: port.direction, kind: 'port', chosen: taken.has(key), label: `${module}: ${port.name}`, module, name: port.name });
  }
  return out;
}
// The port names on the bodies a module made (Port in's name row).
export const portNamesOf = (ports = [], moduleOf = () => null, module = '') => [...new Set(ports.filter(port => module && moduleOf(port.objectId) === module).map(port => port.name))];
export const moduleOfReference = text => /^\s*([A-Za-z_]\w*)\.\w+\s*$/.exec(String(text ?? ''))?.[1] || null;

// What a click on a port marker writes: Port in fills its part and its name; any Port row the placeholder.
export function portClickValues(className, rowName, marker, solidRef) {
  if (short(className) === 'PortIn') return { solid: solidRef, name: JSON.stringify(marker.name) };
  return { [rowName]: portOnText(solidRef, marker.name) };
}
export const wantsPortMarkers = (className, row) => Boolean(row) && (row.type === 'Port' || (short(className) === 'PortIn' && (row.name === 'solid' || row.name === 'name')));

// ---- Along a route -----------------------------------------------------------------------------------------------------------------------------
// The field a click on the route fills, per tool: the distance along it (Station, Branch), the first station (Stations), the piece (Piece).
const ALONG_FIELDS = { RouteStation: 'distance', PipeBranch: 'distance', RouteStations: 'start', PipePiece: 'index', FlangeJoint: 'distance', PipeValve: 'distance', PipeInline: 'distance', PipeSupports: 'start' };
export const alongFieldFor = className => ALONG_FIELDS[short(className)] || null;
const dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
// The corners of the route a step gives (`cls.route`), read from the build's trace: a route that a pipe runs on is not drawn as a curve of its own, so it
// was not there to click on (seen in the app 2026-12-14). null without one.
export function routeInTrace(trace, reference) {
  const [module, port] = String(reference ?? '').trim().split('.');
  if (!module || !port || !Array.isArray(trace)) return null;
  const row = trace.find(item => { const path = String(item?.instance_path || '').split('.'); return path.length === 2 && path[1] === module; });
  const corners = (row?.outputs?.[port]?.points || []).map(coords).filter(Boolean);
  return corners.length > 1 ? corners : null;
}
// A click on segment `segment` at `t` (0..1 along it) of a route through `corners`: the distance from the start along its straights (as Route
// station measures it), and the piece: a click within `cornerShare` of a segment's length from an inner corner is that corner's bend.
export function alongOf(corners = [], segment = 0, t = 0, cornerShare = 0.12) {
  const index = Math.max(0, Math.min(corners.length - 2, Math.floor(segment)));
  const at = Math.max(0, Math.min(1, Number(t) || 0));
  let along = 0;
  for (let i = 0; i < index; i++) along += dist(corners[i], corners[i + 1]);
  along += dist(corners[index], corners[index + 1]) * at;
  const nearStart = at < cornerShare && index > 0, nearEnd = at > 1 - cornerShare && index < corners.length - 2;
  const piece = nearStart ? { piece: 'bend', index: index - 1 } : nearEnd ? { piece: 'bend', index } : { piece: 'straight', index };
  return { along, ...piece };
}
// The values a click along the route writes (`text(metres)` writes a length in the panel's units).
export function alongValues(className, click, text = metres => `${metres} m`) {
  const field = alongFieldFor(className);
  if (!field) return {};
  if (field === 'index') return { piece: JSON.stringify(click.piece), index: String(click.index) };
  return { [field]: text(click.along) };
}

// The segment of a screen polyline nearest (x, y), and how far along it (0..1): { segment, t, gap } in pixels, or null.
export function nearestOnPolyline(pixels, x, y) {
  let best = null;
  for (let i = 0; i + 1 < pixels.length; i++) {
    const [ax, ay] = pixels[i], [bx, by] = pixels[i + 1], dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
    const t = len2 < 1e-9 ? 0 : Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / len2));
    const gap = Math.hypot(x - ax - t * dx, y - ay - t * dy);
    if (!best || gap < best.gap) best = { segment: i, t, gap };
  }
  return best;
}

// ---- Harness ---------------------------------------------------------------------------------------------------------------------------------
// The items of a list literal, split at the top level ("[Pick(1, 2, 3), b.point]" -> two items); [] for an empty field, null for anything else.
export function listParts(text) {
  const value = String(text ?? '').trim();
  if (!value) return [];
  if (!value.startsWith('[') || !value.endsWith(']')) return null;
  const items = []; let depth = 0, current = '', quoted = false;
  for (const char of value.slice(1, -1)) {
    if (char === '"') quoted = !quoted;
    if (!quoted && '([{'.includes(char)) depth += 1;
    if (!quoted && ')]}'.includes(char)) depth -= 1;
    if (char === ',' && depth === 0 && !quoted) { items.push(current.trim()); current = ''; } else current += char;
  }
  if (current.trim()) items.push(current.trim());
  return items;
}
const UNIT_M = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
const NUMBER = String.raw`(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(mm|cm|m|in|ft)?`;
const PICK_XYZ = new RegExp(String.raw`^Pick\(\s*${NUMBER}\s*,\s*${NUMBER}\s*,\s*${NUMBER}`);
const pickAt = item => { const found = PICK_XYZ.exec(String(item || '')); return found ? [0, 1, 2].map(k => Number(found[1 + 2 * k]) * (found[2 + 2 * k] ? UNIT_M[found[2 + 2 * k]] : 1)) : null; };
const unquote = text => { try { return /^".*"$/.test(String(text).trim()) ? JSON.parse(String(text).trim()) : String(text ?? '').trim(); } catch { return String(text ?? '').trim(); } };
const strings = items => `[${items.map(item => JSON.stringify(item)).join(', ')}]`;

// The nodes of a harness: one per point in `nodes`, with its spot when it was clicked (a Pick) and its name from `nodeNames`.
export function harnessNodes(nodesText, namesText) {
  const points = listParts(nodesText) || [], names = (listParts(namesText) || []).map(unquote);
  return points.map((item, index) => ({ index, at: pickAt(item), name: names[index] || '' }));
}
export const nodeLabel = node => node.name || `Node ${node.index + 1}`;
// Names written back so there is one per node: a blank gets N1, N2 ... (the class needs a name for every node).
export function namesWith(namesText, count, index, name) {
  const names = (listParts(namesText) || []).map(unquote);
  const out = Array.from({ length: count }, (_, i) => (i === index ? String(name) : names[i]) || `N${i + 1}`);
  return strings(out);
}
export const segmentsOf = text => (listParts(text) || []).map(unquote).filter(Boolean);
export function withSegment(text, from, to) {
  const list = segmentsOf(text), segment = `${from}>${to}`;
  if (!from || !to || from === to || list.includes(segment) || list.includes(`${to}>${from}`)) return strings(list);
  return strings([...list, segment]);
}
export const withoutSegment = (text, index) => strings(segmentsOf(text).filter((_, i) => i !== index));
export const HARNESS_CLASSES = new Set(['Harness', 'HarnessSegment']);
// Node markers while the segments or names row is open: clicking two of them adds a segment.
export function nodeMarkers(nodes = [], first = null) {
  return nodes.filter(node => node.at).map(node => ({ key: `node:${node.index}`, at: node.at, kind: 'node', chosen: node.index === first, label: nodeLabel(node) }));
}

// ---- Make it first ---------------------------------------------------------------------------------------------------------------------------
// A required row nothing in the model can fill yet: a route row with no route, a port row with no port. The lead opens the tool that makes one.
const PIPE_ROUTE = 'Geometry.Pipes.PipeRoute', PORT_AT = 'Geometry.Pipes.PortAt';
export function leadFor(className, row, values = {}, suggestions = [], ports = []) {
  if (!row?.required || String(values[row.name] ?? '').trim()) return null;
  const has = type => suggestions.some(item => item.type === type);
  const cable = /\.Cables\./.test(String(className));
  if ((row.type === 'Route' || (row.type === 'Curve' && /\.(Pipes|Cables)\./.test(String(className)))) && !has('Route'))
    return { opens: PIPE_ROUTE, label: cable ? 'Make a route first' : 'Make a pipe route first', title: 'Close this panel, make the route between two ports, and come back here with it' };
  if (row.type === 'Port' && !has('Port') && !ports.length)
    return { opens: PORT_AT, label: 'Add a port first', title: 'Close this panel, put a port on a part (Port on part), and come back here: its marker can then be clicked' };
  return null;
}
// What the waiting panel opens with once the tool it led to is in: what was typed before, and the row filled with what was made.
export function bindingsAfterLead(pending, made) {
  const kept = Object.fromEntries(Object.entries(pending?.values || {}).filter(([, text]) => String(text ?? '').trim()));
  if (!pending || !made?.name) return kept;
  if (made.class === PIPE_ROUTE) return { ...kept, [pending.row.name]: `${made.name}.${pending.row.type === 'Route' ? 'route' : 'curve'}` };
  if (made.class === PORT_AT) return { ...kept, [pending.row.name]: portOnText(`${made.name}.solid`, unquote(made.bindings?.name || 'port')) };
  return kept;
}
