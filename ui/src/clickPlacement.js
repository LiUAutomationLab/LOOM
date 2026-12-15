// Tool guide audit batch F (2026-12-09): where a tool asked for typed coordinates or a typed direction, a click or a drag in the 3D view gives them.
// What each tool takes by a click, and which typed rows that click replaces (they wait under More, and still work when typed). Pure tables and
// rules; moduleCommands.js reads the face picks, ModuleForm.jsx the row roles, PlacementRows.jsx the coordinate clicks and the direction rows.
// No import of moduleCommands.js here: it imports this file.

const short = cls => String(cls || '').split('.').pop();

// 1. Placed by a click on a face (TG-117, 146, 151, 152, 156, 216, 026): the class's optional `at` is one click on a face, and the feature stands
//    on that face at the click, along its outward normal (FaceFrame in the class). x, y, z (Sprocket: cx, cy, cz) are not used then.
const FACE_PLACED = {
  Boss: ['x', 'y', 'z'], SnapHook: ['x', 'y', 'z'], Lip: ['x', 'y', 'z'], Groove: ['x', 'y', 'z'],
  HoleSolid: ['x', 'y', 'z'], Sprocket: ['cx', 'cy', 'cz'],
};
export const FACE_PLACED_CLASSES = Object.keys(FACE_PLACED);
export const facePlaced = cls => Boolean(FACE_PLACED[short(cls)]);
// The face pick takes one click (the kernel reads the first): another click moves it
export const facePlacedLimit = (cls, port) => port === 'at' && facePlaced(cls);
// Sprocket stands on another body: the click fills onSolid, the body clicked (the one Solid row), so that row waits under More
const FILLED_BY_CLICK = { Sprocket: ['onSolid'] };

// 2. Typed coordinates a click fills (TG-024/076/278, 115, 119, 168, 176, 178): while a row of one of these triples is open, a click on a corner,
//    edge or face writes all three. `snap`: a corner near the click (vertex) or the middle of the round face clicked (centre).
const COORDINATE_CLICKS = {
  PointXYZ: [{ fields: ['x', 'y', 'z'], snap: 'vertex', what: 'the point' }],
  HollowTube: [{ fields: ['x1', 'y1', 'z1'], snap: 'vertex', what: 'the start' }, { fields: ['x2', 'y2', 'z2'], snap: 'vertex', what: 'the end' }],
  BoltCircle: [{ fields: ['centerX', 'centerY', 'centerZ'], snap: 'centre', what: 'the centre' }],
  LinePoints: [{ fields: ['startX', 'startY', 'startZ'], snap: 'vertex', what: 'the first point' }],
  RoundedRectangleProfile: [{ fields: ['centerX', 'centerY', 'centerZ'], snap: 'centre', what: 'the centre' }],
  RectangleProfile2: [{ fields: ['ox', 'oy', 'oz'], snap: 'vertex', what: 'where it sits' }],
};
// The triple a row belongs to, with its index in the class's list, or null.
export function coordinateTriple(cls, port) {
  const list = COORDINATE_CLICKS[short(cls)] || [];
  const index = list.findIndex(item => item.fields.includes(port));
  return index < 0 ? null : { ...list[index], index, count: list.length };
}
export const hasCoordinateClicks = cls => Boolean(COORDINATE_CLICKS[short(cls)]);
// The row to open after a click filled triple `index`: the next triple's first row (a tube's end after its start), or null.
export const nextCoordinateRow = (cls, index) => COORDINATE_CLICKS[short(cls)]?.[index + 1]?.fields[0] || null;
// The three field values for a click at `point` (metres, model axes), written by `format` (metres -> text in the document's unit).
export const coordinatesOf = (fields, point, format) => Object.fromEntries(fields.map((name, index) => [name, format(Number(point[index]))]));

// 3. Length triples read as a direction and a distance (TG-108, 109, 219, 225, 231): Move's dx, dy, dz is a Direction (+X ... -Z, along an edge
//    clicked) and a Distance, and an arrow in the 3D view drags the distance. The numbers stay in the file; they come back under More as Custom.
const LENGTH_TRIPLES = {
  TranslateSolid: [{ fields: ['dx', 'dy', 'dz'], label: 'Move', distance: 'Distance' }],
  PlaceSolid: [{ fields: ['dx', 'dy', 'dz'], label: 'Shift', distance: 'Distance' }],
  PlaceSolids: [{ fields: ['dx', 'dy', 'dz'], label: 'Shift', distance: 'Distance' }],
  ComponentPattern: [{ fields: ['dx', 'dy', 'dz'], label: 'Direction', distance: 'Spacing' }],
  LinearPattern: [{ fields: ['dx', 'dy', 'dz'], label: 'Direction', distance: 'Spacing' }],
  RectangularPattern: [{ fields: ['dxA', 'dyA', 'dzA'], label: 'Direction 1', distance: 'Spacing 1' }, { fields: ['dxB', 'dyB', 'dzB'], label: 'Direction 2', distance: 'Spacing 2' }],
  // TG-037: a way only (three plain numbers, no distance): +X ... -Z, or a click on an edge or a face (a pipe's end face for the header, its side
  // for the branch): lengthDirection.readWay
  PipeTee: [{ fields: ['headerDx', 'headerDy', 'headerDz'], label: 'Header along', way: true }, { fields: ['branchDx', 'branchDy', 'branchDz'], label: 'Branch toward', way: true }],
};
export const lengthTriplesFor = cls => LENGTH_TRIPLES[short(cls)] || [];
export const lengthTripleOf = (cls, port) => lengthTriplesFor(cls).find(item => item.fields.includes(port)) || null;

// 4. Rounded rectangle (TG-178): its u and v vectors are chosen as the plane it lies in (a Lies in row), not typed.
export const PLANE_VECTORS = {
  XY: { ux: '1', uy: '0', uz: '0', vx: '0', vy: '1', vz: '0' },
  XZ: { ux: '1', uy: '0', uz: '0', vx: '0', vy: '0', vz: '1' },
  YZ: { ux: '0', uy: '1', uz: '0', vx: '0', vy: '0', vz: '1' },
};
const VECTOR_ROWS = ['ux', 'uy', 'uz', 'vx', 'vy', 'vz'];
export const planeVectorClass = cls => short(cls) === 'RoundedRectangleProfile';
// Which plane the six numbers name (an empty field takes its default), or 'other'.
export function planeOfVectors(values = {}, defaults = {}) {
  const read = name => { const text = String(values[name] ?? '').trim(); return Number(text === '' ? defaults[name] ?? 0 : text); };
  return Object.keys(PLANE_VECTORS).find(key => VECTOR_ROWS.every(name => read(name) === Number(PLANE_VECTORS[key][name]))) || 'other';
}

// 5. Point tools that feed a hole or fastener series (TG-115, 116, 119): the output that holds the points as one list, and the series they lead to.
const POINT_OUTPUTS = { BoltCircle: 'points', LinePoints: 'points', RectangularGrid: 'all' };
export const pointsOutputFor = cls => POINT_OUTPUTS[short(cls)] || null;
export const SERIES_LEADS = [
  { label: 'Holes', class: 'Geometry.Hardware.IsoHoleSeries', title: 'Insert these points, then a Hole series with a hole at each of them' },
  { label: 'Tapped holes', class: 'Geometry.Hardware.IsoTappedHoleSeries', title: 'Insert these points, then a Tapped series with a threaded hole at each of them' },
  { label: 'Fasteners', class: 'Geometry.Hardware.IsoFastenerSeries', title: 'Insert these points, then a fastener (screw, bolt, nut or washer) at each of them' },
];
// The bindings the series opens with once the points module `name` is in: its `at` is that module's points.
export const leadBindings = (cls, name) => (pointsOutputFor(cls) && name ? { at: `${name}.${pointsOutputFor(cls)}` } : null);

// Where a row goes in the panel for these tools: 'step' (a row of its own), 'more' (under More), or null (the panel's own rule).
// `values`: the panel's values, so a triple typed as an expression (Custom) shows its numbers as steps again.
// 'typed': under More unless the module being edited already has it typed (an older Boss placed by x, y, z keeps showing them). The rows of a
// direction triple are always under More: PlacementRows shows them in its Custom choice, an expression included.
export function clickRowRole(cls, port) {
  const name = short(cls);
  if (FACE_PLACED[name]) {
    if (port === 'at') return 'step';
    if (FACE_PLACED[name].includes(port)) return 'typed';
    if (FILLED_BY_CLICK[name]?.includes(port)) return 'more';
  }
  if (planeVectorClass(cls) && VECTOR_ROWS.includes(port)) return 'more';
  return lengthTripleOf(cls, port) ? 'more' : null;
}

// 6. A plane chosen by name (Rectangle's XY, XZ or YZ: PlaneSelection, TG-176): the origin's plane tiles light up for it as for a Plane row, and
//    a click on one writes its name ("XY"), not the Origin.XY a Plane row takes.
export const originWantType = type => (type === 'PlaneSelection' ? 'Plane' : type || null);
export function originFillText(type, name) {
  if (type !== 'PlaneSelection') return name;
  const plane = /(?:^|\.)(XY|XZ|YZ)$/.exec(String(name || ''))?.[1];
  return plane ? `"${plane}"` : null;
}
