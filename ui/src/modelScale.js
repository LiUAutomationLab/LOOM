// How big the open model is, so a new feature's default sizes are in proportion to it: Extrude's distance is a class default of 1 m, which is silly on a
// 10 mm plate. The scale is the longest side of everything drawn (solids and sketch curves), in metres.
let reach = null, extent = null;
export const getModelReach = () => reach;
export const getModelExtent = () => extent;   // { low: [x, y, z], high: [x, y, z] } in metres, or null

export function setModelReach(wireframe) {
  const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
  const take = point => { if (Array.isArray(point) && point.length >= 3 && point.every(Number.isFinite)) point.forEach((value, i) => { low[i] = Math.min(low[i], value); high[i] = Math.max(high[i], value); }); };
  for (const mesh of wireframe?.meshes || []) if (Array.isArray(mesh.bounds) && mesh.bounds.length >= 6) { take(mesh.bounds.slice(0, 3)); take(mesh.bounds.slice(3, 6)); }
  for (const curve of wireframe?.curves || []) for (const point of curve.points || []) take(Array.isArray(point) ? point : point?.coordinates);
  const size = Math.max(...high.map((value, i) => value - low[i]));
  reach = Number.isFinite(size) && size > 1e-9 ? size : null;
  extent = reach ? { low, high } : null;
}

// The overall size of the solids, [x, y, z] in metres (model axes, z up), or null when there are none. Each solid's exact bounds from the kernel
// (Open CASCADE's optimal box) are used: the display mesh's vertices fall short of curved faces (a cylinder 80 mm high read 79.95 mm). A mesh
// without bounds is measured by its vertices.
export function solidsSize(meshes = []) {
  const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
  const take = point => { if (Array.isArray(point) && point.length >= 3 && point.slice(0, 3).every(Number.isFinite)) for (let i = 0; i < 3; i += 1) { low[i] = Math.min(low[i], point[i]); high[i] = Math.max(high[i], point[i]); } };
  for (const mesh of meshes || []) {
    if (Array.isArray(mesh?.bounds) && mesh.bounds.length >= 6 && mesh.bounds.slice(0, 6).every(Number.isFinite)) { take(mesh.bounds.slice(0, 3)); take(mesh.bounds.slice(3, 6)); }
    else for (const point of mesh?.vertices || []) take(point);
  }
  return low.every(Number.isFinite) ? high.map((value, i) => value - low[i]) : null;
}

// 1, 2 or 5 times a power of ten, the largest of those that does not exceed the value.
export function niceBelow(value) {
  const power = 10 ** Math.floor(Math.log10(value)), lead = value / power;
  return power * (lead >= 5 ? 5 : lead >= 2 ? 2 : 1);
}

// The size to prefill for a length input whose class default is `metres`: the default itself, unless it is more than twice the size of the model (or of a 100 mm
// stand-in when nothing is drawn yet), and then half the model's size, rounded down to a round number. Null: keep the class default.
export function scaledDefault(metres, modelReach = reach) {
  if (!Number.isFinite(metres) || metres === 0) return null;
  const size = modelReach && modelReach > 0 ? modelReach : 0.1;
  if (Math.abs(metres) <= 2 * size) return null;
  return Math.sign(metres) * niceBelow(size / 2);
}

// Starting sizes for a new feature whose class defaults are in metres (a 1 m box, a 20 m saddle, a 0.5 m circle). The class defaults stay as they are, since saved
// models that leave a size unset rely on them; a feature inserted from the panel starts at these millimetre sizes instead (tool guide audit 2026-11-21, fix 4).
// The sizes of one class keep their proportions: on a small model they shrink together, so a torus never gets a tube wider than its ring.
export const INSERT_SIZES = {
  Box: { sizeX: 0.05, sizeY: 0.05, sizeZ: 0.05 },
  CircleProfile: { radius: 0.01 },
  Cylinder: { radius: 0.02 },   // TG-066: its class radius is 80 mm on a 100 mm height; a rim or hole clicked for the axis still sets it (radius 0)
  RectangleProfile2: { lx: 0.05, ly: 0.03 },
  RoundedRectangleProfile: { width: 0.03, height: 0.04, cornerRadius: 0.008 },
  ExtrudeClosedProfile: { distance: 0.01 },
  HollowTube: { x2: 0.1, radius: 0.016, wall: 0.0015 },
  Torus: { majorRadius: 0.05, minorRadius: 0.01 },
  RectangularPatch: { width: 0.08, depth: 0.06 },
  SaddleSurface: { width: 0.2, depth: 0.2, elevation: 0.08, rise: 0.04 },
  RectangularGrid: { stepX: 0.01, stepY: 0.01 },
  ExtrudeTwoSides: { distance: 0.01, distance2: 0.01 },   // TG-209: side 2 starts equal to side 1 (mid plane, as SolidWorks' Mid Plane); its class default stays 5 mm
};
// Lengths that are not sizes of the feature and are not shrunk to the model: joint limits (offsetMin -1000 m means no limit) and the length of stock bars (6 m).
const KEEP_LENGTH = /(?:Min|Max)$|^stockLength$/;
// Made for people to walk on: a ladder beside a small model is still 3 m high (audit TR-030).
const PERSON_SIZED = /^(?:Ladder|StairFlight|Handrail)$/;

// The lengths to prefill when inserting `className`, from its Length rows ([{ name, metres }], metres the class default): { port: metres } where the panel
// starts at another size, null where the class default is shown as it is. Rows in KEEP_LENGTH are left out (the class default is written unchanged).
export function insertLengths(className, rows, modelReach = reach) {
  if (PERSON_SIZED.test(String(className || '').split('.').pop())) return Object.fromEntries(rows.filter(row => !KEEP_LENGTH.test(row.name)).map(row => [row.name, null]));
  const own = INSERT_SIZES[String(className || '').split('.').pop()] || {};
  const factor = Math.min(1, ...rows.filter(row => Number.isFinite(own[row.name])).map(row => { const scaled = scaledDefault(own[row.name], modelReach); return scaled === null ? 1 : scaled / own[row.name]; }));
  const result = {};
  for (const row of rows) {
    if (KEEP_LENGTH.test(row.name)) continue;
    result[row.name] = Number.isFinite(own[row.name]) ? Number((own[row.name] * factor).toPrecision(6)) : scaledDefault(row.metres, modelReach);
  }
  return result;
}

// Start values that are not lengths (tool guide TG-193, 2026-12-09): an Angle plane opens at 45 deg, its class default of 30 deg kept for saved
// models that leave the angle unset. Written into a row that opened empty (after the values the last feature of the type was given).
export const INSERT_STARTS = {
  AnglePlane: { angle: '45 deg' },
};
export const insertStarts = className => INSERT_STARTS[String(className || '').split('.').pop()] || {};

// Rows that follow another while a feature is inserted, until they are opened themselves (TG-209): Extrude two sides' side 2 keeps equal to side 1,
// so a typed side 1 gives a mid-plane extrude unless side 2 is set on its own. { row: the row it follows }
export const START_FOLLOWS = {
  ExtrudeTwoSides: { distance2: 'distance' },
};
// The rows that change with `port` set to `text`: each follower still equal to what it follows, and not opened by the user (`touched`).
export function followedRows(className, port, text, previous = {}, touched = new Set()) {
  const out = {};
  for (const [row, from] of Object.entries(START_FOLLOWS[String(className || '').split('.').pop()] || {})) {
    if (from !== port || touched.has(row)) continue;
    if (String(previous[row] ?? '').trim() === String(previous[from] ?? '').trim()) out[row] = text;
  }
  return out;
}
