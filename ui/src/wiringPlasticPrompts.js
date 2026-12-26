// Row hints and row names for the wiring, plastic, mould and laminate tools of the gap audit of 2026-12-13 (TR-121 to TR-144). Merged into
// toolPromptsPlace.js, row by row.

const UP = 'The way that is up, as X, Y, Z. 0, 0, 1 is up along Z.';
const ups = { upX: UP, upY: UP, upZ: UP };

export const WIRING_PROMPTS = {
  Connector: {
    at: 'Click the face of the part where the connector sits. The wires leave it square to that face.',
    solid: 'Optional: a connector you already have (a STEP model). It then gets the pins, and no block is made.',
    name: 'The name the wires use, for example ECU.', pinNames: 'Optional: one name for each pin. Empty: 1, 2, 3 ...',
    pitch: 'From pin to pin.', breakout: 'How far the wires run on their own before they join the bundle.',
  },
  CableClip: {
    at: 'Click the face the clip sits on.', name: 'The name the harness uses, for example CLIP1.', diameter: 'The thickest bundle it takes.', angle: 'Turns the clip, so its hole looks along the harness.',
  },
  Harness: {
    parts: 'Click the connectors and clips. The harness runs between them, and follows them when they move.',
    partNames: 'Only when a part has more than one port: which one to use, in the same order.',
    path: 'smooth bends round the clips, straight runs from node to node. auto is smooth when there are parts.',
    coverings: 'One line for each covered segment: FROM>TO|tape|0.5 mm.', splices: 'One line for each splice: the node and the wires it joins.',
    twists: 'One line for each twisted pair: its two wires and the length of one turn.', minBendRadius: 'The least bend radius of the bundle. 0 takes it from the cable types.',
  },
  CableTray: {
    route: 'Click the route: the middle of the inside floor.', cables: 'Click the cable runs and harnesses that lie in it.',
    cableTypes: 'Cables that are not drawn: type|how many, for example power 3G1.5|4.', maxFill: 'Warn when it is fuller than this: 0.4 is 40 %. 0 sets no limit.', ...ups,
  },
  RibbonCable: { route: 'Click the route: the middle of the cable.', ways: 'How many wires lie side by side.', ...ups },
  LipGroovePair: {
    lipPart: 'Click the half that gets the lip.', groovePart: 'Click the other half, closed against the first.', gap: 'Room at the bottom of the groove.', clearance: 'Room on each side of the lip.',
    side: 'Along the inside or the outside edge of the wall.',
  },
  CaseHalves: {
    solid: 'Click the closed outer form.', plane: 'Click the plane the halves come apart along: its normal points to the upper half.', surface: 'Only for a curved seam: the parting surface, past the form all round.',
    lipWidth: '0 is 0.4 of the wall.', clearance: 'Room on each side of the lip.', seam: 'The gap you see along the joint. 0 is none.', seamDepth: '0 is 0.4 of the wall.',
  },
  BossPair: {
    threadPart: 'Click the half the screw bites into.', headPart: 'Click the half with the screw head, closed against the first.', at: 'Click or type a point inside the case: the screw stands there.',
    seat: 'Plastic under the screw head.', engagement: 'Least length of thread. 0 is twice the screw size.', wall: 'Plastic round the holes.',
    threadHole: '0 is the tap drill. For a screw that forms its own thread, or an insert, type the hole its maker gives.',
  },
  ShutOffMould: {
    solid: 'Click the part to mould.', plane: 'Click the parting plane, through the widest outline of the part.', margin: 'Steel round the part.', pins: 'The half that gets the steel in the through holes.',
    openingEdges: 'Only for an opening over more than one face: click one of its sharp edges.',
  },
  SideCore: {
    half: 'Click the mould half with the steel in the side hole.', part: 'Click the moulded part.', at: 'Click the outside face of the part, close to the hole.',
    margin: 'Steel of the side core round the hole.', axis: 'Only when the hole is not square to its face: a line along the hole.',
  },
  AnglePin: {
    slider: 'Click the side core.', half: 'Click the mould half that moves away. It holds the pin.', other: 'Click the half the side core stays with.', plane: 'Click the parting plane.',
    travel: '0 is the least travel and 2 mm more.', angle: 'More angle, more travel.', clearance: 'Room round the pin in the side core.',
  },
  MouldLifter: {
    half: 'Click the mould half inside the part.', part: 'Click the moulded part.', plane: 'Click the parting plane.', at: 'Click the catch that holds the part: any face of it.',
    thickness: 'Steel in front of the catch.', angle: 'More angle, less stroke.',
  },
  WallVent: {
    solid: 'Click the part.', at: 'Click the wall where the middle of the vent goes.', length: 'The diameter, or the length of the rectangle.', width: 'Only for a rectangle.',
    ribs: 'Round: bars across the middle. Rectangle: bars along its length.', rings: 'Round: rings round the middle. Rectangle: bars across.',
  },
  LivingHinge: {
    fixed: 'Click the part that stays.', moving: 'Click the part that folds. Draw both flat, side by side: the gap is the length of the strip.',
    at: 'Click the face they fold toward, on the part that stays.', drop: 'How far the strip lies under that face.', angle: '0 is flat, 180 is shut.',
  },
  PlyStack: { surface: 'Click the surface the plies lie on.', plies: 'One line for each ply, the first on the surface: P1|Carbon Fibre|0.25 mm|45.', side: 'The side of the surface the plies are laid on.' },
  PlyDrape: {
    surface: 'Click the surface the ply lies on. One face. To take a face of a part, make an Offset surface of it at 0 mm first.', at: 'Optional: click where the ply is laid down first. Empty is the middle of the face.',
    dx: 'The 0 degree direction, as X, Y, Z. It is laid on the face at the start point.', dy: 'The 0 degree direction along Y.', dz: 'The 0 degree direction along Z.',
    angle: 'The angle of the ply: how far the fibres turn from the 0 degree direction.', lockingAngle: 'More shear than this wrinkles the cloth. 40 is typical of a woven cloth, not a value of your material.',
    cell: 'Size of one cell of the net. 0 makes about 1200 cells.', thickness: 'Of the flat ply.',
  },
};

export const WIRING_LABELS = {
  Connector: { at: 'Where on a face', solid: 'Connector model', pinNames: 'Pin names', breakout: 'Free wire length', partNumber: 'Part number' },
  CableClip: { at: 'Where on a face', diameter: 'Bundle diameter' },
  Harness: { parts: 'Connectors and clips', partNames: 'Port names', path: 'Run', coverings: 'Coverings', splices: 'Splices', twists: 'Twisted pairs', minBendRadius: 'Least bend radius' },
  CableTray: { width: 'Inside width', height: 'Inside height', cableTypes: 'More cables', maxFill: 'Fill limit', upX: 'Up X', upY: 'Up Y', upZ: 'Up Z' },
  RibbonCable: { ways: 'Wires', upX: 'Flat side X', upY: 'Flat side Y', upZ: 'Flat side Z' },
  LipGroovePair: { lipPart: 'Half with the lip', groovePart: 'Half with the groove', wall: 'Lip thickness', height: 'Lip height', gap: 'Room under the lip' },
  BossPair: { threadPart: 'Half with the thread', headPart: 'Half with the head', at: 'Place', size: 'Screw', seat: 'Under the head', engagement: 'Thread length', threadHole: 'Thread hole' },
  ShutOffMould: { solid: 'Part', plane: 'Parting plane', openingEdges: 'Openings round a corner', pins: 'Through holes go with' },
  SideCore: { half: 'Mould half', part: 'Part', at: 'Side hole' },
  AnglePin: { slider: 'Side core', half: 'Half with the pin', other: 'Other half', plane: 'Parting plane', diameter: 'Pin diameter' },
  MouldLifter: { half: 'Mould half', part: 'Part', plane: 'Parting plane', at: 'Catch' },
  WallVent: { solid: 'Part', at: 'Where on a wall', length: 'Diameter or length', rings: 'Rings or cross bars', ringWidth: 'Ring width' },
  LivingHinge: { fixed: 'Part that stays', moving: 'Part that folds', at: 'Face they fold toward', drop: 'Depth under the face', inset: 'Short at each end' },
  PlyStack: { plies: 'Ply table' },
  PlyDrape: { at: 'Start point', dx: 'Zero direction X', dy: 'Zero direction Y', dz: 'Zero direction Z', angle: 'Ply angle', lockingAngle: 'Locking angle', cell: 'Cell size' },
};
