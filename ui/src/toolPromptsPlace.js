// Row hints (PROMPTS) and row names (LABELS) for the tools that take a click or a drag where they took typed coordinates (tool guide audit
// batch F, 2026-12-09; clickPlacement.js says which rows). Merged row by row into toolPrompts.js, so a row hint written elsewhere for another
// row of the same class stays.

const FACE_TYPED = 'Only when no face is clicked: the point on a +Z face, typed.';
const faceRows = (at, typed = ['x', 'y', 'z']) => ({ at, ...Object.fromEntries(typed.map(name => [name, FACE_TYPED])) });
const CLICK_POINT = what => `Click a corner, edge or face in the 3D view for ${what}: the click fills x, y and z together. Or type them.`;
const coordinateRows = (fields, what) => Object.fromEntries(fields.map(name => [name, CLICK_POINT(what)]));

export const PROMPTS = {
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
    angle: 'How far to turn them about the hinge, in degrees. Or drag the ring round the arc in the 3D view: it turns in steps of 5 degrees (hold Alt for single degrees).' },
};

export const LABELS = {
  Boss: { at: 'Where on a face' }, SnapHook: { at: 'Where on a face' }, Lip: { at: 'Where on a face' }, Groove: { at: 'Where on a face' },
  HoleSolid: { at: 'Where on a face' }, Sprocket: { at: 'Face to lie on', onSolid: 'Body' },
  PlaceSolids: { axisAt: 'Hinge', axis: 'Hinge line', axisSolid: 'Hinge body' },
};
