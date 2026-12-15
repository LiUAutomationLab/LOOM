// Tool guide audit, batch I (2026-12-09): construction-data tools and the inputs that had to be made first (a Line, a list of raw points, a
// plane, a joint origin). Each row got one of three fixes:
//   1  a builder in the panel: clicks on what the user already sees, not a typed list (Remove body by a click on the body, Filler by a click
//      on the hole's edge, Replace face by a click on the face to go to, a Mate set by two face clicks a mate);
//   2  a "make it first" lead: a button that starts the tool that makes the input and comes back with it, as Sketch it now does for a
//      profile (hands-on HS-08): Sketch it now on a line, path or curve row, Add joint origin, Bolt circle first, From a points file;
//   3  All modules only, for the low-level construction steps a CAD user does not reach for (commandMap.js says why at the entry).
// Pure tables and functions (their one import, tradeTools.js, is a table too): moduleCommands.js, sketchThenFeature.js, ModuleForm.jsx and Ribbon.jsx read them.

import { TRADE_BODIES, TRADE_MORE, TRADE_ONE_CLICK, TRADE_ONE_OF, TRADE_PICKS, TRADE_STEPS } from './tradeTools.js';
const short = cls => String(cls || '').split('.').pop();
const text = value => String(value ?? '').trim();

// ---- 1. Builders -----------------------------------------------------------------------------------------------------------------------------
// Point rows that are clicks on one kind of thing (moduleCommands.pickOnlyFor): the viewer lets a click land only there.
export const CONSTRUCTION_PICKS = {
  ...TRADE_PICKS,
  RemoveBody: { at: 'face' },                               // TG-232: a click anywhere on a body names that body (the kernel takes the body the point lies on)
  SurfaceFiller: { near: 'edge' },                          // TG-253: the edge of the hole to fill
  NormalProjectProfile: { face: 'face' },                   // TG-174: the face to project onto; it also names the solid
  NormalProjectCurve: { face: 'face' },                     // TG-175
  ReplaceFace: { targetAt: 'face' },                        // TG-233: the face to go to (its `at` was a face pick already)
  IsoFastenerSeries: { at: 'face' },                        // TG-270: a click on the face round a hole lands on the hole's middle (CENTRE_SNAPS)
  TrimExtendMember: { faceAt: 'face' },                     // TG-280: a flat face stands for the plane
  FastenerInHole: { at: 'face' },                           // TG-090: the hole's wall; the same click gives the opening (PICK_COPIES)
  MateSet: { fromPoints: 'face', toPoints: 'face' },        // TG-105: a face on the moving part, then the face it goes onto
  BoundaryFill: { at: 'face' },                             // TG-060: a face of each region to keep (the kernel keeps the cell the point lies on; between two, the smaller)
  // Partly-fixed rows (2026-12-09, kernel ops/picked_frames.py)
  SheetMetalFlange: { at: 'face' },                         // TG-073, TG-184: the face the bracket stands on, along its normal
  SplitFace: { planeAt: 'face' },                           // TG-242: a flat face stands for the plane that splits
  ComponentPattern: { holeAt: 'face' },                     // the hole the first part stands in: every like hole gets a copy
  ComponentMirror: { faceAt: 'face' },                      // a flat face stands for the mirror plane
  TrimByPlane: { keepAt: 'face' },                          // TG-246: a click on the part on the side to keep
};
export const constructionPickFor = (cls, port) => CONSTRUCTION_PICKS[short(cls)]?.[port] || null;

// Clicks that land on the middle of the hole, boss or polygon they are in (the viewer's 'centre' snap, as the hole tools use)
const CENTRE_SNAPS = { IsoFastenerSeries: ['at'] };
export const snapsToCentre = (cls, port) => (CENTRE_SNAPS[short(cls)] || []).includes(port);

// Rows that take one click: another click moves it instead of adding a second
const ONE_CLICK = { ...TRADE_ONE_CLICK, FaceDistance: ['fromAt', 'at'], SideCore: ['at'], MouldLifter: ['at'], WallVent: ['at'], LivingHinge: ['at'], PlyDrape: ['at'], TrimExtendMember: ['faceAt'], ScaleSolid: ['about'], ScaleSolids: ['about'], SheetMetalFlange: ['at'], SplitFace: ['planeAt'], TrimByPlane: ['keepAt'], ComponentPattern: ['holeAt'], ComponentMirror: ['faceAt'] };   // the kernel scales about the first point
export const oneClick = (cls, port) => (ONE_CLICK[short(cls)] || []).includes(port);

// The body row a click fills, where a class has more than one Solid row (ModuleForm.BODY_OF_PICK): the body is the one clicked, not a guess
export const CONSTRUCTION_BODIES = {
  ...TRADE_BODIES,
  ReplaceFace: { at: 'solid', targetAt: 'target' },
  NormalProjectProfile: { face: 'solid' },
  NormalProjectCurve: { face: 'solid' },
  TrimExtendMember: { faceAt: 'faceSolid' },
  ComponentPattern: { holeAt: 'holeSolid' }, ComponentMirror: { faceAt: 'faceSolid' },
  SheetMetalFlange: { at: 'onSolid' },                      // TG-073, TG-184
  SplitFace: { planeAt: 'planeSolid' },                     // TG-242: a face of the solid itself is not written (the kernel takes the solid)
};

// A click copied into another row while that row is empty or still holds the last copy: In a hole's one click on the wall, just inside the
// end the head goes in, also names that end (the kernel starts the hole's axis at the end nearest the opening point). TG-090
// Flange (TG-073, TG-184): the face click also places the corner, so one click stands the bracket on the face (the kernel's frame starts there)
const PICK_COPIES = { FastenerInHole: { at: 'opening' }, SheetMetalFlange: { at: 'origin' } };
const firstPick = value => /Pick\([^)]*\)/.exec(String(value ?? ''))?.[0] || '';
// the place of a pick: a copy that was saved points out of its hole (hole_side.py), and is still the copy of the click at the same place
const placeOf = pick => pick.replace(/^Pick\(|\)$/g, '').split(',').slice(0, 3).map(part => part.trim()).join();
export function copiedPick(cls, port, next, previous = {}) {
  const to = PICK_COPIES[short(cls)]?.[port];
  if (!to) return {};
  const now = text(previous[to]);
  const last = firstPick(previous[port]);
  if (now && now !== last && !(last && now.startsWith('Pick(') && placeOf(now) === placeOf(last))) return {};      // typed or clicked on its own: kept
  return { [to]: firstPick(next) };
}

// TG-105 Mate set: each mate is two face clicks, one on the part that moves (fromPoints) and one on the part it goes onto (toPoints). The click's
// body fills the lists the kernel reads by index: the part is added to `parts` (the first click on the fixed part, with no ground yet, makes it
// the ground), its number goes in fromParts / toParts (0 is the ground), and a new mate gets the type coincident, changed in Mate types.
const listOf = value => {
  const raw = text(value);
  if (!raw || raw === '[]') return [];
  const inner = raw.replace(/^\[/, '').replace(/\]$/, '');
  return inner.split(',').map(item => item.trim()).filter(Boolean);
};
const written = items => `[${items.join(', ')}]`;
export function mateSetClick(cls, port, values = {}, body = '') {
  // Belt: the wheel under each click joins the list of wheels
  if (short(cls) === 'BeltDrive' && port === 'at' && body && !listOf(values.pulleys).includes(body)) return { pulleys: written([...listOf(values.pulleys), body]) };
  if (short(cls) !== 'MateSet' || !['fromPoints', 'toPoints'].includes(port) || !body) return null;
  const out = {};
  let ground = text(values.ground), parts = listOf(values.parts);
  if (!ground && port === 'toPoints') { ground = body; out.ground = body; }
  let index = body === ground ? 0 : parts.indexOf(body) + 1;
  if (index === 0 && body !== ground) { parts = [...parts, body]; out.parts = written(parts); index = parts.length; }
  const indexes = port === 'fromPoints' ? 'fromParts' : 'toParts';
  out[indexes] = written([...listOf(values[indexes]), String(index)]);
  if (port === 'fromPoints') {
    let kinds;
    try { kinds = JSON.parse(text(values.kinds) || '[]'); } catch { kinds = null; }
    if (Array.isArray(kinds) && kinds.length < (String(values.fromPoints ?? '').match(/Pick\(/g) || []).length + 1) out.kinds = JSON.stringify([...kinds, 'coincident']);
  }
  return out;
}
// After a click on one side of a mate the panel moves to the other side, so a mate is click, click
const NEXT_PICK = { MateSet: { fromPoints: 'toPoints', toPoints: 'fromPoints' }, EndPlateJoint: { endAt: 'support' }, ClipAngleJoint: { endAt: 'support' } };      // the end of the beam, then the part it is bolted to
export const nextPickAfter = (cls, port) => NEXT_PICK[short(cls)]?.[port] || null;
// Removing a mate's last click also takes its part number out (the lists stay in step)
export const PICK_INDEX_ROWS = { MateSet: { fromPoints: 'fromParts', toPoints: 'toParts' } };
export function droppedIndex(cls, port, values = {}, all = false) {
  const row = PICK_INDEX_ROWS[short(cls)]?.[port];
  return row ? { [row]: all ? '' : written(listOf(values[row]).slice(0, -1)) } : {};
}
// Classes whose clicks fill their own body lists (mateSetClick): the panel's rule "a tool with one Solid row takes the clicked body there" is off
export const fillsOwnBodies = cls => short(cls) === 'MateSet';

// ---- 2. Make it first ------------------------------------------------------------------------------------------------------------------------
// The Sketch output that fills a row of each type (Sketch.mt: lines lists every drawn line, path the first open chain or the outer outline,
// paths every open chain)
export const SKETCH_OUTPUT = { Line: 'lines[0]', 'List<Line>': 'lines', Curve: 'path', 'List<Curve>': 'paths', ClosedProfile: 'profile', Profile: 'profile' };
// Rows that take a sketch's lines or path, given Sketch it now beside them (as a profile row with no sketch has had since HS-08)
const SKETCH_ROWS = {
  Bead: ['path'],                                           // TG-183: the line the bead runs along
  StructuralMember: ['paths'], CustomStructuralMember: ['paths'],   // TG-279, TG-276: one member per sketch line
  Web: ['paths'],                                           // TG-158: the web's free edge, and its plane with it
  BentTube: ['path'],                                       // TG-144, TG-275: the corners of the tube
  RevolvedRib: ['path'],                                    // TG-040: the rib's edge, drawn on a plane through the axis
  EvolvedSweep: ['outline', 'section'],                     // TG-068: the closed outline and the section on the front plane
  AssemblyCut: ['profile'],                                 // AS-122
  ComponentPattern: ['path'],                               // AS-110: links along a drawn curve
  PatternOnPath: ['path'],                                  // TG-228
  SplitBySurface: ['paths'],                                // TG-241: lines swept along the sketch plane's normal
  ExtrudeSurface: ['curve'],                                // TG-251
  FillSurface: ['curves'],                                  // TG-252: the closed boundary
  PathFlange: ['path'],                                     // TG-191
  GuidedLoft: ['guides'],                                   // TG-215
  NormalProjectCurve: ['curve'],                            // TG-175
};
export const sketchRowFor = (cls, port) => (SKETCH_ROWS[short(cls)] || []).includes(port);
// The plane a row's sketch lies in goes with it, where the class needs that plane (the web's mid-plane; the plane split lines are swept from)
const SKETCH_PLANES = { AssemblyCut: { profile: 'plane' }, Web: { paths: 'plane' }, SplitBySurface: { paths: 'plane' } };

// The bindings a finished sketch gives the row Sketch it now was pressed on (and the plane that goes with it); {} for a row of another kind
export function sketchBindings(cls, row, sketch) {
  const out = SKETCH_OUTPUT[row?.type || ''];
  if (!sketch || !out) return {};
  const plane = SKETCH_PLANES[short(cls)]?.[row.name];
  return { [row.name]: `${sketch}.${out}`, ...(plane ? { [plane]: `${sketch}.plane` } : {}) };
}
// A sketch clicked for such a row (sketch_1.paths): the plane row takes that sketch's plane, as it must lie in it
export function planeWithSketch(cls, port, value) {
  const plane = SKETCH_PLANES[short(cls)]?.[port], owner = /^([A-Za-z_]\w*)\.(paths|path|lines)$/.exec(text(value))?.[1];
  return plane && owner ? { [plane]: `${owner}.plane` } : {};
}

// Leads to another tool: the panel closes, that tool opens, and when it is applied the panel comes back with its result in the row
//   class    the tool to start; output: its output that fills the row; carry: rows of this panel passed to it ({ its row: this row })
//   replace  the other tool does the whole job (a points file is read and fitted by Insert point cloud): the panel does not come back
const JOINT_ORIGIN = { class: 'Geometry.Joints.JointOrigin', label: 'Add joint origin', output: 'solid', carry: { solid: 'self' },
  title: 'Make a joint origin on this part first (click the face or hole it sits on): this panel comes back with it', made: /JointOrigin$/ };
const MAKE_FIRST = {
  OriginJoint: { solid: JOINT_ORIGIN, parent: JOINT_ORIGIN },          // TG-098
  IsoFastenerSeries: { at: { class: 'Geometry.Points.BoltCircle', label: 'Bolt circle first', output: 'points',
    title: 'Place the points round a circle with Bolt circle: this panel comes back with them' } },      // TG-270
  PointCloudSurface: { points: { class: 'Geometry.Surfaces.InsertPointCloud', label: 'From a points file', replace: true,
    title: 'Measured points in a file (.xyz, .csv, .pts, .ply ...): Insert point cloud reads the file and fits the surface through them' } },   // TG-265
};
// The lead for a row, or null: none for the class, or the row already holds what the lead makes
export function makeFirstFor(cls, port, value, suggestions = []) {
  const lead = MAKE_FIRST[short(cls)]?.[port];
  if (!lead) return null;
  const now = text(value);
  if (lead.made) {      // a joint origin's part is what the row needs; any other body still needs its origin made
    const from = suggestions.find(item => item.text === now)?.from || '';
    return lead.made.test(from) ? null : lead;
  }
  return now ? null : lead;
}
// What the started tool opens with: this panel's rows it carries ('self': the row the lead was pressed on)
export function carriedTo(lead, values = {}, port = '') {
  const out = {};
  for (const [to, from] of Object.entries(lead?.carry || {})) { const value = text(values[from === 'self' ? port : from]); if (value) out[to] = value; }
  return out;
}

// ---- Rows shown as steps, and alternatives where one is needed --------------------------------------------------------------------------------
// Rows the panel asks for as steps though the class gives them a default (an empty list): they are the click the tool is used by
const STEP_ROWS = {
  ...TRADE_STEPS,
  ReplaceFace: ['targetAt'], GuidedLoft: ['guides'], TrimExtendMember: ['faceAt'], FillSurface: ['curves'], SplitBySurface: ['surfaces', 'paths'],
  Web: ['paths'], ScaleSolid: ['about'], ScaleSolids: ['about'], SurfaceFiller: ['near'], BentTube: ['path'], RevolvedRib: ['path'],
  EvolvedSweep: ['outline', 'section'], PathFlange: ['path'], ExtrudeSurface: ['curve'], MateSet: ['fromPoints', 'toPoints'],
  SheetMetalFlange: ['at'], SplitFace: ['planeAt'], TrimByPlane: ['keepAt'], ComponentPattern: ['count', 'holeAt', 'points', 'path'], ComponentMirror: ['faceAt', 'hand'],     // partly-fixed rows TG-073/184, TG-242, TG-246
};
// Rows that wait under More: the typed or raw form a click or a sketch replaces
const MORE_ROWS = { ...TRADE_MORE, MateSet: ['fromParts', 'toParts', 'fromEntities', 'toEntities', 'starts'], FastenerInHole: ['opening'],
  TrimExtendMember: ['faceSolid'], ReplaceFace: ['target'],
  ComponentPattern: ['holeSolid', 'centre', 'from', 'skip'], ComponentMirror: ['faceSolid', 'point', 'nx', 'ny', 'nz'],
  SheetMetalFlange: ['onSolid', 'spin'], SplitFace: ['planeSolid'], TrimByPlane: ['keep'],   // the click fills the body; Trim's click decides the side
  GuidedLoft: ['fit', 'continuity', 'pieces'] };   // TG-215: how the loft is fitted rarely changes; the sections and guides are the steps   // the body of a clicked face: the click fills it
// true: a step; false: under More; null: the panel's own rule
export function constructionStep(cls, port) {
  if ((STEP_ROWS[short(cls)] || []).includes(port)) return true;
  if ((MORE_ROWS[short(cls)] || []).includes(port)) return false;
  return null;
}

// Tools that need one of two or three inputs, none of them required on its own: what to give, said on those rows while none is given
const IN_A_HOLE = [['axisAt', 'axis'], 'Nothing is drawn until a hole is clicked, or an axis line is given under More.'];      // GAP-104: a fastener is not drawn at the origin while no hole is clicked
const ONE_OF = {
  ...TRADE_ONE_OF,
  IsoFastenerStack: IN_A_HOLE, IsoScrew: IN_A_HOLE, IsoHexBolt: IN_A_HOLE, IsoNut: IN_A_HOLE, IsoWasher: IN_A_HOLE,
  ReplaceFace: [['targetAt', 'plane', 'target'], 'Give one of these: click the face to go to, or choose a plane.'],
  SplitBySurface: [['surfaces', 'paths'], 'Give one of these: click the surfaces to cut with, or a sketch of lines (Sketch it now).'],
  FillSurface: [['curves', 'boundary'], 'Give one of these: the boundary curves (a closed sketch, or edges as curves), or boundary points.'],
  ExtrudeSurface: [['curve', 'points'], 'Give one of these: a sketch curve (Sketch it now), or points the spline runs through.'],
  SurfaceFiller: [['near', 'curves', 'surface'], 'Give one of these: click the edge of the hole, or the curves round it.'],
  Web: [['paths', 'points'], 'Give one of these: a sketch of the free edge (Sketch it now), or its points.'],
  TrimExtendMember: [['faceAt', 'plane', 'body'], 'Give one of these: click a flat face, choose a plane, or click the member to butt against.'],
  ComponentMirror: [['faceAt', 'plane', 'nx'], 'Give one of these: click a flat face, choose a plane, or type the direction under More.'],
  BentTube: [['path', 'points'], 'Give one of these: a sketch path (Sketch it now), or the corner points.'],
  RevolvedRib: [['path', 'points'], 'Give one of these: a sketch of the rib edge (Sketch it now), or its points.'],
  PathFlange: [['path', 'points'], 'Give one of these: an open sketch (Sketch it now), or the corner points.'],
  SplitFace: [['planeAt', 'plane', 'tools', 'profiles'], 'Give one of these: click a flat face (its plane cuts), choose a plane, or the bodies or sketches to split along.'],   // TG-242
};
// the pair a class needs one of, when neither is given yet: its first row counts as missing, so the panel opens
// on it and the preview waits (a Tube with no path and no points only showed a preview error)
export function oneOfUnset(cls, values = {}) {
  const [rows] = ONE_OF[short(cls)] || [];
  return rows && oneOfMissing(cls, rows[0], values) ? rows[0] : null;
}
export function oneOfMissing(cls, port, values = {}) {
  const [rows, words] = ONE_OF[short(cls)] || [];
  if (!rows || !rows.includes(port)) return null;
  return rows.some(row => text(values[row]) && text(values[row]) !== '[]') ? null : words;
}
