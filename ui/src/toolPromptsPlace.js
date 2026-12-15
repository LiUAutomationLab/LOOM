// Row hints (PROMPTS) and row names (LABELS) for the tools that take a click or a drag where they took typed coordinates (tool guide audit
// batch F, 2026-12-09; clickPlacement.js says which rows). Merged row by row into toolPrompts.js, so a row hint written elsewhere for another
// row of the same class stays.

import { TRADE_LABELS, TRADE_PROMPTS } from './tradeTools.js';
import { WIRING_LABELS, WIRING_PROMPTS } from './wiringPlasticPrompts.js';

const FACE_TYPED = 'Only when no face is clicked: the point on a +Z face, typed.';
const faceRows = (at, typed = ['x', 'y', 'z']) => ({ at, ...Object.fromEntries(typed.map(name => [name, FACE_TYPED])) });
const CLICK_POINT = what => `Click a corner, edge or face in the 3D view for ${what}: the click fills x, y and z together. Or type them.`;
const coordinateRows = (fields, what) => Object.fromEntries(fields.map(name => [name, CLICK_POINT(what)]));

export const PROMPTS = {
  ...TRADE_PROMPTS,
  ...WIRING_PROMPTS,
  FaceDistance: { solid: 'Click the part to change.', fromAt: 'Click the face that stays.', at: 'Click the face that moves. It must be parallel to the first.', distance: 'How far apart the two faces must be.' },
  // TG-146, 156, 152, 151: the face click is the first step
  Boss: faceRows('Click the face the boss stands on, where its middle goes. It stands square to that face; spin turns its ribs.'),
  SnapHook: faceRows('Click the face the hook stands on, where the middle of its base goes. It stands square to that face; spin turns the way the catch faces.'),
  Lip: faceRows('Click the face the lip stands on, where the middle of its rectangle goes. Set the rectangle size below; spin turns it about the face normal.'),
  Groove: faceRows('Click the face the groove is cut into, where the middle of its rectangle goes. Match the Lip on the mating part; spin turns it.'),
  // TG-117, 216: the hole goes square into the face clicked
  HoleSolid: faceRows('Click the face where the hole goes: it is drilled square into that face at the click (a click inside a round face takes its centre).'),
  // TG-026
  Sprocket: { ...faceRows('Click the face the sprocket lies on, where its centre goes: its axis runs along the face normal, out of the face.', ['cx', 'cy', 'cz']),
    onSolid: 'The body the sprocket lies on. Clicking its face fills it.' },
  // TG-024, 076, 278, 115, 119, 168, 178, 176
  HollowTube: { ...coordinateRows(['x1', 'y1', 'z1'], 'the start'), ...coordinateRows(['x2', 'y2', 'z2'], 'the end (after the start, the next click is the end)') },
  BoltCircle: coordinateRows(['centerX', 'centerY', 'centerZ'], 'the centre (a click inside a round face takes its centre)'),
  LinePoints: coordinateRows(['startX', 'startY', 'startZ'], 'the first point'),
  PointXYZ: coordinateRows(['x', 'y', 'z'], 'the point (a click near a corner takes the corner)'),
  RoundedRectangleProfile: coordinateRows(['centerX', 'centerY', 'centerZ'], 'the centre'),
  RectangleProfile2: { ...coordinateRows(['ox', 'oy', 'oz'], 'where its middle goes'),
    plane: 'Click an origin plane in the 3D view (XY, XZ or YZ), or choose it here. Sketch > Rectangle draws one with two clicks on any face.' },
  // TG-109: the hinge of Place many, as on Place
  PlaceSolids: { axisAt: 'What to turn the parts about before they move. Click a round face (its axis), a hole rim (the line through its centre) or a straight edge (along it). Click nothing to turn about the vertical axis through the origin.',
    axis: 'Only if you have an axis line: it is used when nothing is clicked for the hinge.', axisSolid: 'The body the hinge is on. Clicking its face or edge fills it.',
    matrix: 'Written by the STEP import for a tilted sub-assembly: 12 numbers, three rows of turn and shift in metres. When given, the shift and the angle are not used.',
    angle: 'How far to turn them about the hinge, in degrees. Or drag the ring round the arc in the 3D view: it turns in steps of 5 degrees (hold Alt for single degrees).' },
};

const COPY_ROWS = {
  ComponentPattern: { solids: 'Click the part to repeat, or several. A mated part is copied where its mate puts it, and the copies follow it.',
    kind: 'Where the copies go: in a row, round an axis, at points, along a curve, or in every hole like the one you click.',
    count: 'How many in all, the first part included.', angle: 'The turn from one to the next. 0 spreads them evenly all round.',
    axisAt: 'Click the axis they go round: a round face, a hole rim or a straight edge. Nothing clicked: the upright axis through the origin.',
    holeAt: 'Click the hole the first part stands in. Every other hole of that size and direction gets a copy, also when the holes change.',
    path: 'Click the curve or sketch they go along. The first part stands at its start.', spacing: 'How far apart along the curve. 0 spreads them evenly over all of it.',
    turnWithCurve: 'On: each copy turns with the curve, as chain links do.', flip: 'On: they go from the other end of the curve.',
    points: 'Where the copies go. The first point is where the first part stands.', skip: 'Copies to leave out, by number: 1 is the first copy.' },
  ComponentMirror: { solids: 'Click the part to mirror, or several. It stays; the image follows it.',
    faceAt: 'Click the flat face that lies between the part and its image.', plane: 'Or choose the plane between them, for example the YZ plane.',
    offset: 'How far the plane is moved out from the face or plane chosen.',
    hand: 'opposite: the mirror image, a left part from a right one. copy: the same part the same way round. turned: the same part turned to face the first.' },
};
Object.assign(PROMPTS, COPY_ROWS);

export const LABELS = {
  ...TRADE_LABELS,
  ...WIRING_LABELS,
  FaceDistance: { solid: 'Part', fromAt: 'Face that stays', at: 'Face that moves' },
  ComponentPattern: { solids: 'Parts to repeat', kind: 'Copies go', count: 'How many in all', axisAt: 'Axis', holeAt: 'Hole it stands in', points: 'Points', skip: 'Leave out',
    path: 'Curve', spacing: 'Spacing along it', turnWithCurve: 'Turn with the curve', flip: 'From the other end' },
  ComponentMirror: { solids: 'Parts to mirror', faceAt: 'Mirror face', plane: 'Mirror plane', offset: 'Plane moved by', hand: 'Image is' },
  Boss: { at: 'Where on a face' }, SnapHook: { at: 'Where on a face' }, Lip: { at: 'Where on a face' }, Groove: { at: 'Where on a face' },
  HoleSolid: { at: 'Where on a face' }, Sprocket: { at: 'Face to lie on', onSolid: 'Body' },
  PlaceSolids: { axisAt: 'Hinge', axis: 'Hinge line', axisSolid: 'Hinge body' },
};
