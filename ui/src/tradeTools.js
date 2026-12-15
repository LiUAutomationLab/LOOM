// The rows of the trade tools (gap audit 2026-12-13: AS-118, AS-121, AS-122, TR-082 to TR-098, TR-134): what is clicked, which body the click fills, what the
// panel asks for first, and the words beside each row. constructionInputs.js, toolPromptsPlace.js and moduleIcons.js take them in. No imports.

export const TRADE_PICKS = {
  TabsAndSlotsAtPoints: { at: 'face' }, Rivets: { at: 'face' }, SheetCorner: { faceA: 'face', faceB: 'face' }, BondLayer: { faceA: 'face', faceB: 'face' }, EndPlateJoint: { endAt: 'face' }, ClipAngleJoint: { endAt: 'face' },
  Ladder: { at: 'face' }, StairFlight: { at: 'face' }, Handrail: { points: 'face' },
  ClinchFasteners: { at: 'face' }, SpotWelds: { edge: 'edge' }, EdgeFlange: { upToFace: 'face' }, FastenersInHoles: { holeAt: 'face' }, HoleThroughParts: { at: 'face' }, KeyJoint: { at: 'face' }, RingGroove: { at: 'face' }, ORingGroove: { at: 'face' },
  CompressionSpring: { startAt: 'face', endAt: 'face' }, BeltDrive: { at: 'face' }, SplineJoint: { at: 'face' },
};
export const TRADE_BODIES = {
  SheetCorner: { faceA: 'solid', faceB: 'other' }, BondLayer: { faceA: 'solid', faceB: 'other' }, EndPlateJoint: { endAt: 'member' }, ClipAngleJoint: { endAt: 'member' },
  ClinchFasteners: { at: 'solid' }, SpotWelds: { edge: 'solid' }, EdgeFlange: { upToFace: 'upToSolid' }, FastenersInHoles: { holeAt: 'holeSolid' }, KeyJoint: { at: 'shaft' }, RingGroove: { at: 'solid' }, ORingGroove: { at: 'solid' },
  CompressionSpring: { startAt: 'startSolid', endAt: 'endSolid' }, SplineJoint: { at: 'shaft' },
};
export const TRADE_ONE_CLICK = { SheetCorner: ['faceA', 'faceB'], BondLayer: ['faceA', 'faceB'], EndPlateJoint: ['endAt'], ClipAngleJoint: ['endAt'], Ladder: ['at'], StairFlight: ['at'], SpotWelds: ['edge'], EdgeFlange: ['upToFace'], KeyJoint: ['at'], RingGroove: ['at'], ORingGroove: ['at'], CompressionSpring: ['startAt', 'endAt'], SplineJoint: ['at'] };
export const TRADE_STEPS = {
  Rivets: ['at', 'joined'], SheetCorner: ['faceA', 'faceB'], BondLayer: ['faceA', 'faceB'], EndPlateJoint: ['endAt', 'support'], ClipAngleJoint: ['endAt', 'support'], SpliceJoint: ['member', 'other'],
  Ladder: ['at', 'height'], StairFlight: ['at', 'height'], Handrail: ['points'],
  WeldStrength: ['joint', 'shear', 'tension', 'strength'], BoltStrength: ['joint', 'shear', 'tension'], RivetStrength: ['joint', 'shear', 'tension'], BondStrength: ['joint', 'shear', 'tension', 'shearStrength'], PointStrength: ['joint', 'shear', 'tension', 'shearEach'],
  SpotWelds: ['edge', 'others'],
  FastenersInHoles: ['holeAt', 'joined'], HoleThroughParts: ['at', 'solids'], AssemblyCut: ['profile', 'tools'], KeyJoint: ['at', 'hub'],
  ORingGroove: ['at', 'size'], CompressionSpring: ['startAt', 'endAt'], BeltDrive: ['at', 'kind'], SplineJoint: ['at', 'hub'],
  DiscCam: ['angles', 'lifts'], SteppedShaft: ['diameters', 'lengths'],
};
export const TRADE_MORE = {
  Rivets: ['material'], EndPlateJoint: ['member', 'width', 'gauge', 'grade', 'material'], SpliceJoint: ['flangePlate', 'gauge', 'webPlate', 'pitch', 'grade', 'material'], ClipAngleJoint: ['member', 'pitch', 'grade', 'material'],
  BondLayer: ['solid', 'other', 'density'], SheetCorner: ['solid', 'other'], Ladder: ['stileSize', 'rungSize', 'material', 'yieldStrength', 'safetyFactor'], Handrail: ['railSize', 'middleSize', 'material', 'yieldStrength', 'safetyFactor'], StairFlight: ['stringerDepth', 'stringerThickness', 'treadThickness', 'material', 'yieldStrength', 'safetyFactor'],
  WeldStrength: ['leg', 'length', 'partialFactor'], BoltStrength: ['sideDistance', 'pitch', 'partialFactor', 'hole', 'size', 'count'], RivetStrength: ['sideDistance', 'pitch', 'partialFactor', 'count'], BondStrength: ['area'], PointStrength: ['count'],
  FastenersInHoles: ['holeSolid', 'pastNut', 'engagement', 'material'], AssemblyCut: ['plane'], KeyJoint: ['material'], RingGroove: ['material'], ORingGroove: ['material'],
  SpurGear: ['pressureAngle', 'shift', 'backlash'], GearPair: ['pressureAngle', 'shift1', 'shift2', 'backlash'], GearRack: ['pressureAngle', 'backlash'], BevelGearPair: ['pressureAngle', 'backlash'], WormGearPair: ['pressureAngle', 'wormDiameter', 'wormLength', 'backlash'],
  CompressionSpring: ['startSolid', 'endSolid', 'leftHand'], ExtensionSpring: ['leftHand'], TorsionSpring: ['leftHand'],
  BeltDrive: ['pulleys', 'thickness', 'material'], SteppedShaft: ['bending', 'torque'],
};
export const TRADE_ONE_OF = { AssemblyCut: [['profile', 'tools'], 'Give one of these: a closed sketch (Sketch it now), or the bodies to cut with.'] };
export const TRADE_AXIS_CLASSES = ['SpurGear', 'GearPair', 'GearRack', 'BevelGearPair', 'WormGearPair', 'CompressionSpring', 'ExtensionSpring', 'TorsionSpring', 'Pulley', 'ChainSprocket', 'DiscCam', 'SteppedShaft', 'DiscSpring'];
export const TRADE_ICONS = {
  SheetMetal: { SheetCorner: 'SquareDashed' }, Weldments: { EndPlateJoint: 'Square', SpliceJoint: 'Layers2', ClipAngleJoint: 'CornerDownRight', BondLayer: 'Layers', Ladder: 'Rows4', Handrail: 'Fence', StairFlight: 'ArrowUpRight', WeldStrength: 'Spline', BoltStrength: 'Pin', RivetStrength: 'CircleDot', BondStrength: 'Layers', PointStrength: 'Grid3x3' },
  Hardware: { Rivets: 'CircleDot', FastenersInHoles: 'Layers3', HoleThroughParts: 'CircleDot', KeyJoint: 'Link', RingGroove: 'CircleDot', ORingGroove: 'Circle', SpurGear: 'Cog', GearPair: 'Cog',
    GearRack: 'Cog', BevelGearPair: 'Cog', WormGearPair: 'Cog', CompressionSpring: 'Waves', ExtensionSpring: 'Waves', TorsionSpring: 'Waves', BeltDrive: 'RefreshCw', Pulley: 'CircleDot', ChainSprocket: 'Cog', DiscCam: 'Egg', SteppedShaft: 'Pin', SplineJoint: 'Link', DiscSpring: 'Waves' },
  Assembly: { AssemblyCut: 'Scissors' }, Operations: { SnapPocket: 'Minus' },
};

const GEAR_AXIS = 'Click a shaft end or a hole rim for the gear to stand on. Nothing clicked: it stands on the origin, along Z.';
const SPRING_AXIS = 'Click a rim or a round face to wind it round. Nothing clicked: it stands on the origin, along Z.';
const PART_AXIS = 'Click a rim or a round face for the axis. Nothing clicked: it stands on the origin, along Z.';
const BOLT_WORDS = { gauge: 'Between the two columns of bolts. 0 fits it.', material: "Of the plates. Empty takes the beam's." };
const CHECK_WORDS = { yieldStrength: 'For the strength check. 0 takes the one of the material.', safetyFactor: 'Against yield. 1.5 is a value to start from; the rule names none.' };
const LOAD_WORDS = { shear: 'The whole force along the joint, with your load factors in it.', tension: 'The whole force that pulls the parts apart.' };
const PLATE_WORDS = { plateThickness: 'The thinnest plate that carries the load.', plateMaterial: 'Only a material with an ultimate strength helps. Or type the strength below.', plateStrength: 'Ultimate strength. From the data sheet of the plate.', edgeDistance: 'From the middle of the hole to the edge the load points at.', sideDistance: '0 takes the same as along the load.', pitch: '0: one hole, or they stand far apart.', shearPlanes: '1 in a lap joint, 2 with a plate on both sides.' };
export const TRADE_PROMPTS = {
  WeldStrength: { joint: 'Click the weld beads that share the load.', ...LOAD_WORDS, strength: 'Ultimate strength of the weaker part joined. 0 leaves it unchecked.', correlation: '0.8 for S235, 0.85 for S275, 0.9 for S355. 1 is on the safe side.', partialFactor: '1.25 in EN 1993-1-8. Your country may ask another.', leg: '0 reads it from the bead.', length: '0 reads it from the beads.' },
  BoltStrength: { joint: 'Click the bolts that share the load. Nuts and washers are left out.', ...LOAD_WORDS, grade: 'Empty reads it from the bolts.', ...PLATE_WORDS, threadInShear: 'Off when the plain shank stands where the plates meet.', hole: '0 takes the usual clearance hole.', size: 'Such as M12. Empty reads it from the bolts.', count: '0 counts the ones you clicked.', partialFactor: '1.25 in EN 1993-1-8. Your country may ask another.' },
  RivetStrength: { joint: 'Click the rivets that share the load.', ...LOAD_WORDS, strength: 'Ultimate strength of a solid rivet.', shearEach: 'From its maker. Needed for blind rivets: they are hollow.', tensionEach: 'From its maker. Needed for blind rivets.', ...PLATE_WORDS, count: '0 counts the ones you clicked.', partialFactor: '1.25 in EN 1993-1-8. Your country may ask another.' },
  BondStrength: { joint: 'Click the layer of glue, solder or braze.', ...LOAD_WORDS, shearStrength: 'Lap shear strength from the data sheet.', tensionStrength: 'From the data sheet. Needed with a pull load.', safetyFactor: '3 is a value to start from. Heat, damp and age ask for more.', area: '0 reads it from the layer.' },
  PointStrength: { joint: 'Click the clinch points or spot welds that share the load.', ...LOAD_WORDS, shearEach: 'What one point held in a test. No reliable formula gives it.', tensionEach: 'What one point held in a test. Needed with a pull load.', safetyFactor: 'Against the tested force. 2 is a value to start from.', count: '0 counts the ones you clicked.' },
  TabsAndSlotsAtPoints: { at: 'Click the face where the middle of each one goes.', along: 'A point beside the first one, along the joint.', out: 'A point straight out from the first one, the way the tabs point or the slots go in.' },
  Rivets: { at: 'Click the sheet where one goes, on the side of its head. Or click in a hole that is there.', joined: 'Click every sheet the rivets hold together.', every: 'A hole clicked: every hole like it gets one too.',
    rivet: 'Empty takes the one that fits the hole, and 4 mm where there is no hole yet.' },
  SheetCorner: { faceA: 'Click the broad face of the first wall.', faceB: 'Click the broad face of the second wall.', kind: 'Which wall runs over the end of the other.', gap: 'Room left between the two.' },
  EndPlateJoint: { endAt: 'Click the end of the beam.', support: 'Click the part it is bolted to: a column, or the next beam.', kind: 'Extended adds a row of bolts past the flange.', rows: 'Rows of two bolts between the flanges.', width: '0 fits it.', ...BOLT_WORDS },
  SpliceJoint: { member: 'Click the first beam.', other: 'Click the beam that runs on from it.', flangeBolts: 'Along the beam, on each side.', webBolts: 'Along the beam, on each side.', flangePlate: '0 fits it.', webPlate: '0 fits it.', pitch: '0: 3 hole diameters.', ...BOLT_WORDS, gauge: 'Between the two rows. In a channel: from the back of its web. 0 fits it.' },
  ClipAngleJoint: { endAt: 'Click the end of the beam.', support: 'Click the part it is bolted to.', angle: 'The long leg goes on the web.', pitch: '0: 3 hole diameters.', gap: 'From the end of the beam to the support.', material: "Of the angles. Empty takes the beam's." },
  BondLayer: { faceA: 'Click the face of one part, flat or round.', faceB: 'Click the face of the other part that looks at it. The two stand apart by the layer.', product: 'Its name or number, for tables and drawings.', density: 'kg/m3. 0 takes a usual value.' },
  Ladder: { ...CHECK_WORDS, at: 'Click the floor where the middle of its foot goes. Empty: the origin.', height: 'From the floor to the landing.', direction: 'Toward the wall. 0 is along X.', rungPitch: 'At most. The last rung is level with the landing.', above: 'How far the side rails run on.', wallGap: 'From the rungs. 0 makes no brackets.', cage: 'Hoops round the climber. Asked above 3 m on a machine.', cageStart: '2.2 to 3 m above the floor.' },
  Handrail: { ...CHECK_WORDS, points: 'Click the floor at each corner, in order.', postPitch: 'At most.', toeBoard: 'Its height. 0 makes none.' },
  StairFlight: { ...CHECK_WORDS, at: 'Click the floor where the middle of its foot goes. Empty: the origin.', height: 'From the floor to the landing.', direction: 'The way up. 0 is along X.', riser: 'At most. All are alike.', going: 'From nose to nose. 0 fits the riser.', flights: '2 puts a landing half way.', turn: 'Where the second flight goes.', landing: 'Its length. 0 takes the width of the stair.' },
  BeltDrive: { at: 'Click the round outside of each wheel, two or more.', kind: 'A chain needs sprockets made for it.', width: 'For flat and toothed belts. 0 takes the usual width.' },
  Pulley: { axisAt: PART_AXIS, diameter: 'Datum diameter of a V pulley, outside of a flat one.', teeth: 'Only for toothed belts.' }, ChainSprocket: { axisAt: PART_AXIS },
  DiscCam: { axisAt: PART_AXIS, angles: 'Cam angles, going up, less than one turn.', lifts: 'The lift at each angle.', law: 'How the follower moves between two rows.' },
  SteppedShaft: { axisAt: PART_AXIS, diameters: 'One for each step.', lengths: 'One for each step.', undercut: 'DIN 509. E goes into the thinner step, F into the shoulder too.', bending: 'Nm', torque: 'Nm' },
  SplineJoint: { at: 'Click the round face of the shaft. Its diameter picks the spline (ISO 14).', hub: 'Click the part on the shaft, drilled to the inner diameter.', length: '0 runs over the whole step.' },
  DiscSpring: { axisAt: PART_AXIS, parallel: 'Discs lying in each other: more force.', series: 'Packs against each other: more travel.', travel: 'How far the stack is pressed.' },
  FastenersInHoles: { holeAt: 'Click a hole, near the end where the head goes. Every other hole like it gets a screw too.', joined: 'Click the parts the screws hold together.',
    every: 'Off: only the hole you clicked.', size: 'auto takes the screw that fits the hole, or the thread it is tapped with.', head: 'auto takes a countersunk head in a countersink, else a socket head.',
    nut: 'auto gives a nut where no part is tapped.', pastNut: 'How many turns of thread stand out of the nut, at least.', engagement: 'How deep it goes into a tapped hole, in screw diameters.' },
  HoleThroughParts: { at: 'Click the face where the drill goes in. Click again for more holes.', solids: 'Click every part the hole goes through.', first: 'The hole in the part the drill meets first.',
    last: 'tapped: the last part gets a thread and needs no nut.', depth: 'How deep into the last part. 0 goes through.' },
  AssemblyCut: { solids: 'Click the parts to cut. The part files stay as they are.', profile: 'A closed sketch to cut with.', tools: 'Or click the bodies to cut with. They are not drawn after.',
    depth: '0 cuts right through, both ways.' },
  KeyJoint: { at: 'Click the round face of the shaft, on the side where the key goes.', hub: 'Click the part on the shaft.', length: '0 takes the longest standard key that fits the hub.' },
  RingGroove: { at: 'Click the round face of a shaft or of a bore. The sizes come from DIN 471 or DIN 472.', position: 'From the nearer end to the groove. 0: at the click.' },
  ORingGroove: { at: 'Click a round face, or a flat face where the middle of the ring goes.', size: 'The ISO 3601 number. A size that does not suit the diameter is reported with the ones that do.',
    squeeze: 'Part of the ring pressed flat: 0.2 is 20 %.', fill: 'Part of the groove the ring takes.', position: 'From the nearer end to the groove. 0: at the click.' },
  SpurGear: { axisAt: GEAR_AXIS, shift: 'Moves the teeth out, in modules. Needed under 17 teeth.' }, GearRack: { axisAt: GEAR_AXIS },
  BevelGearPair: { axisAt: 'Click a shaft end or a hole rim where the two axes meet. Nothing clicked: they meet at the origin, the first one along Z.', angle: 'Turns the first gear. The second follows.', toward: 'Where the second shaft goes, round the first.',
    width: 'Along the teeth. A third of the cone distance at most is usual.' },
  WormGearPair: { axisAt: 'Click a shaft end or a hole rim for the worm to stand on. Nothing clicked: it stands on the origin, along Z.', angle: 'Turns the worm. The wheel follows.', toward: 'Where the wheel stands, round the worm.',
    wormDiameter: 'On the pitch line. 0 takes 10 modules.', wormLength: '0 takes what the wheel meets.' },
  GearPair: { axisAt: GEAR_AXIS, angle: 'Turns the first gear. The second follows.', toward: 'Where the second gear stands, round the first.' },
  CompressionSpring: { startAt: 'Click the flat face it stands on, at its middle. Or leave both faces empty and give its length.', endAt: 'Click the face it pushes against.', axisAt: SPRING_AXIS,
    length: '0: the free length. Not used when both faces are clicked.' },
  ExtensionSpring: { axisAt: SPRING_AXIS, length: 'Inside the hooks, when pulled. 0: free.' }, TorsionSpring: { axisAt: SPRING_AXIS, turn: 'How far it is wound up.' },
  SnapPocket: { solid: 'Click the part that gets the pocket.', hook: 'Click the part with the snap hook. It must stand in the wall, as when latched.', clearance: 'Room round the catch.' },
};
// A row of bodies that needs two: the panel stays on it until the second one is clicked
const NEEDS_TWO = { Rivets: 'joined' };
export const needsMoreBodies = (cls, port, value) => NEEDS_TWO[String(cls || '').split('.').pop()] === port && String(value || '').split(',').filter(item => /\w/.test(item)).length < 2;
// One line that stays in the panel of a tool
export const TRADE_NOTES = { TabsAndSlotsAtPoints: 'Fixed places: they do not follow later changes.' };
const LOAD_LABELS = { shear: 'Shear load, kN', tension: 'Pull load, kN', partialFactor: 'Partial factor', safetyFactor: 'Safety factor' };
const PLATE_LABELS = { plateThickness: 'Plate thickness', plateMaterial: 'Plate material', plateStrength: 'Plate strength, MPa', edgeDistance: 'To the edge, along the load', sideDistance: 'To the edge beside', pitch: 'Hole to hole', shearPlanes: 'Cuts through each' };
const CHECK_LABELS = { yieldStrength: 'Yield, MPa', safetyFactor: 'Safety factor' };
export const TRADE_LABELS = {
  WeldStrength: { joint: 'Weld beads', ...LOAD_LABELS, strength: 'Steel strength, MPa', correlation: 'Steel factor', leg: 'Leg size', length: 'Weld length' },
  BoltStrength: { joint: 'Bolts', ...LOAD_LABELS, ...PLATE_LABELS, grade: 'Strength class', threadInShear: 'Cut through the thread', hole: 'Hole diameter', size: 'Size', count: 'How many' },
  RivetStrength: { joint: 'Rivets', ...LOAD_LABELS, ...PLATE_LABELS, strength: 'Rivet strength, MPa', shearEach: 'Shear on one, kN', tensionEach: 'Pull on one, kN', count: 'How many' },
  BondStrength: { joint: 'Bond layers', ...LOAD_LABELS, shearStrength: 'Shear strength, MPa', tensionStrength: 'Pull strength, MPa', area: 'Bond area, mm2' },
  PointStrength: { joint: 'Points', ...LOAD_LABELS, shearEach: 'Shear of one, tested, kN', tensionEach: 'Pull of one, tested, kN', count: 'How many' },
  Rivets: { at: 'Where', joined: 'Sheets', every: 'All holes like it' }, SheetCorner: { faceA: 'First wall', faceB: 'Second wall', solid: 'First part', other: 'Second part', kind: 'Corner' },
  EndPlateJoint: { endAt: 'End of the beam', member: 'Beam', support: 'Bolted to', kind: 'Plate', gauge: 'Across the web' },
  SpliceJoint: { member: 'First beam', other: 'Second beam', flangePlate: 'Flange plate', flangeBolts: 'Bolts in a flange', webPlate: 'Web plate', webBolts: 'Bolts in the web', webRows: 'Rows in the web', gauge: 'Across the web' },
  ClipAngleJoint: { endAt: 'End of the beam', member: 'Beam', support: 'Bolted to' }, BondLayer: { faceA: 'First face', faceB: 'Second face', solid: 'First part', other: 'Second part' },
  Ladder: { ...CHECK_LABELS, at: 'Foot', rungPitch: 'Between rungs', above: 'Above the landing', wallGap: 'To the wall', stileSize: 'Side rails', rungSize: 'Rungs', cage: 'Cage', cageStart: 'Cage starts at' },
  Handrail: { ...CHECK_LABELS, points: 'Runs along', closed: 'Back to the start', postPitch: 'Between posts', middleRails: 'Middle rails', toeBoard: 'Toe board', railSize: 'Rail and posts', middleSize: 'Middle rail size' },
  StairFlight: { ...CHECK_LABELS, at: 'Foot', riser: 'Riser', going: 'Going', stringerDepth: 'Stringer depth', stringerThickness: 'Stringer thickness', treadThickness: 'Tread thickness', flights: 'Flights', turn: 'Second flight', landing: 'Landing length' },
  BeltDrive: { at: 'Wheels, by clicks', pulleys: 'Wheels' }, Pulley: { axisAt: 'Axis' }, ChainSprocket: { axisAt: 'Axis' },
  DiscCam: { axisAt: 'Axis', law: 'Motion between' }, SteppedShaft: { axisAt: 'Axis', cornerRadius: 'Corner radius', bending: 'Bending moment', torque: 'Torque' },
  SplineJoint: { at: 'Shaft', hub: 'Hub' }, DiscSpring: { axisAt: 'Axis', type: 'Series', parallel: 'Discs in each pack', series: 'Packs' },
  FastenersInHoles: { holeAt: 'Hole', joined: 'Parts held together', every: 'All holes like it', pastNut: 'Turns past the nut', engagement: 'Depth in thread' },
  HoleThroughParts: { at: 'Where on the face', solids: 'Parts', first: 'First part', last: 'Last part', depth: 'Depth in the last part' },
  AssemblyCut: { solids: 'Parts to cut', profile: 'Sketch', tools: 'Cutting bodies' }, KeyJoint: { at: 'Side of the shaft', hub: 'Hub' },
  RingGroove: { at: 'Shaft or bore', position: 'From the end' }, ORingGroove: { at: 'Face', position: 'From the end' },
  SpurGear: { axisAt: 'Axis', shift: 'Profile shift' }, GearRack: { axisAt: 'Axis', back: 'Back height' },
  BevelGearPair: { axisAt: 'Axis', teeth1: 'Teeth, first', teeth2: 'Teeth, second', shaftAngle: 'Between the shafts', bore1: 'Bore, first', bore2: 'Bore, second', toward: 'Second shaft at' },
  WormGearPair: { axisAt: 'Axis', starts: 'Starts of the worm', teeth: 'Teeth of the wheel', wormDiameter: 'Worm diameter', wormLength: 'Worm length', wormBore: 'Bore, worm', bore: 'Bore, wheel', width: 'Width of the wheel', toward: 'Wheel at' },
  GearPair: { axisAt: 'Axis', teeth1: 'Teeth, first', teeth2: 'Teeth, second', bore1: 'Bore, first', bore2: 'Bore, second', toward: 'Second gear at', shift1: 'Profile shift, first', shift2: 'Profile shift, second' },
  CompressionSpring: { startAt: 'From face', endAt: 'To face', diameter: 'Mean diameter', turns: 'Active turns', free: 'Free length', length: 'Fitted length', axisAt: 'Axis' },
  ExtensionSpring: { diameter: 'Mean diameter', length: 'Pulled length', axisAt: 'Axis' }, TorsionSpring: { diameter: 'Mean diameter', leg: 'Leg length', turn: 'Wound up by', axisAt: 'Axis' },
  SnapPocket: { solid: 'Part to cut', hook: 'Part with the hook' },
};
