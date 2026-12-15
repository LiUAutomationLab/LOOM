// Row hints (PROMPTS) and row names (LABELS) for this area's tools, merged into toolPrompts.js. Keyed by the class's own name
// (the last part of its qualified name), then the input. See toolPrompts.js for the form a hint takes.
//
// Assemble (tool audit 2026-11-21): a mate or joint asks for what a CAD user has in mind, a face, hole or edge on each part, not two raw points.
// The click on the part fills the part, the click on the parent fills the parent, and the kernel snaps each frame onto what was clicked (a flat
// face: the point and its normal; a round face or circular edge: the axis and the circle's centre; a straight edge: its direction).

const PART_CLICK = 'Click a face, hole or edge on the part that moves. A flat face mates by its plane; a round face or the rim of a hole by its axis (click the rim for the hole\'s centre). The click also fills the part.';
const PARENT_CLICK = 'Click the face, hole or edge it goes onto, on the part that stays. The click also fills the other part.';
const PART_BODY = 'The part that moves. Clicking a face on it fills this.';
const PARENT_BODY = 'The part it goes onto, which stays where it is. Clicking a face on it fills this.';
// Audit AS-011 (2026-12-08): one wording for flip on every mate: anti-aligned (the faces against each other) or aligned (flush, facing the same way).
// Mate and the joints are anti-aligned when flip is on; Constrain is aligned when it is on. The blue arrow at the last face clicked, or Tab in the view, turns it over.
const FLIP_TURN = ' Click the blue arrow at the face in the 3D view, or press Tab there, to turn it over.';
const FLIP = 'On (set by the clicks): anti-aligned, the two faces against each other. Off: aligned, flush, the part\'s face in the same plane facing the same way. On a hole or pin it turns the part end for end.' + FLIP_TURN;
const ENTITY = 'What the click landed on: face or edge (set by the click). Typed point: uses the point and the axis below.';
const RELATION = 'Against each other: face on face, or axis on axis. Only parallel and only square turn the part and do not move it. Point on the face and point on the axis move it there and leave its turn. Axis in the face lays the axis flat in the face.';   // the choice list's words (Audit AS-003)
const AXIS = 'Used only when the point is typed, not clicked: the axis of that frame. Hidden once a face or edge is clicked.';

const TYPED_AXES = Object.fromEntries(['fromNx', 'fromNy', 'fromNz', 'toNx', 'toNy', 'toNz'].map(port => [port, AXIS]));
const FRAME = { solid: PART_BODY, fromPoint: PART_CLICK, parent: PARENT_BODY, toPoint: PARENT_CLICK, fromEntity: ENTITY, toEntity: ENTITY, relation: RELATION, flip: FLIP, ...TYPED_AXES };
const FRAME_LABELS = { solid: 'Part', fromPoint: 'Face on the part', parent: 'Other part', toPoint: 'Face on the other part', fromEntity: 'Clicked on the part', toEntity: 'Clicked on the other part', relation: 'How they meet',
  flip: 'Anti-aligned (faces against each other)' };

export const PROMPTS = {
  MateSolid: { ...FRAME, angle: 'Turns the part about the shared axis (a wheel\'s rotation).', offset: 'Slides the part along the shared axis: a gap between mated faces.' },
  MateSolids: { ...FRAME, solids: 'The parts that move together (a sub-assembly): pick them in the Browser or the 3D view.',
    fromPoint: 'Click a face, hole or edge on one of those parts. The whole list moves by the frame found on it.', fromSolid: 'The part of the list the click was on (filled by the click).',
    angle: 'Turns the group about the shared axis.', offset: 'Slides the group along the shared axis.' },
  RigidJoint: { ...FRAME, angle: 'A fixed turn about the shared axis.', offset: 'A fixed distance along the shared axis: the seating depth.' },
  RevoluteJoint: { ...FRAME, fromPoint: 'Click the round face or the rim of the hole (or pin) the part turns about; a flat face turns it about its normal.',
    toPoint: 'Click the matching hole, pin or face on the part that stays. The click also fills the other part.',
    angle: 'How far the hinge is turned now.', angleMin: 'The stop on one side.', angleMax: 'The stop on the other side.' },
  SliderJoint: { ...FRAME, fromPoint: 'Click a face or straight edge on the part that slides: it slides along that face\'s normal or that edge.',
    offset: 'How far it has slid now.', offsetMin: 'The stop at one end.', offsetMax: 'The stop at the other end.' },
  CylindricalJoint: { ...FRAME, fromPoint: 'Click the round face or rim of the part (a sleeve, a cap) that turns and slides on the axis.',
    toPoint: 'Click the shaft or hole it runs on, on the part that stays. The click also fills the other part.' },
  BallJoint: { ...FRAME, fromPoint: 'Click the ball (a sphere gives its centre) or a face on the part.', toPoint: 'Click the socket or the face it sits on, on the part that stays. The click also fills the other part.',
    tilt: 'How far the part leans off the parent\'s axis.', heading: 'Which way it leans, about the axis.', spin: 'The turn about its own axis.', coneAngle: 'The most it may lean.' },
  PlanarJoint: { ...FRAME, fromPoint: 'Click the flat face of the part that slides over the plane.', toPoint: 'Click the flat face it slides on (a table top). The click also fills the other part.',
    offsetX: 'How far along the plane\'s x direction.', offsetY: 'How far along its y direction.', angle: 'The turn about the plane\'s normal.' },
  PinSlotJoint: { ...FRAME, fromPoint: 'Click the pin (its round face or rim) on the part.', toPoint: 'Click the hole or slot side the pin runs in, on the part that stays. The click also fills the other part.',
    slotX: 'The slot direction (x, y, z); it is made square to the pin.', slotY: 'The slot direction, y.', slotZ: 'The slot direction, z.' },
  UniversalJoint: { ...FRAME, fromPoint: 'Click the middle of the joint on the part.', toPoint: 'Click the middle of the joint on the part that stays.' },
  GeneralJoint: { ...FRAME, fromPoint: 'Click a face, hole or edge on the part. The joint sits there; its Z is square to the face or along the hole.', toPoint: 'Click where it goes, on the part that stays.',
    slideMax: 'The most it may slide either way. 0: no stop.', turnMax: 'The most it may turn either way. 0: no stop.' },
  MateFaces: { solid: PART_BODY, parent: PARENT_BODY, fromPoint: 'Click the flat face on the part that moves, near where it should touch. The click also fills the part.',
    toPoint: 'Click the flat face it goes onto, on the part that stays: the two clicked points are brought together. The click also fills the other part.',
    kind: 'mate: the faces against each other. align: flush, side by side in one plane.', offset: 'The gap between the faces (mate), or how far the part stands out (align).',
    angle: 'Turns the part about the face normal, through the clicked point.' },
  Constrain: { solid: PART_BODY, parent: PARENT_BODY, fromPoint: 'Click the face or edge on the part that moves. The click also fills the part.',
    toPoint: 'Click the face or edge it is constrained to, on the part that stays. The click also fills the other part.', fromEntity: ENTITY.replace(' Typed point: uses the point and the axis below.', ''),
    toEntity: ENTITY.replace(' Typed point: uses the point and the axis below.', ''),
    kind: 'coincident: face on face, axis on axis. distance: the same at a gap. angle: between the faces. parallel, perpendicular: turn only. tangent: a round face on a face. concentric: two holes or pins on one axis. insert: a rim of the part onto a rim of the parent (pin into hole). flush: two flat faces side by side in one plane.',
    toPlane: 'Mate to this plane instead of a part: Origin XY, XZ or YZ, or the plane of a step.', toLine: 'Mate to this axis instead of a part: an origin axis, or a line of a step.',
    about: 'Click the edge or hole the part turns about. Empty: the smallest turn.', lockTurn: 'On: the part cannot turn about the axis; it may only slide along it.',
    distance: 'The gap, for kind distance.', angle: 'The angle, for kind angle (0 is face against face).', flip: 'On: aligned, flush, the faces in one plane facing the same way. Off: anti-aligned, the faces against each other.' + FLIP_TURN },
  // Audit AS-024 (2026-12-08): a mate set's parts are numbered as they stand in Parts, 1 for the first; 0 is the part that stays (Fixed part)
  MateSet: { ground: 'The part that stays where it is. Mates name it as part 0.', parts: 'The parts the mates move, in order: the first is part 1, the next part 2 ...',
    kinds: 'One row per mate: its type (coincident, distance, angle ...). Add a mate adds a row; each mate takes the clicks, parts and values at its place in the lists below.',
    fromParts: 'For each mate, which part moves: 1 is the first of Parts (left empty: part 1).', toParts: 'For each mate, which part it goes onto: 0 is the fixed part, 1 the first of Parts (left empty: the fixed part).',
    fromPoints: 'For each mate, click the face or edge on the part that moves.', toPoints: 'For each mate, click the face or edge it goes onto.' },
  // Audit AS-009 (2026-12-09): the path is clicked on the edges of the other part (a slot rim, a track), not drawn as curves first
  PathMate: { solid: PART_BODY, fromPoint: 'Click the point of the part that stays on the path: the rim of a pin gives its centre. The click also fills the part.',
    pathAt: 'Click an edge of the path on the other part (a slot rim, the edge of a track). The edges that run on smoothly from it come too, so one click takes a whole rim; click more edges to add ones that meet it at a corner. The path starts at the end nearer your first click.',
    pathSolid: 'The body the path edges are on. Clicking its edge fills this.', path: 'Or curves for the path (a sketch, a route), joined end to end: used when no edge is clicked.',
    tangentChain: 'On: a clicked edge brings every edge that runs on smoothly from it. Off: only the edges clicked.',
    position: 'Where along the path: 0 at its start, 1 at its end, by length.', align: 'Turn the part axis along the path.', flip: 'Turn it against the direction of the path.' },
  Component: { solids: 'The parts that make up this component: pick them in the Browser or the 3D view.', name: 'The component\'s name, listed in the bill of materials.',
    origin: 'Where the component\'s origin is in its own coordinates. The world origin by default: the parts stay where they are drawn.',
    at: 'Where that origin goes in the assembly. The world origin by default.' },
};

export const LABELS = {
  MateSolid: FRAME_LABELS,
  MateSolids: { ...FRAME_LABELS, solids: 'Parts', fromPoint: 'Face on one of the parts', fromSolid: 'Part clicked' },
  RigidJoint: FRAME_LABELS,
  RevoluteJoint: { ...FRAME_LABELS, fromPoint: 'Hole or face on the part', toPoint: 'Hole or face on the other part' },
  SliderJoint: FRAME_LABELS,
  CylindricalJoint: { ...FRAME_LABELS, fromPoint: 'Round face on the part', toPoint: 'Shaft or hole on the other part' },
  BallJoint: { ...FRAME_LABELS, fromPoint: 'Ball or face on the part', toPoint: 'Socket or face on the other part' },
  PlanarJoint: FRAME_LABELS,
  PinSlotJoint: { ...FRAME_LABELS, fromPoint: 'Pin on the part', toPoint: 'Slot or hole on the other part' },
  UniversalJoint: { ...FRAME_LABELS, fromPoint: 'Centre on the part', toPoint: 'Centre on the other part' },
  GeneralJoint: { ...FRAME_LABELS, freeX: 'Slides along X', freeY: 'Slides along Y', freeZ: 'Slides along Z', turnX: 'Turns about X', turnY: 'Turns about Y', turnZ: 'Turns about Z', offsetX: 'Slide X now', offsetY: 'Slide Y now', offsetZ: 'Slide Z now', angleX: 'Turn X now', angleY: 'Turn Y now', angleZ: 'Turn Z now', slideMax: 'Slide stop', turnMax: 'Turn stop' },
  MateFaces: { solid: 'Part', fromPoint: 'Face on the part', parent: 'Other part', toPoint: 'Face on the other part', kind: 'Type of mate' },
  Constrain: { solid: 'Part', fromPoint: 'Face or edge on the part', parent: 'Other part', toPoint: 'Face or edge on the other part', kind: 'Type of mate', fromEntity: 'Clicked on the part', toEntity: 'Clicked on the other part',
    toPlane: 'Plane', toLine: 'Axis', about: 'Turn about this edge', lockTurn: 'Lock rotation', flip: 'Aligned (flush, same way)' },
  MateSet: { ground: 'Fixed part', parts: 'Moving parts', kinds: 'Mate types', fromParts: 'Moving part of each mate', toParts: 'Goes onto part', fromPoints: 'Faces on the moving parts', toPoints: 'Faces they go onto',
    fromEntities: 'Each moving pick is a', toEntities: 'Each pick it goes onto is a', distances: 'Distances', angles: 'Angles', flips: 'Flipped' },
  PathMate: { solid: 'Part', fromPoint: 'Point on the part', pathAt: 'Path edges', pathSolid: 'Path body', path: 'Path curves', tangentChain: 'Take the smooth run of edges' },
  Component: { solids: 'Parts' },
};
