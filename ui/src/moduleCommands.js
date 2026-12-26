import { TRADE_AXIS_CLASSES } from './tradeTools.js';
import { fractionLength, lengthValue } from './format.js';
import { typedSize } from './typedSizes.js';
import { mateSnapFor } from './mateSnaps.js';
import { isReferenceModule } from './classPresentation.js';
import { framePickText, optionWords } from './plainWords.js';
import { FACE_AT_POINTS, PICK_KINDS, pickKeepsDirectionOf, centreSnapAt } from './insertGuesses.js';
import { constructionPickFor, oneClick, snapsToCentre } from './constructionInputs.js';   // tool guide batch I (2026-12-09)
import { FACE_PLACED_CLASSES, facePlacedLimit } from './clickPlacement.js';   // tool guide batch F (2026-12-09)
// Pure helpers for the module command UI (Features list, context menu, edit form).
// The commands themselves run on the server (mtstudio/studio/studio_commands.py); nothing here edits source.

export const shortClass = cls => {
  const parts = String(cls || '').split('.');
  const last = parts.pop();
  if (!/^Variant_(?:[0-9a-f]{2})+$/.test(last) || !parts.length) return last;
  const bytes = Uint8Array.from(last.slice(8).match(/../g), pair => parseInt(pair, 16));
  return parts.pop() + ' · ' + new TextDecoder().decode(bytes);
};

// The bindings an edit form changed: a changed expression is sent as text, a cleared one as null
// (which removes the binding so the class default applies). Unchanged inputs are not sent at all.
export function changedBindings(original = {}, edited = {}) {
  const changes = {};
  for (const [port, value] of Object.entries(edited)) {
    const before = String(original[port] ?? '').trim(), after = String(value ?? '').trim();
    if (before === after) continue;
    changes[port] = after === '' ? null : after;
  }
  return changes;
}

// A class default that is a plain value (a number with or without a unit, true/false, a quoted word), not a reference or a list.
const LITERAL_DEFAULT = /^(-?\d+(\.\d+)?([eE][-+]?\d+)?(\s*[A-Za-z°%]+(\^?\d)?)?|true|false|"[^"]*")$/;
export const literalDefault = row => (row && !/^List</.test(row.type || '') && LITERAL_DEFAULT.test(String(row.default ?? '').trim()) ? String(row.default).trim() : null);

// Inserting a feature writes each input left empty that has a plain default into the MT, so the code shows the value and the Inspector can edit it
// (Extrude's distance, Fillet's radius, a Hole's diameter): a number you would tune. Two kinds of default are NOT written, because they only mean "standard"
// or "off" and used to bury the line that matters under a dozen more: a choice left at its default (kind "simple", fit "normal") and an optional amount
// left at zero or a flag at false (a slot length of 0 mm). The class applies them as before, and the code view lists them as a dim hint on the module line.
const ZERO_VALUE = /^-?0+(\.0+)?(\s*[A-Za-z°%]+)?$/;
export const isQuietDefault = row => { const value = literalDefault(row); return value !== null && (/^"/.test(value) || value === 'true' || value === 'false' || ZERO_VALUE.test(value)); };
export function defaultBindings(describe, filled = {}) {
  return Object.fromEntries((describe?.parameters || [])
    .filter(row => !String(filled[row.name] ?? '').trim() && literalDefault(row) !== null && !isQuietDefault(row))
    .map(row => [row.name, literalDefault(row)]));
}

// Required inputs that would be left empty (no current binding and no default), by name.
// Inputs of which one of the group must be given although each is optional on its own: a sweep follows a path OR the edges of a solid.
// The first is what the guide asks for, so the dialog stops there, not on Twist (sketch pass 8)
const ONE_OF = [['path', 'pathSolid']];
export function missingRequired(describe, edited = {}) {
  const rows = describe?.parameters || [], filled = name => String(edited[name] ?? '').trim() !== '';
  const named = rows.filter(row => row.required && !row.default && !filled(row.name) && ![].concat(row.unless || []).some(filled)).map(row => row.name);
  for (const group of ONE_OF) {
    const present = group.filter(name => rows.some(row => row.name === name && !row.required && !row.default));
    if (present.length === group.length && !group.some(filled)) named.push(group[0]);
  }
  return named;
}

// The server asks for bypass when other modules read the one being suppressed.
export const needsBypass = message => /bypass: true/.test(String(message || ''));

// The Delete dialog from the dry run (module.delete_plan), one for every place that deletes a feature (the Browser, the History strip and the 3D
// view's menus all come through the Browser's act). A feature in the middle of the history goes on its own when it can (bridge, 2026-12-09):
// the next feature works on what it worked on, as in SolidWorks, Fusion or Onshape; deleting what reads it too stays the second answer.
// Returns { title, message, confirmLabel, danger, params, alternative: { label, params } | null, check }; params null: the answer only closes.
// check: { label, checked } when the main answer leaves modules only it used (plan.absorbed: its sketch, a union's tool body): ticked, as
// SolidWorks' "Also delete absorbed features"; the main answer then sends absorbed: true (deleteParams).
const listed = names => (names.length < 3 ? names.join(' and ') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`);
// The main answer's command parameters, with absorbed: true when the tick box is ticked.
export const deleteParams = (ask, ticked) => (ask?.params ? { ...ask.params, ...(ask.check && ticked ? { absorbed: true } : {}) } : null);
export function deleteDialog(plan = {}, name = plan.module || '') {
  const readers = (plan.dependants || []).map(row => row.name);
  const outputs = (plan.outputs || []).length;
  const back = plan.handed_back || [];   // the last feature: the model's output goes back to the result it read (2026-12-09)
  const goes = back.length ? ` The model's output goes back to ${back.join(', ')}.` : outputs ? ` ${outputs} model output${outputs === 1 ? '' : 's'} go${outputs === 1 ? 'es' : ''} with it.` : '';
  const links = plan.links_kept || [], stays = links.length ? ` ${listed(links.map(row => row.name).filter((item, at, all) => all.indexOf(item) === at))} followed it and ${links.length === 1 ? 'keeps its place' : 'keep their places'} as a fixed copy.` : '';
  const lastOutput = (plan.blocked || '').includes('last output');
  const bridge = plan.bridge || {};
  const absorbed = (plan.absorbed || []).map(row => row.name);
  const check = absorbed.length ? { label: `Also delete ${listed(absorbed)} (only ${name} used ${absorbed.length === 1 ? 'it' : 'them'})`, checked: true } : null;
  const cascade = readers.length && !lastOutput ? { label: `Delete ${readers.length + 1} modules`, params: { name, cascade: true } } : null;
  if (readers.length && bridge.possible) {
    const rewires = bridge.rewires || [];
    const modules = [...new Set(rewires.filter(row => row.reader !== '(model output)').map(row => row.reader))];
    const who = [...modules, ...(rewires.some(row => row.reader === '(model output)') ? ['the model output'] : [])];
    const onto = [...new Set(rewires.map(row => row.to))];
    return { title: `Delete ${name}?`, danger: true, confirmLabel: `Delete ${name}`, params: { name, bridge: true },
      message: `${listed(who)} ${who.length === 1 ? 'works' : 'work'} on ${listed(onto)} instead, as ${name} did.`
        + (cascade ? ` Or delete ${listed(readers)} with it (${readers.length + 1} modules).` : '') + ' Undo brings it back.',
      alternative: cascade, check };
  }
  const why = readers.length && bridge.reason ? ` ${name} cannot go on its own: ${bridge.reason}.` : '';
  if (cascade) return { title: `Delete ${name}?`, danger: true, confirmLabel: cascade.label, params: cascade.params, alternative: null,
    message: `${listed(readers)} read${readers.length === 1 ? 's' : ''} ${name}, so ${readers.length === 1 ? 'it goes' : 'they go'} with it.${why}${goes}${stays} Undo brings them back.` };
  if (readers.length) return { title: `Cannot delete ${name}`, confirmLabel: 'OK', danger: false, params: null, alternative: null,
    message: `${listed(readers)} read${readers.length === 1 ? 's' : ''} it, and deleting them all would take the model's last output.${why} Make another module the output first.` };
  return { title: `Delete ${name}?`, danger: true, confirmLabel: 'Delete', params: { name }, alternative: null, check,
    message: `The module and its inputs are removed from the MT draft.${goes}${stays} Undo brings them back.` };
}

// Menu entries for one module row; a suppressed module can only be restored, renamed or deleted.
export function moduleMenu(module) {
  if (module.suppressed) return [{ id: 'unsuppress', label: 'Unsuppress' }, { id: 'rename', label: 'Rename…' }, { id: 'delete', label: 'Delete', danger: true }];
  if (module.class === 'Geometry.Sketches.Sketch') return [{ id: 'editSketch', label: 'Edit sketch…' }, { id: 'edit', label: 'Edit values…' }, { id: 'rename', label: 'Rename…' }, { id: 'suppress', label: 'Suppress' }, { id: 'delete', label: 'Delete', danger: true }];
  return [{ id: 'edit', label: 'Edit…' }, { id: 'rename', label: 'Rename…' }, { id: 'suppress', label: 'Suppress' }, { id: 'delete', label: 'Delete', danger: true }];
}

// Values an input could take: outputs of existing modules (`drilled.solid`) and configuration parameters
// (`inputs.wall`), each with its type so the form can offer only the ones that fit.
// An input with a fixed set of values is a drop-down: a String whose MT declares `domain ["top", "bottom"]` (the server sends `domain.options`),
// or a Boolean. The values are MT expressions, so a string choice is quoted.
export { optionWords };   // plainWords.js (Audit X-004): one reader of MT words for every panel
export function choicesFor(row) {
  // the label in words (Audit AS-003, 2026-12-08): pointOnPlane reads "point on plane"; the value written stays the MT word
  if (row?.domain?.options) return row.domain.options.map(option => ({ value: JSON.stringify(option), label: optionWords(option) }));
  if (row?.type === 'Boolean') return [{ value: 'true', label: 'yes' }, { value: 'false', label: 'no' }];   // the MT writes true and false (Audit X-004)
  return null;
}

// The words a `selector` string takes, by class: it is a comma-separated union (strict drop-down would not fit), so the form offers the words as
// chips that add or remove a word in the quoted list. Edge classes name edges, face classes name faces (the kernel vocabulary).
const EDGE_WORDS = ['all', 'straight', 'circular', 'holes', 'convex', 'concave', 'parallel-x', 'parallel-y', 'parallel-z', 'top', 'bottom'];
// What the less obvious edge words take, shown as a tooltip on the word.
const EDGE_WORD_MEANINGS = { circular: 'every round edge: hole rims and fillet arcs alike', holes: 'the round rims of holes, bores and slot ends (not fillet arcs)',
  convex: 'straight edges at an outside corner', concave: 'straight edges at an inside corner', top: 'edges lying on the top of the part', bottom: 'edges lying on the bottom of the part' };
export const edgeWordMeaning = word => EDGE_WORD_MEANINGS[word] || '';
const FACE_WORDS = ['all', 'planar', 'curved', 'cylindrical', 'top', 'bottom', 'vertical', 'horizontal', 'normal:+x', 'normal:-x', 'normal:+y', 'normal:-y', 'normal:+z', 'normal:-z'];
const SELECTOR_CLASSES = { FilletEdges: EDGE_WORDS, ChamferEdges: EDGE_WORDS, ChamferEdgesTwoDistances: EDGE_WORDS, ChamferEdgesAngle: EDGE_WORDS, FilletEdgesVariable: EDGE_WORDS, PressPullFaces: FACE_WORDS, DeleteFaces: FACE_WORDS, DraftFaces: FACE_WORDS,
  FilletLaw: EDGE_WORDS };   // TG-072: Fillet radius law's edges are clicked or named, as Fillet's: its selector default "all" no longer rounds every edge unasked
// What an `at` list of picks names for a class: 'edge' (Fillet, Chamfer) or 'face' (Press pull, Delete face, Draft), else null. The viewer then lets
// a click land only on that kind, so a click near the edge of a face still names the face, and the pick's direction fits what the kernel looks for.
const EDGE_AT_CLASSES = new Set(['EdgeFlange', 'Hem', 'FilletMultiRadius', 'Rip', 'Tab', 'MiterFlange', 'Jog', 'ContourFlange', 'SweptFlange', 'PathFlange']);   // sheet-metal operations that take the edges named by their at points, with no selector words
// Hands-on HS-13 (2026-12-08): Rip's edges are clicked, as SolidWorks' Rip takes them (its path Line guessed the Z axis); Tab stands on the edge clicked;
// the other flanges (Miter, Jog, Contour, Swept, Path) name their edge by a point on it as Edge flange does, so their rows pick edges too (HS-14 class of bug).
// Sheet forms placed by a click on the sheet's face (live check 2026-12-08: Vent's Centre on sheet showed the raw Pick text while open): a face pick
const SHEET_FACE_AT = ['Dimple', 'Louver', 'Slot', 'Vent', 'Lance', 'Bridge', 'CrossBreak', 'DishedHole', 'FlangedHole', 'FormingDie', 'FormingTool', 'FormingToolCatalogue',
  'SheetGusset', 'CornerTrim', 'Stamp', 'ClosedCorner'];   // Stamp (audit SM-022): the points its punch is pressed at. Corner trim: where each trim goes, clicked where it lies (the kernel cuts at the point, or breaks the outline corner nearest it)
const FACE_AT_CLASSES = new Set(['HoleAtPoints', 'HoleWizard', 'IsoHoleSeries', 'IsoTappedHole', 'IsoTappedHoleSeries', 'ThreadOnFace', 'PointOnFace', 'ShellSolid', 'FilletFullRound',
  'ExtrudeToFace', 'CutToFace', 'OffsetFace', 'ReplaceFace', 'ReshapeFace', 'FaceAppearance', 'SurfaceFinish', 'FaceDistance', 'DatumFeature', 'GeometricTolerance', 'SplitFace', 'AxisNormalToFace', 'LayOnFace', 'WrapOnFace',
  'PlaneFromFace', 'FaceOutline', 'OffsetFaceSurface', 'LipOnRim', 'WallVent', 'LivingHinge', 'SideCore', 'MouldLifter', 'DeleteFacesOpen', 'PlyDrape', ...SHEET_FACE_AT,
  ...FACE_AT_POINTS, ...FACE_PLACED_CLASSES]);   // FACE_PLACED: Boss, Lip ... stand on the face clicked (TG-146..)   // the pipe-end fittings and Port: a click on the end face (insertGuesses.js, TG re-check batch B)   // holes go on a face: a click lands on a face, with its direction.
// Extrude up to a face and the other classes that name a face took edges too: a click near the face's rim sent the edge's tangent (-Z on a vertical edge) as the
// face's direction and the kernel refused it ("does not point the way it did when picked"; browser pass 21 Nov).
// P14 pick inputs named for what they pick, on any class: edges for edgeAt (positions from two edges) and pathAt (a sweep path along body
// edges), faces for upToAt (a hole or a thread up to a face). axisAt / aboutAt (an edge or a round face), bends and along take whatever is
// clicked, with no snap to corners.
const PORT_PICKS = { openingEdges: 'edge', edgeAt: 'edge', pathAt: 'edge', upToAt: 'face', fromAt: 'face' };

// Inputs that name a file in the model library (Import STEP's path, From DXF's path ...), by class and port, with the file types the class reads. The insert panel
// gives them a Browse button: the chosen file is kept in the model's project folder and the field gets its library path; typing a path still works.
// The server takes the same file types (mtstudio/studio/reference_upload.py SUFFIXES).
const GERBER = '.gbr,.ger,.gko,.gm1,.gtl,.gbl,.gts,.gbs,.gto,.gbo';
const IMAGES = '.png,.jpg,.jpeg,.webp,.gif,.svg';
const FILE_PORTS = {
  ImportStep: { path: '.step,.stp' }, ImportStepCopies: { path: '.step,.stp' }, ImportIges: { path: '.igs,.iges' }, ImportBrep: { path: '.brep,.brp' },
  ImportDocument: { path: '.xbf' }, ImportSurfaceFile: { path: '.igs,.iges,.brep,.brp,.step,.stp' }, InsertMesh: { path: '.stl,.obj,.gltf,.glb,.ply,.3mf' },
  InsertPointCloud: { path: '.xyz,.csv,.txt,.pts,.asc,.ply' }, SheetFromDxf: { path: '.dxf,.dwg' }, FitMeshFileSection: { file: '.stl' },
  // a decal's or canvas's picture (TG-020, TG-021): the image file is kept in the project as the other files are, and the artwork names its library path
  SurfaceDecal: { artwork: IMAGES }, FaceCanvas: { artwork: IMAGES }, PicturePlane: { artwork: IMAGES },
  PcbFromGerber: { path: GERBER, drills: '.drl,.xln,.exc,.txt', placement: '.csv,.pos,.txt', copper: GERBER, copperBottom: GERBER, mask: GERBER, maskBottom: GERBER, silk: GERBER, silkBottom: GERBER },
};
export const fileAcceptFor = (className, port) => FILE_PORTS[String(className || '').split('.').pop()]?.[port] || null;
// The tooltip of Browse: a model of the User Library keeps the chosen file in its own project folder; a shipped model (Standard Library) has none and is not written to,
// so the file goes in User Library/Reference files.
export const browseTitle = (sourcePath, accept) => !sourcePath ? 'Open a model first'
  : `Choose a ${String(accept).replaceAll(',', ' ')} file: ${/^User Library\//.test(sourcePath) ? "it is kept in this model's project folder" : 'this model is shipped and read-only, so it is kept in User Library/Reference files'}`;
// Classes whose `at` names a corner of the part: Setback corner rounds the edges that meet at the corner clicked. Its `at` has an empty default, so
// it sat under "More" with no step and no way to click a corner (browser pass 21 Nov).
// Hands-on HS-14 (2026-12-08): Break corner and Corner relief take the base-flange corner nearest each point (the kernel finds it), so a click lands on a corner.
const CORNER_AT_CLASSES = new Set(['FilletSetback', 'BreakCorner', 'CornerRelief']);
const FREE_PICKS = new Set(['axisAt', 'followerAt', 'aboutAt', 'bends', 'along']);
// Point fields of one class that name a face: Surface fillet's atA and atB pick the face of each body and the side the ball rolls on, so a click
// lands on the face where it is clicked (no snap to a corner).
const FILLET_FACES = { atA: 'face', atB: 'face' };
// Face mate's two points name a flat face on each part (tool audit 2026-11-21): a click lands on a face.
const CLASS_PORT_PICKS = { SurfaceFillet: FILLET_FACES, SurfaceFilletSolids: FILLET_FACES, FilletBetweenFaces: FILLET_FACES, GussetAtFaces: { faceA: 'face', faceB: 'face' },
  MateFaces: { fromPoint: 'face', toPoint: 'face' },
  // the one Extrude (Audit PF-001): the face each direction goes up to, and the vertex
  Extrude: { at: 'face', at2: 'face', vertex: 'vertex', vertex2: 'vertex' },
  // Hole Wizard's Positions (Audit PF-006): each further point is a click on a face, as `at` is
  HoleWizard: { positions: 'face' },
  // the weld tools also take the seam edge itself (the corner line between the two parts): a partial weld along that edge
  WeldBeadAtFaces: { faceA: 'face', faceB: 'face', seam: 'edge' }, IntermittentWeldAtFaces: { faceA: 'face', faceB: 'face', seam: 'edge' },
  ...PICK_KINDS };   // Surface intersection, Blend surface: a face of each, one click each (TG-180, TG-083)
// Picks that come as a pair: once the first is clicked the form moves on to the second, though neither is required (a weld takes its two
// faces, or only the seam edge, so the faces became optional and the required-field rule no longer moved faceA on to faceB).
const PICK_PAIRS = { WeldBeadAtFaces: ['faceA', 'faceB'], IntermittentWeldAtFaces: ['faceA', 'faceB'] };
// The weld tools stop at the model's other bodies (a gusset standing in the corner): inserting one fills `avoid` with the model's bodies, the
// Solid outputs no later feature reads, other than the ones welded. The kernel passes over earlier states of the welded parts and other beads.
const AVOID_CLASSES = new Set(['WeldBeadAtFaces', 'IntermittentWeldAtFaces']);
export function avoidBodiesFor(className, suggestions = [], values = {}) {
  if (!AVOID_CLASSES.has(String(className || '').split('.').pop())) return null;
  const welded = new Set([values.solid, values.other].map(text => String(text ?? '').trim()).filter(Boolean));
  const bodies = suggestions.filter(item => item.type === 'Solid' && !item.consumed && !item.text.startsWith('inputs.') && !welded.has(item.text)).map(item => item.text);
  return bodies.length ? `[${bodies.join(', ')}]` : null;
}
// What the viewer lets a click land on: an axis row takes rims, round faces and straight edges, never a flat face (hand-built assembly GAP-105). The hole of a
// fastener or of copies is a rim or a round face only: a screw does not run along an edge (HA-004). `about` of Move copy also takes a flat face, so it is none.
const AXIS_ROWS = new Set(['axisAt', 'followerAt', 'alongAt']), HOLE_AXIS = /^(FastenerPart|IsoFastenerStack|IsoScrew|IsoHexBolt|IsoNut|IsoWasher)$/;
export const pickSortFor = (className, port) => {
  const name = String(className || '').split('.').pop();
  if (port === 'holeAt' || (port === 'axisAt' && HOLE_AXIS.test(name)) || (port === 'at' && (name === 'FastenerInHole' || name === 'AxisThroughRound'))) return 'round';
  return pickOnlyFor(className, port) || (AXIS_ROWS.has(port) ? 'axis' : null);
};
export const pickOnlyFor = (className, port) => {
  if (constructionPickFor(className, port)) return constructionPickFor(className, port);   // tool guide batch I: Remove body, Filler, Replace face ... (constructionInputs.js)
  if (PORT_PICKS[port]) return PORT_PICKS[port];
  const own = CLASS_PORT_PICKS[String(className || '').split('.').pop()];
  if (own && own[port]) return own[port];
  if (port !== 'at' && port !== 'except') return null;
  const name = String(className || '').split('.').pop(), words = SELECTOR_CLASSES[name];
  if (port === 'at' && CORNER_AT_CLASSES.has(name)) return 'vertex';
  if (port === 'at' && FACE_AT_CLASSES.has(name)) return 'face';
  if (port === 'except') return words === EDGE_WORDS ? 'edge' : null;   // edges to leave out (Fillet, Chamfer): clicked like the ones to treat
  return words === EDGE_WORDS || EDGE_AT_CLASSES.has(name) ? 'edge' : words === FACE_WORDS ? 'face' : null;
};
// What a Kind switch (Fillet: Setback corner, Radius law ...) carries over to the new kind: what was typed in a field the new kind also has, except a pick
// that names another sort of thing there. `at` holds a corner for Setback corner, an edge for Radius law, a face for Full round: a leftover corner would narrow
// the Radius law fillet to nothing. An unnamed pick is read as an edge (the Radius law's `at` is points near its edges).
export function carryKindValues(values, fromClass, toClass, toInputs) {
  const names = new Set((toInputs || []).map(input => input.name)), sort = (cls, port) => pickOnlyFor(cls, port) || 'edge';
  const isPick = port => port === 'at' || port === 'except' || Boolean(PORT_PICKS[port]);
  // a word the new kind's list does not have (Constrain's kind "distance" in a Face mate) stays behind
  const known = (port, text) => { const options = (toInputs || []).find(input => input.name === port)?.domain?.options, word = /^"(.*)"$/.exec(String(text).trim())?.[1]; return !options || word === undefined || options.includes(word); };
  const kept = Object.fromEntries(Object.entries(values || {}).filter(([port, text]) => names.has(port) && String(text ?? '').trim() && known(port, text)
    && (!isPick(port) || sort(fromClass, port) === sort(toClass, port))));
  // flip says the opposite on Constrain (on: flush) and on Mate and the joints (on: against): turned over, so the faces stay as they were clicked (GAP-078)
  const constrain = cls => String(cls || '').split('.').pop() === 'Constrain';
  if (names.has('flip') && countPicks(values?.fromPoint) && countPicks(values?.toPoint) && ((constrain(fromClass) && pickSetsFlip(toClass)) || (pickSetsFlip(fromClass) && constrain(toClass)))) {
    if (/^\s*true\s*$/.test(String(values.flip ?? ''))) delete kept.flip; else kept.flip = 'true';
  }
  return kept;
}
// The classes whose `at` points name a sheet edge to flange. While one is being picked the viewer draws an arrow at the snapped edge for the way the
// flange will bend (toward the broad face beside the edge), and none where the kernel would refuse the edge.
const FLANGE_CLASSES = new Set(['EdgeFlange', 'MiterFlange', 'Hem', 'Jog']);
// A plain point field (a Box corner, a line's end) snaps a click near a corner of the model onto that corner. An `at` field does not: it names the face
// or edge clicked (a hole goes where you click on the face, not onto the nearest corner), and the fields that name only faces or edges keep their own rule.
// Point fields that name a face or edge of a part (Constrain's two ends, a joint origin): the pick keeps the way the face or edge points, does not
// snap to corners, and sets the field's `<port minus Point>Entity` choice (fromPoint -> fromEntity) to what was clicked.
// The frame joints (Rigid, Revolute, ... Pin-slot) are picked the same way: a click on a face or edge sets fromEntity / toEntity, and the kernel snaps the
// joint's frame onto it (a flat face's point and normal, a circle's centre and axis). A joint origin's `at` sets its `snap` choice.
const FRAME_JOINT_PICKS = ['fromPoint', 'toPoint'];
// Mate and Mate many take the same picks (tool audit 2026-11-21: a face, hole or edge on each part, not a typed frame).
const FRAME_MATE_CLASSES = ['MateSolid', 'MateSolids', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'UniversalJoint', 'GeneralJoint'];
const DIRECTED_POINTS = { Constrain: ['fromPoint', 'toPoint'], JointOrigin: ['at'], CoordinateSystem: ['at'], OriginJoint: ['fromPoint', 'toPoint'],
  ...Object.fromEntries(FRAME_MATE_CLASSES.map(name => [name, FRAME_JOINT_PICKS])) };
// The mates whose part side and parent side are each one click: the click on the part moves on to the parent's row.
const ONE_CLICK_MATES = new Set([...FRAME_MATE_CLASSES, 'Constrain', 'MateFaces']);
// Whether a picked frame mate's click sets `flip` (two clicked faces then sit against each other, as in a CAD mate, not flush with the part sunk in)
export const pickSetsFlip = className => FRAME_MATE_CLASSES.includes(String(className || '').split('.').pop());
// Whether a click sets axisEnds "picks": with two round picks (a pin's side, a hole, a rim) the kernel then takes the way round from where each was
// clicked (the part's clicked end goes in first, at the parent's clicked opening) instead of from flip, which only turns a round part end for end
export const pickSetsAxisEnds = className => pickSetsFlip(className) || String(className || '').split('.').pop() === 'Constrain';
// Rows only a typed frame uses (the axis of a typed fromPoint / toPoint): a click on a face or hole gives the axis, so they wait under More.
const TYPED_FRAME_ROWS = new Set(['fromNx', 'fromNy', 'fromNz', 'toNx', 'toNy', 'toNz']);
// New component: its origin and placement start at the world origin (the parts stay where they are drawn), so their axes wait there too.
const COMPONENT_FRAME_ROWS = new Set(['nx', 'ny', 'nz', 'atNx', 'atNy', 'atNz', 'angle']);
export const typedFrameRow = (className, port) => (pickSetsFlip(className) && TYPED_FRAME_ROWS.has(port))
  || (String(className || '').split('.').pop() === 'Component' && COMPONENT_FRAME_ROWS.has(port));
const ENTITY_FIELDS = { JointOrigin: { at: 'snap' } };
export const pickKeepsDirection = (className, port) => port === 'at' || pickKeepsDirectionOf(className, port) || (port === 'positions' && /HoleWizard$/.test(String(className || ''))) || Boolean(PORT_PICKS[port]) || FREE_PICKS.has(port) || (DIRECTED_POINTS[String(className || '').split('.').pop()] || []).includes(port);
export const pickEntityField = (className, port) => {
  const name = String(className || '').split('.').pop();
  if (ENTITY_FIELDS[name]?.[port]) return ENTITY_FIELDS[name][port];
  return (DIRECTED_POINTS[name] || []).includes(port) && /Point$/.test(port) ? port.replace(/Point$/, 'Entity') : null;
};
// Audit AS-003 (2026-12-08): a joint's or mate's clicked face is kept as Pick(...) text, and that text was the row (the frame joints have no
// pick-only kind, so their row kept the text box). A clicked row reads as what was clicked and on which part, "Face of cap1", as a CAD mate lists it.
export const framePickRow = (className, port) => Boolean(pickEntityField(className, port)) && !pickOnlyFor(className, port);
export { framePickText };   // in plainWords.js since Audit X-004
// The typed axis of a frame (fromNx ...) is read only when its point is typed: once the point is a click on a face or edge they are left out of the form.
export function typedAxisUnused(className, port, values = {}) {
  if (!pickSetsFlip(className) || !TYPED_FRAME_ROWS.has(port)) return false;
  const side = port.startsWith('from') ? 'from' : 'to';
  return countPicks(values[`${side}Point`]) > 0 && /^"?(face|edge)"?$/.test(String(values[`${side}Entity`] ?? '').trim());
}
// The row title of a field that is picked by clicking. `except` lists what to leave out; the face pair of a face fillet is "First face" and
// "Second face" (found in a browser pass: both rows said "Leave out"); the rest are named for what they take.
// What a picked `at` is for, where "Faces" would not say it: Shell removes the faces picked (they become the openings).
const CLASS_AT_LABELS = { ShellSolid: 'Faces to remove' };
// positions: the Hole Wizard's further points (PF-006); a second row titled "Faces" under the first read as the same pick (live check 2026-12-08)
const PORT_LABELS = { atA: 'First face', atB: 'Second face', edgeAt: 'Edges', pathAt: 'Path edges', upToAt: 'Up to face', positions: 'More positions' };
export const pickLabelFor = (className, port) => {
  const picks = pickOnlyFor(className, port);
  if (!picks) return null;
  if (port === 'except') return 'Leave out';
  if (port === 'at' && CLASS_AT_LABELS[String(className || '').split('.').pop()]) return CLASS_AT_LABELS[String(className || '').split('.').pop()];
  if (PORT_LABELS[port]) return PORT_LABELS[port];
  return picks === 'vertex' ? 'Corners' : `${picks.replace(/^./, char => char.toUpperCase())}s`;
};
// How many clicks a picked field takes: the two faces of a face fillet (and of a surface fillet) take one each, so a second click on the first
// face's row replaces it and the first click moves on to the other face's row, instead of both landing in the first list.
// axisAt names one axis (the kernel reads its first pick): one click, and another click moves it, so a mis-click is not kept as the axis
export const pickLimitFor = (className, port) => {
  const name = String(className || '').split('.').pop();
  return CLASS_PORT_PICKS[name]?.[port] || (ONE_CLICK_MATES.has(name) && FRAME_JOINT_PICKS.includes(port)) || port === 'axisAt' || port === 'followerAt' || oneClick(className, port) || facePlacedLimit(className, port) ? 1 : null;
};
// Tools whose axis is a click (tool guide audit 2026-11-21): the axisAt row is the step (a round face, a circular edge or a straight edge), the
// clicked body fills axisSolid, and the axis Line and axisSolid rows wait under More (an axis line still works when one is given).
// Second round (2026-11-23): every other tool with an axis Line; third round the same day: Perpendicular plane, Spun profile, Place, Rotate joint. Cam's axis Line is camAxis; its follower line is a click on the follower (followerAt, the follower's own axis).
// The output types the 3D view draws as a model output (as studio_commands.SHOWN_TYPES on the server): a surface too, since 2026-11-24.
// One list for every place that asks "can this result be shown?" (the panel's Show in the 3D view, the Browser's show-the-result button).
export const SHOWN_OUTPUT_TYPES = ['Solid', 'List<Solid>', 'Surface'];
export const isShownOutput = output => SHOWN_OUTPUT_TYPES.includes(output?.type);
const AXIS_PICK_CLASSES = new Set([...TRADE_AXIS_CLASSES, 'Cylinder', 'Cone', 'RotateSolid', 'CircularPattern', 'CircularFeaturePattern', 'ComponentPattern',
  'RectBeam', 'Coil', 'RevolveCut', 'FeatureRevolve', 'RevolvedRib', 'RevolveSurface', 'AsBuiltJoint', 'GearCoupling', 'ScrewJoint', 'RackPinion',
  'CamFollower', 'StandardPart', 'IsoFastenerStack', 'IsoScrew', 'IsoHexBolt', 'IsoNut', 'IsoWasher', 'IsoThreadedRod',
  'PerpendicularPlane', 'SpunProfile', 'PlaceSolid', 'PlaceSolids', 'RotateJoint', 'ExtrudeSurface', 'LinearFeaturePattern', 'Torus', 'PlaneOnFace']);   // the last three: direction from an edge (2026-11-24)
const AXIS_LINE_PORT = { CamFollower: 'camAxis' };
// A Cylinder's radius follows the round face or rim clicked for its axis (radius 0 in the kernel): the click sets it, so a pin fits its hole
export const fitsClickedRadius = (className, port) => port === 'axisAt' && String(className || '').split('.').pop() === 'Cylinder';
export const axisPickRole = (className, port) => {
  const name = String(className || '').split('.').pop();
  if (!AXIS_PICK_CLASSES.has(name)) return null;
  if (name === 'CamFollower') return port === 'axisAt' || port === 'followerAt' ? 'step' : port === 'camAxis' || port === 'axisSolid' || port === 'follower' ? 'more' : null;
  return port === 'axisAt' ? 'step' : port === (AXIS_LINE_PORT[name] || 'axis') || port === 'axisSolid' ? 'more' : null;
};
// The next field to fill once `port` holds its picks: the first other required point field with nothing picked yet, after it in the form's order.
export function nextPickField(rows, values, port, className) {
  const list = rows || [], from = list.findIndex(row => row.name === port);
  const pair = PICK_PAIRS[String(className || '').split('.').pop()];
  if (pair?.includes(port)) {      // the other half of a pair of picks, while it is empty
    const other = list.find(row => pair.includes(row.name) && row.name !== port && !String(values?.[row.name] ?? '').trim());
    if (other) return other;
  }
  return list.slice(from + 1).concat(list.slice(0, Math.max(from, 0))).find(row => row.name !== port && row.required && ![].concat(row.unless || []).some(name => String(values?.[name] ?? '').trim()) && pointFieldKind(row.type) && !String(values?.[row.name] ?? '').trim()) || null;
}
const HOLE_CLASSES = new Set(['HoleAtPoints', 'HoleWizard', 'IsoHoleSeries', 'IsoTappedHole', 'IsoTappedHoleSeries', 'HoleSolid']);   // HoleSolid: its face click (TG-117)
export const pickSnapFor = (className, port) => mateSnapFor(className, port) || (snapsToCentre(className, port) || ((port === 'at' || (port === 'positions' && /HoleWizard$/.test(String(className)))) && HOLE_CLASSES.has(String(className).split('.').pop())) || centreSnapAt(className, port) ? 'centre' : pickOnlyFor(className, port) === 'vertex' ? 'vertex' : port === 'at' || pickOnlyFor(className, port) || pickKeepsDirection(className, port) ? null : 'vertex');
export const pickArrowFor = (className, port) => (port === 'at' && FLANGE_CLASSES.has(String(className || '').split('.').pop()) ? 'flange' : null);
// Audit SM-003 (2026-12-08): the bend arrow left at the last flange edge clicked is a button: a click on it turns `flip` over (the flange bends toward
// the other face). Only the classes with a flip input: Miter flange and Jog bend toward the face the edge is picked on and have none. Hem has one
// since audit SM-019 (2026-12-08: SolidWorks' reverse direction).
const FLIP_ARROW_CLASSES = new Set(['EdgeFlange', 'Hem']);
export const flipArrowFor = className => FLIP_ARROW_CLASSES.has(String(className || '').split('.').pop());
export const flippedText = text => (/^\s*true\s*$/i.test(String(text ?? '')) ? 'false' : 'true');

// Features that grow out of a plane along its normal by a length: while one is being made the 3D view draws an arrow from the plane the way it will grow.
// `signed` is true when a negative length reverses it (Extrude); the others always go along the normal.
const DIRECTION_CLASSES = {
  // the depth is never negative: Reverse turns it (Audit PF-001); Direction 2 (end2, distance2) and a mid plane show a second arrow the other way (PF-032)
  Extrude: { plane: 'plane', length: 'distance', signed: true, reverse: 'flip', end: 'end', length2: 'distance2', end2: 'end2' },
  ExtrudeClosedProfile: { plane: 'plane', length: 'distance', signed: true }, ExtrudedProfile: { plane: 'plane', length: 'distance', signed: true },
  Rib: { plane: 'plane', length: 'depth', signed: false }, BaseFlange: { plane: 'plane', length: 'thickness', signed: false }, Emboss: { plane: 'plane', length: 'height', signed: false },
};
export const directionHintFor = className => DIRECTION_CLASSES[String(className || '').split('.').pop()] || null;
const valuePart = text => String(text ?? '').replace(/^\s*#?[A-Za-z_]\w*\s*=(?!=)/, '').trim();   // "thickness = 15 mm" is 15 mm, kept as a size
// -1 for a length typed as a negative number or named by a parameter whose value is negative, else 1.
export function lengthSign(text, parameters = []) {
  let value = valuePart(text);
  const named = /^(?:inputs\.)?([A-Za-z_]\w*)$/.exec(value);
  if (named) { const row = parameters.find(item => item.name === named[1]); if (row?.default != null) value = String(row.default).trim(); }
  return /^-/.test(value) ? -1 : 1;
}
// A length typed as one literal ("40 mm", "-0.04 m", a bare number in `units`) or named by a parameter with such a default, in metres; null when it is an expression.
export function lengthMetres(text, parameters = [], units = 'm') {
  let value = valuePart(text);
  const named = /^(?:inputs\.)?([A-Za-z_]\w*)$/.exec(value);
  if (named) { const row = parameters.find(item => item.name === named[1]); if (row?.default != null) value = String(row.default).trim(); }
  const match = /^(-?\d+(?:\.\d+)?(?:e-?\d+)?)\s*(mm|cm|m|in|ft)?$/i.exec(value);
  return match ? parseFloat(match[1]) * LENGTH_IN_M[(match[2] || units).toLowerCase()] : null;
}
// Metres written as a literal in `units` with `decimals` decimals ("40 mm").
export const lengthText = (metres, units = 'm', decimals = 2) => lengthValue(metres, { units, decimals });      // the one formatter (format.js, audit X-002)
// Tools whose size is also a handle in the 3D view (a ring to drag): the field it sets, and where it sits: at the last edge or face clicked, or on top of the model.
const VALUE_HANDLES = { FilletEdges: { field: 'radius', anchor: 'pick' }, ChamferEdges: { field: 'distance', anchor: 'pick' }, ChamferEdgesTwoDistances: { field: 'distance', anchor: 'pick' }, ChamferEdgesAngle: { field: 'distance', anchor: 'pick' }, FilletEdgesVariable: { field: 'radius', anchor: 'pick' }, PressPullFaces: { field: 'distance', anchor: 'pick', along: 'normal' }, ShellSolid: { field: 'thickness', anchor: 'model' }, RevolveProfile: { field: 'angle', anchor: 'model', unit: 'deg', min: 1, max: 360 } };
// More handles (F-h): a hole's depth runs into the face along its normal, a revolve cut and a circular pattern have an angle, a pattern has a count and a spacing, a sweep a twist.
// A class with two sizes lists both; the handle follows the field being edited (the first is the one shown until another is opened).
const FLANGE_LENGTH_HANDLE = { field: 'length', anchor: 'pick', along: 'flange', min: 0.0001 };   // along: an arrow along the built flange (SM-003 round 3, flangeHandle.js)
const ANGLE_HANDLE = { field: 'angle', anchor: 'model', unit: 'deg', min: 1, max: 360 }, COUNT_HANDLE = { field: 'count', anchor: 'model', unit: 'count', min: 1, max: 512 };
Object.assign(VALUE_HANDLES, {
  HoleAtPoints: { field: 'depth', anchor: 'pick', along: 'normal', invert: true, min: 0 }, HoleWizard: { field: 'depth', anchor: 'pick', along: 'normal', invert: true, min: 0 },
  RevolveCut: ANGLE_HANDLE,
  // tool guide TG-219 (2026-12-09): the spacing is the Direction row's arrow (PlacementRows.jsx), which turns with the way chosen; these two show
  // only while their own row is open, so they do not take the arrow's place (the view has one handle)
  LinearPattern: [{ field: 'dx', anchor: 'model', along: 'fixed', direction: [1, 0, 0], activeOnly: true }, { ...COUNT_HANDLE, activeOnly: true }],
  LinearFeaturePattern: [{ field: 'spacing', anchor: 'model', along: 'fixed', directionFields: ['nx', 'ny', 'nz'] }, COUNT_HANDLE],
  // an extruded surface: its length is an arrow from the start of the curve, along the way it is swept (read back from the kernel: sweep in the trace)
  ExtrudeSurface: { field: 'length', anchor: 'sweep', along: 'fixed', directionFields: ['dx', 'dy', 'dz'], min: 0 },
  CircularPattern: [COUNT_HANDLE, ANGLE_HANDLE], CircularFeaturePattern: [COUNT_HANDLE, ANGLE_HANDLE],
  // A sweep: the twist where it starts, the turn over the whole path, and how much the end section is scaled (a ratio: dragged by factors, 1 keeps the size).
  // A loft: how far the skin leaves each end section along its tangent (an arrow from the section centre, into the loft; the end shown follows the field being edited).
  LoftOptions: [{ field: 'startTangent', anchor: 'section', end: 'start', min: 0 }, { field: 'endTangent', anchor: 'section', end: 'end', min: 0 }],
  Sweep: [{ field: 'twist', anchor: 'model', unit: 'deg', min: -360, max: 360 }, { field: 'endTwist', anchor: 'model', unit: 'deg', min: -3600, max: 3600 }, { field: 'endScale', anchor: 'model', unit: 'scale', min: 0.01, max: 100 }],
  // Audit SM-003 (2026-12-08): a flange's length is dragged at the last edge clicked, as a fillet's radius is (a jog also has its step height).
  // The least is the class's own domain floor (0.1 mm), so a drag never writes a length the kernel refuses.
  EdgeFlange: FLANGE_LENGTH_HANDLE, MiterFlange: FLANGE_LENGTH_HANDLE, Hem: FLANGE_LENGTH_HANDLE,
  Jog: [FLANGE_LENGTH_HANDLE, { field: 'height', anchor: 'pick', along: 'flange', min: 0.0001 }],
  // Audit PF-032 (2026-12-08): angle handles for a revolve (both directions) and a draft. Extrude's draft angles show only while their box is
  // being edited (`activeOnly`), so the growth arrow stays the extrude's handle the rest of the time.
  RevolveProfile: [ANGLE_HANDLE, { field: 'angle2', anchor: 'model', unit: 'deg', min: 0, max: 360 }],
  RevolveSurface: [ANGLE_HANDLE, { field: 'angle2', anchor: 'model', unit: 'deg', min: 0, max: 360 }],
  DraftFaces: { field: 'angle', anchor: 'pick', unit: 'deg', min: -89, max: 89 },
  Extrude: [{ field: 'draft', anchor: 'model', unit: 'deg', min: -89, max: 89, activeOnly: true }, { field: 'draft2', anchor: 'model', unit: 'deg', min: -89, max: 89, activeOnly: true }],
  // Tool guide TG-109 (2026-12-09): Place and Place many turn by a drag round an arc about the hinge (arcHandle.js), while the angle row is open;
  // the rest of the time the Direction row's arrow is the view's handle
  PlaceSolid: { field: 'angle', anchor: 'hinge', unit: 'deg', min: -360, max: 360, activeOnly: true },
  PlaceSolids: { field: 'angle', anchor: 'hinge', unit: 'deg', min: -360, max: 360, activeOnly: true },
});
// placeAngle (a part placed by its own bindings, audit AS-014) turns about the vertical axis through the origin, as PlaceSolid's angle with no
// hinge does: the same arc and ring, on any class whose panel shows the place rows (placeBindings.js withPlaceRows), while its row is open
export const PLACE_ANGLE_HANDLE = Object.freeze({ field: 'placeAngle', anchor: 'hinge', hinge: 'origin', unit: 'deg', min: -360, max: 360, activeOnly: true });
// placeDx, placeDy, placeDz (2026-12-09): an arrow along the world axis, from where the part's origin is with that one value at 0 to where it is
// (placeBindings.js placeArrowAnchor), dragged like a linear pattern's step; the Insert panel's Component placement box uses the same handles
export const PLACE_MOVE_HANDLES = Object.freeze(Object.fromEntries([['placeDx', [1, 0, 0]], ['placeDy', [0, 1, 0]], ['placeDz', [0, 0, 1]]]
  .map(([field, direction]) => [field, Object.freeze({ field, anchor: 'place', along: 'fixed', direction, activeOnly: true })])));
export function valueHandleFor(className, active = '') {
  if (active === 'placeAngle') return PLACE_ANGLE_HANDLE;
  if (Object.hasOwn(PLACE_MOVE_HANDLES, active)) return PLACE_MOVE_HANDLES[active];
  const found = VALUE_HANDLES[String(className || '').split('.').pop()];
  if (!Array.isArray(found)) return found && (!found.activeOnly || found.field === active) ? found : null;
  return found.find(item => item.field === active) || found.find(item => !item.activeOnly) || null;
}
// The last point clicked in a field of picks, [x, y, z] in metres, or null.
// A coordinate of a pick as written: plain metres (`0.02`, what a click sends) or with a unit (`20 mm`, how the file stores it); in metres.
const PICK_UNIT_M = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
const PICK_NUMBER = String.raw`(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?:\s*(mm|cm|m|in|ft)\b)?`;
const pickMetres = (value, unit) => Number(value) * (unit ? PICK_UNIT_M[unit] : 1);
export function lastPick(text) {
  const pattern = new RegExp(String.raw`Pick\(\s*` + Array(3).fill(PICK_NUMBER).join(String.raw`\s*,\s*`), 'gi');
  const all = [...String(text ?? '').matchAll(pattern)];
  if (!all.length) return null;
  const found = all.at(-1);
  return [pickMetres(found[1], found[2]), pickMetres(found[3], found[4]), pickMetres(found[5], found[6])];
}
export const selectorWords = (className, port) => (port === 'selector' ? SELECTOR_CLASSES[String(className || '').split('.').pop()] || null : null);
// The words in a selector field's text: "top, vertical" (quoted) -> ['top', 'vertical']; an expression that is not a plain quoted string -> null.
export function wordsIn(text) {
  const value = String(text ?? '').trim();
  if (!value) return [];
  const match = value.match(/^"([^"]*)"$/);
  return match ? match[1].split(',').map(word => word.trim()).filter(Boolean) : null;
}
// The field text after a word is added or removed; null when the field holds an expression that cannot be edited this way.
export function toggleWord(text, word) {
  const words = wordsIn(text);
  if (words === null) return null;
  const next = words.includes(word) ? words.filter(item => item !== word) : [...words, word];
  return next.length ? JSON.stringify(next.join(', ')) : '';
}

// A point field can be filled by clicking an edge or face in the 3D view: the click is written as `Pick(x, y, z)` (metres), which the server turns
// into a PointXYZ module. A Point field takes one pick, a List<Point> field adds each pick to its list.
export const pointFieldKind = type => (type === 'List<Point>' ? 'list' : type === 'Point' ? 'single' : null);
// A pick that names a face or edge (the `at` field) also carries the direction there, a face's normal or an edge's tangent, so the kernel can
// tell which of several faces or edges that meet at the point was clicked: Pick(x, y, z, dx, dy, dz).
export const pickToken = (point, direction) => `Pick(${[...point.map(value => Number(value).toFixed(6)), ...(direction ? direction.map(value => Number(value).toFixed(4)) : [])].map(value => String(Number(value))).join(', ')})`;
// How many picks a field holds, and the field text without its last one (empty when none is left): the Remove last and Clear buttons beside a field of clicked edges.
export const countPicks = text => (String(text ?? '').match(/Pick\(/g) || []).length;
export function dropLastPick(text) {
  const value = String(text ?? ''), at = value.lastIndexOf('Pick(');
  if (at < 0) return value;
  const rest = value.slice(0, at).replace(/,\s*$/, '').trimEnd();
  return rest === '[' || rest === '' ? '' : `${rest}]`;
}
export function addPick(text, type, point, direction) {
  const token = pickToken(point, direction), kind = pointFieldKind(type), current = String(text ?? '').trim();
  if (kind === 'single') return token;
  if (kind !== 'list') return null;
  if (!current || current === '[]') return `[${token}]`;
  if (current.startsWith('[') && current.endsWith(']')) return `${current.slice(0, -1).trimEnd()}, ${token}]`;
  return null;   // the field holds an expression (a list from another module): picking would overwrite it
}

// The picks in an `at` field when the whole field is a list of directed picks, [Pick(x, y, z, dx, dy, dz), ...]: [{ point, direction }] in metres;
// null when it holds anything else (an expression from another module, a plain point, a pick without a direction), or nothing.
export function parseDirectedPicks(text) {
  const value = String(text ?? '').trim();
  if (!value.startsWith('[') || !value.endsWith(']')) return null;
  const parts = value.slice(1, -1).split(/(?<=\))\s*,\s*(?=Pick\()/);
  const plain = String.raw`(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)`;
  const one = new RegExp(String.raw`^Pick\(\s*` + [PICK_NUMBER, PICK_NUMBER, PICK_NUMBER, plain, plain, plain].join(String.raw`\s*,\s*`) + String.raw`\s*(?:,\s*"([^"]*)"\s*)?\)$`);      // the last: the name of the face or edge (audit SK-125)
  const picks = [];
  for (const part of parts) {
    const found = one.exec(part.trim());
    if (!found) return null;
    picks.push({ point: [pickMetres(found[1], found[2]), pickMetres(found[3], found[4]), pickMetres(found[5], found[6])], direction: [Number(found[7]), Number(found[8]), Number(found[9])], ...(found[10] ? { name: found[10] } : {}) });
  }
  return picks.length ? picks : null;
}

// Edit one clicked position without losing its face normal or the other holes.
export function moveDirectedPick(text, index, axis, metres) {
  const picks = parseDirectedPicks(text);
  if (!picks?.[index] || !Number.isInteger(axis) || axis < 0 || axis > 2 || !Number.isFinite(metres)) return null;
  picks[index].point[axis] = metres;
  delete picks[index].name;      // another place: the server names what is there
  return `[${picks.map(pick => pick.name ? `${pickToken(pick.point, pick.direction).slice(0, -1)}, "${pick.name}")` : pickToken(pick.point, pick.direction)).join(', ')}]`;
}

export function materialExpression(text, original) {
  const value = String(text ?? '').trim();
  // Existing bindings may refer to a configuration value. Opening the name
  // picker and editing another field must not turn that reference into a name.
  if (original !== undefined && value === String(original).trim()) return value;
  return !value || value.startsWith('"') ? value : JSON.stringify(value);
}

// The built-in origin the Browser lists: the point O, the axes and the planes. They are offered for every model, built or not;
// the server adds the module behind one the first time it is used (see resolve_origin in studio_commands.py). They come first so a
// model's own point, line or plane is preferred when a field is filled in for you, and the last of each type is the usual one (Z, XY).
export const ORIGIN_CHOICES = [
  { text: 'Origin.O', type: 'Point', note: 'origin point' },
  { text: 'Origin.X', type: 'Line', note: 'X axis' }, { text: 'Origin.Y', type: 'Line', note: 'Y axis' }, { text: 'Origin.Z', type: 'Line', note: 'Z axis' },
  { text: 'Origin.YZ', type: 'Plane', note: 'YZ plane (side)' }, { text: 'Origin.XZ', type: 'Plane', note: 'XZ plane (front)' }, { text: 'Origin.XY', type: 'Plane', note: 'XY plane (top)' },
];

// A short name typed for an origin item, as the reference it becomes (hand build item 33: "XY" in Offset plane gave "Unknown MT symbol XY"):
// XY, YZ, XZ (either order, "XY plane", "origin xy") for a Plane, X, Y, Z ("Z axis") for a Line, O ("origin") for a Point. Anything else
// comes back unchanged.
export function originAlias(text, type) {
  const raw = String(text ?? '').trim(), plain = raw.toLowerCase().replace(/^origin[.\s]*/, '').replace(/\s*(plane|axis|point)$/, '');
  if (type === 'Plane') {
    const pair = { xy: 'XY', yx: 'XY', yz: 'YZ', zy: 'YZ', xz: 'XZ', zx: 'XZ' }[plain];
    if (pair) return `Origin.${pair}`;
  } else if (type === 'Line' && /^[xyz]$/.test(plain)) return `Origin.${plain.toUpperCase()}`;
  else if (type === 'Point' && (plain === 'o' || /^origin$/i.test(raw))) return 'Origin.O';
  return text;
}

// An Explode (one part) result names the part it moved, so Explode trail fills both of its rows from one click on the exploded part (TG-102)
// The steps that only move a part (a mate, a joint, a placement): what they give is that part, so the panels name the part and not the step (GAP-077)
const MOVES_ONE = /^Geometry\.(?:Assembly\.MateSolid|Joints\.(?!MateSet)\w+|Operations\.(?:TranslateSolid|RotateSolid|PlaceSolid|AlignSolid))$/;
export function partMoved(module, byName, seen = new Set()) {
  if (!module || seen.has(module.name) || !MOVES_ONE.test(module.class || '')) return null;
  seen.add(module.name);
  const owner = /^([A-Za-z_]\w*)\.\w+$/.exec(String(module.bindings?.solid ?? '').trim())?.[1];
  return owner ? partMoved(byName.get(owner), byName, seen) || owner : null;
}
const explodedFrom = (module, output) => (/(?:^|\.)ExplodeSolid$/.test(module.class) && output.type === 'Solid' && /^[A-Za-z_]\w*\.[A-Za-z_]\w*$/.test(String(module.bindings?.solid ?? '').trim()) ? String(module.bindings.solid).trim() : null);
// The points, lines and driven sizes a sketch gives by name (layout.points.pivot, gap audit SK-127 and SK-128). Their type has `named:` in front, so
// only a panel's list offers them: nothing fills a field with one by itself.
export function sketchNames(module) {
  if (!/(?:^|\.)Sketch(?:3D)?$/.test(module.class || '')) return [];
  const space = /3D$/.test(module.class);      // a 3D sketch gives its driven sizes only
  const rows = [...String(module.bindings?.entities ?? '').matchAll(/"(point|line|ref)\s+([^"]+)"/g)].map(([, word, rest]) => {
    const name = word === 'ref' ? /\sname:([A-Za-z_]\w*)/.exec(rest)?.[1] : /^([A-Za-z_]\w*)(?=\s)/.exec(rest)?.[1];
    if (!name || space && word !== 'ref') return null;
    const angle = word === 'ref' && /^(?:angle|corner|anglepts|arcangle|doubleangle)\b/.test(rest);
    return word === 'ref' ? { text: `${module.name}.sizes.${name}`, type: angle ? 'named:Angle' : 'named:Length', from: module.class }
      : { text: `${module.name}.${word}s.${name}`, type: word === 'point' ? 'named:Point' : 'named:Line', from: module.class };
  }).filter(Boolean);
  return rows.slice(0, 200);
}
export function suggestionsFor(modules = [], catalog = [], parameters = []) {
  const outputs = new Map(catalog.map(row => [row.class, row.outputs]));
  // a class outside the ribbon's catalog (a part of the user's project inserted into an assembly): module.list sends its outputs with it
  for (const module of modules) if (module.class && module.outputs && !outputs.has(module.class)) outputs.set(module.class, module.outputs);
  // x_axis_end and its kin are the far ends of the axes made for Origin.X/Y/Z; they are not points anyone means to pick
  const live = modules.filter(module => !module.suppressed && module.class);
  const byName = new Map(live.map(module => [module.name, module])), carries = new Map(live.map(module => [module.name, partMoved(module, byName)]));
  // `name.port` texts that another module's binding reads, with the types that reader makes: a solid already used by a later feature that makes a
  // solid is consumed. A plane taken from one of its faces, or a measurement, only looks at it (the server tells the same way: _consumed_results),
  // so the body stays the one a following Extrude merges into.
  const read = new Map();
  for (const module of live) {
    if (/Hardware\.(FastenerInHole|FastenersInHoles|CompressionSpring)$/.test(module.class)) continue;   // a screw only looks at the part it goes into: the server leaves it drawn too
    const made = new Set((outputs.get(module.class) || []).map(output => output.type));
    for (const text of Object.values(module.bindings || {})) for (const found of String(text).matchAll(/(?<![\w.])([A-Za-z_]\w*\.[A-Za-z_]\w*)\b/g)) read.set(found[1], new Set([...(read.get(found[1]) || []), ...made]));
  }
  // Only a solid is passed over by readers that make something else (a plane from a face, a measurement); a sketch or profile read by an Extrude is used up
  // all the same, so the Cut after it takes the new sketch and not the one the body was made from.
  const isConsumed = (readers, type) => Boolean(readers) && (!/Solid/.test(type || '') || readers.has(type));
  // modules whose solid is a flat pattern or made from one (the tray demo moves its flat pattern aside with a TranslateSolid): a sheet-metal
  // feature is not meant to go into those
  const flat = new Set(live.filter(module => /SheetMetal\.(FlatPattern|Unfold)$/.test(module.class)).map(module => module.name));
  for (let again = true; again;) {
    again = false;
    for (const module of live) {
      if (flat.has(module.name) || !(outputs.get(module.class) || []).some(output => /Solid/.test(output.type))) continue;
      if (Object.values(module.bindings || {}).some(text => [...String(text).matchAll(/(?<![\w.])([A-Za-z_]\w*)\.[A-Za-z_]\w*/g)].some(found => flat.has(found[1])))) { flat.add(module.name); again = true; }
    }
  }
  const fromModules = live.filter(module => !/^[xyz]_axis_end$/.test(module.name)).flatMap(module =>
    (outputs.get(module.class) || []).map(output => ({ text: `${module.name}.${output.name}`, type: output.type, from: module.class, ...(output.type === 'Solid' && carries.get(module.name) ? { part: carries.get(module.name) } : null), ...(flat.has(module.name) ? { flat: true } : null), ...(explodedFrom(module, output) ? { explodes: explodedFrom(module, output) } : null), ...(isConsumed(read.get(`${module.name}.${output.name}`), output.type) ? { consumed: true } : null) })));
  return [...ORIGIN_CHOICES, ...fromModules, ...live.flatMap(sketchNames), ...parameters.map(parameter => ({ text: `inputs.${parameter.name}`, type: parameter.type, ...(parameter.default !== undefined ? { value: parameter.default } : {}) }))];
}

// A click in the 3D view named this module; the value for the field being filled: its output of the field's type. A list field (Union's
// Tools, List<Solid>) takes the module's output of the item type, added to the list the field holds (`current`) when there is one:
// [boss.solid] then [boss.solid, rib.solid]. A module already in the list is not added twice.
export function pickedValue(moduleName, type, suggestions = [], current = '') {
  const item = /^List<(.+)>$/.exec(type || '')?.[1];
  const found = suggestions.find(row => row.text.startsWith(`${moduleName}.`) && (!type || row.type === (item || type)))?.text || null;
  if (!item || !found) return found;
  const text = String(current ?? '').trim();
  if (!text || text === '[]') return `[${found}]`;
  if (!text.startsWith('[') || !text.endsWith(']')) return `[${found}]`;   // an expression (another module's list): a click starts a list of picks
  const listed = text.slice(1, -1).split(',').map(part => part.trim()).filter(Boolean);
  return listed.includes(found) ? text : `[${[...listed, found].join(', ')}]`;
}

// "module.edit {"name":"tray"}" typed into the palette: the command id and its JSON parameters, or null.
export function parseRawCommand(text) {
  const match = /^\s*([a-z]+(?:\.[a-z_]+)+)\s*(\{[\s\S]*\})?\s*$/.exec(String(text || ''));
  if (!match) return null;
  try { return { command: match[1], params: match[2] ? JSON.parse(match[2]) : {} }; } catch { return null; }
}

// The ribbon tabs: group names in library order, each with its classes.
export function ribbonGroups(catalog = []) {
  const groups = new Map();
  for (const row of catalog) {
    if (!groups.has(row.group)) groups.set(row.group, { name: row.group, order: row.order, classes: [] });
    groups.get(row.group).classes.push(row);
  }
  return [...groups.values()].sort((a, b) => a.order - b.order);
}

// Parameters that drive a joint: read by a mate module (MateSolid, MateSolids). Each gets a slider range
// from its unit: angles span a half turn each way, lengths twice the current value (at least a small span).
const NUMBER_WITH_UNIT = /^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([A-Za-z]*)\s*$/;
// The classes whose parameters can be dragged: mates, the typed joints (which also carry limits), rotate joints and exploded views.
const DRIVEN_CLASS = /Mate|(?:Revolute|Slider|Cylindrical|Ball|Planar|PinSlot|Screw|Origin|AsBuilt|Rotate)Joint|ExplodeSolid|GearCoupling|RackPinion|CamFollower|MotionLink/;
// A plain rotation is a hinge when a parameter drives its angle: Motion and Robotics read it so (mtstudio/motion/steps.py), and a robot arm drawn that
// way (UR10e: six RotateSolid steps on q1 to q6) had 'No joint reads a parameter yet' under Drive joints (audit ROB-001).
const POSE_CLASS = /(?:^|\.)RotateSolids?$/;
const LIMIT_PORTS = { angle: ['angleMin', 'angleMax'], offset: ['offsetMin', 'offsetMax'], spin: ['spinMin', 'spinMax'], offsetX: ['offsetXMin', 'offsetXMax'], offsetY: ['offsetYMin', 'offsetYMax'] };
const LENGTH_IN_M = { m: 1, cm: 0.01, mm: 0.001, in: 0.0254, ft: 0.3048 };
// A number with a unit as a number in another unit of the same kind (degrees and radians, or lengths); null when it is not one.
function convert(text, unit) {
  const parsed = NUMBER_WITH_UNIT.exec(text || '');
  if (!parsed) return null;
  const from = parsed[2], value = Number(parsed[1]);
  if (from === unit) return value;
  if ((from === 'deg' || from === 'rad') && (unit === 'deg' || unit === 'rad')) return unit === 'rad' ? value * Math.PI / 180 : value * 180 / Math.PI;
  if (LENGTH_IN_M[from] && LENGTH_IN_M[unit]) return value * LENGTH_IN_M[from] / LENGTH_IN_M[unit];
  return null;
}
// The stops a joint puts on the parameter: its limit ports, when they hold plain numbers, narrowed across every joint that reads it.
function jointLimits(parameter, joints, modules, unit) {
  let min = -Infinity, max = Infinity;
  for (const name of joints) {
    const bindings = modules.find(module => module.name === name)?.bindings || {};
    for (const [port, [lowPort, highPort]] of Object.entries(LIMIT_PORTS)) {
      if (!new RegExp(`^\\s*(?:inputs\\.)?${parameter.name}\\s*$`).test(String(bindings[port] ?? ''))) continue;
      const low = convert(bindings[lowPort], unit), high = convert(bindings[highPort], unit);
      if (low !== null) min = Math.max(min, low);
      if (high !== null) max = Math.min(max, high);
    }
  }
  return { min, max };
}
export function driveInfo(parameter, modules = [], angleStep = 1) {
  const parsed = NUMBER_WITH_UNIT.exec(parameter.default || '');
  const turns = parameter.type === 'Angle' || ['deg', 'rad'].includes(parsed?.[2]);
  const joints = (parameter.users || []).filter(name => { const kind = modules.find(module => module.name === name)?.class || ''; return DRIVEN_CLASS.test(kind) || (turns && POSE_CLASS.test(kind)); });
  if (!joints.length || !parsed) return null;
  const value = Number(parsed[1]), unit = parsed[2];
  const angle = parameter.type === 'Angle' || unit === 'deg' || unit === 'rad';
  const half = angle ? (unit === 'rad' ? Math.PI : 180) : Math.max(Math.abs(value) * 2, { m: 0.1, cm: 10, mm: 100, in: 4, ft: 0.3 }[unit] ?? 1);
  const step = angle ? (unit === 'rad' ? angleStep * Math.PI / 180 : angleStep) : half / 200;
  const stops = jointLimits(parameter, joints, modules, unit);   // a joint's own stops replace the default span when it has them (and the slider never starts outside them)
  const min = Math.max(-half, stops.min), max = Math.min(half, stops.max);
  const span = min <= max ? { min, max } : { min: -half, max: half };
  return { name: parameter.name, joints, unit, value, ...span, step: Number(step.toPrecision(2)) };
}

export const driveExpression = (value, unit) => `${Number(Number(value).toPrecision(6))}${unit ? ' ' + unit : ''}`;

// Construction geometry the Browser lists under Reference instead of Features (every plane and single point, the joint origins and
// the origin axes): classPresentation.js says which.
export const isReference = module => isReferenceModule(module);

// A number typed alone into a Length or Angle field means that unit: in the document's display units for a length, degrees for an angle.
// ("0.1" in a Length field used to be refused as a Real that cannot bind to a Length.) Expressions, other types and text with a unit are left as typed.
const BARE_NUMBER = /^\s*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*$/;
// A Length typed as one literal ("40 mm", "1.5 in") restated in another unit when the document's units change while a panel is open, so the
// panel keeps showing what the file shows. Anything else (an expression, a reference, a bare number) is returned as it was.
export function restateLength(text, unit) {
  const match = /^\s*(-?\d+(?:\.\d+)?(?:e-?\d+)?)\s*(mm|cm|m|in|ft)\s*$/i.exec(String(text ?? ''));
  if (!match || !LENGTH_IN_M[unit]) return text;
  const from = match[2].toLowerCase();
  if (from === unit) return text;
  return `${Number((parseFloat(match[1]) * LENGTH_IN_M[from] / LENGTH_IN_M[unit]).toPrecision(8))} ${unit}`;
}

export function withUnit(text, type, units = 'm') {
  const value = ['Length', 'Angle', 'Real', 'Number', 'Integer'].includes(type) ? typedSize(text) : String(text ?? '');
  if (type === 'Length' && fractionLength(value, units)) return fractionLength(value, units);   // "1 3/8 in" typed: the decimal MT reads (Round 3 PF-062)
  if (!BARE_NUMBER.test(value)) return value;
  if (type === 'Length') return `${value.trim()} ${units}`;
  if (type === 'Angle') return `${value.trim()} deg`;
  return value;
}

// What a live preview's answer means for the panel: whether it was applied to the draft, and the message to show when it failed. The 3D view keeps the
// last preview that worked, so the message says so.
export function previewOutcome(result) {
  if (!result) return { applied: false, error: null };   // stale, or nothing came back: leave the panel as it is
  if (result.previewError) return { applied: false, error: `Preview failed: ${result.previewError} (the 3D view still shows the last preview that worked)` };
  return { applied: true, error: '' };
}

// The hint under a field that takes clicked faces or edges (`picks` is 'face' or 'edge'). A field of one Point (Hole wizard, tapped hole) holds one pick, so a click
// moves it; a list (Fillet edges, a hole series) adds each click. The words follow what a click does.
export function pickPromptFor(kind, port, type) {
  const picks = kind === 'vertex' ? 'corner' : kind;   // the clicked thing's name in words
  if (port === 'except') return `Click ${picks}s in the 3D view to leave out. Click Remove last to take one back.`;
  if (pointFieldKind(type) === 'single') return `Click a ${picks} in the 3D view to place it. Another click moves it there.`;
  return `Click ${picks}s in the 3D view to add them. Remove last takes one back.`;
}


// The listed modules that are still in the draft: after a panel's Cancel the draft is back at once but the module list follows a moment later, and a panel
// opened in that gap guessed a module that was gone. A module whose name is nowhere in the source is left out; the same array comes back when none is.
// A mate line without `as` gets its name from its part and word (crank_hinge), which no text holds: the line itself is looked for.
export function modulesPresent(modules = [], source = '') {
  if (!source || !modules.length) return modules;
  const words = new Set(String(source).match(/[A-Za-z_]\w*/g));
  const here = row => !row.name || words.has(row.name) || Boolean(row.mate_line && source.includes(row.mate_line) || row.weld_line && source.includes(row.weld_line));
  return modules.every(here) ? modules : modules.filter(here);
}
